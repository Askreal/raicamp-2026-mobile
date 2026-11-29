#!/usr/bin/env python3
"""RAI CAMP 2026 robot test helper.

Runs one test from prototype_test.ino on a robot, guides the person at the
robot step by step, records the serial data, works out PASS/FAIL and the
right settings, and stores everything per robot in firmware/test_logs/.

  python3 robot_test.py run 1 --robot proto          # guided test 1
  python3 robot_test.py run 1 --robot proto --apply  # ...and fix the sketch settings
  python3 robot_test.py run 2 --robot proto
  python3 robot_test.py analyze test_logs/proto/<file>.csv
  python3 robot_test.py summary                      # all robots x tests 1-5

Needs: arduino-cli (with the arduino:avr core) and pyserial.

Power rule (see TEST_SHEET.md): with USB plugged in, the wire from L298N 5V
to shield VCC must be disconnected. GND stays connected.
"""

import argparse
import csv
import datetime
import json
import re
import shutil
import statistics
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path

try:
    import serial
    from serial.tools import list_ports
except ImportError:
    sys.exit("pyserial is missing: pip install pyserial")

FIRMWARE_DIR = Path(__file__).resolve().parent.parent
SKETCH = FIRMWARE_DIR / "prototype_test" / "prototype_test.ino"
LOG_DIR = FIRMWARE_DIR / "test_logs"
BOARD = "arduino:avr:uno"
BAUD = 115200
SENSORS = 5

DATA_LINE = re.compile(r"S(\d):(-?\d+)")
POS_LINE = re.compile(r"pos:(-?\d+)")
TABLE_LINE = re.compile(r"^S(\d)\t(\d+)\t(\d+)\t(-?\d+)\t+(PASS|FAIL)")


# ---------------------------------------------------------------- sketch I/O

def read_constant(name):
    """Read a 'const ... NAME = value;' setting from the sketch."""
    match = re.search(rf"const\s+\w+\s+{name}\s*=\s*([^;]+);", SKETCH.read_text())
    if not match:
        sys.exit(f"Could not find {name} in {SKETCH}")
    return match.group(1).strip()


def write_constant(name, value, note):
    """Replace one setting in the sketch, keeping the line easy to read."""
    text = SKETCH.read_text()
    pattern = rf"(const\s+\w+\s+{name}\s*=\s*)[^;]+;[^\n]*"
    new_text, count = re.subn(pattern, lambda m: f"{m.group(1)}{value};  // {note}", text)
    if count != 1:
        sys.exit(f"Could not update {name} in {SKETCH}")
    SKETCH.write_text(new_text)


def find_port(port):
    if port:
        return port
    candidates = [p.device for p in list_ports.comports()
                  if "ttyUSB" in p.device or "ttyACM" in p.device]
    if not candidates:
        sys.exit("No board found. Is the USB cable plugged in?")
    return candidates[0]


def upload(mode, port):
    """Compile a temporary copy of the sketch with TEST_MODE = mode and upload it."""
    with tempfile.TemporaryDirectory() as tmp:
        build_dir = Path(tmp) / "prototype_test"
        build_dir.mkdir()
        text = re.sub(r"const int TEST_MODE = \d+;", f"const int TEST_MODE = {mode};",
                      SKETCH.read_text())
        (build_dir / "prototype_test.ino").write_text(text)
        print(f"Uploading test {mode} to {port} ...")
        result = subprocess.run(["arduino-cli", "compile", "--fqbn", BOARD, "-u", "-p", port,
                                 str(build_dir)], capture_output=True, text=True)
        if result.returncode != 0:
            print(result.stdout, result.stderr)
            sys.exit("Upload failed.")
    print("Upload OK.")


# ---------------------------------------------------------------- recording

class Recorder:
    """Reads serial lines in the background and tags each with the current step."""

    def __init__(self, port, echo):
        # Opening the port resets the Uno, so the test starts fresh from here.
        self.port = serial.Serial(port, BAUD, timeout=0.2)
        self.start = time.time()
        self.rows = []                 # (seconds, step, text)
        self.step = "start"
        self.echo = echo
        self.running = True
        self.thread = threading.Thread(target=self._read, daemon=True)
        self.thread.start()

    def _read(self):
        while self.running:
            raw = self.port.readline()
            if not raw:
                continue
            text = raw.decode(errors="replace").strip()
            self.rows.append((round(time.time() - self.start, 3), self.step, text))
            if self.echo and not DATA_LINE.match(text):
                print("  robot>", text)

    def wait_for(self, words, timeout):
        """Wait until the robot prints a line containing `words`."""
        end = time.time() + timeout
        while time.time() < end:
            if any(words in row[2] for row in self.rows):
                return True
            time.sleep(0.1)
        return False

    def record_step(self, step, seconds):
        self.step = step
        for left in range(seconds, 0, -1):
            print(f"\r  recording '{step}' ... {left:2d} s ", end="", flush=True)
            time.sleep(1)
        print(f"\r  recording '{step}' ... done   ")
        self.step = "between"

    def stop(self):
        self.running = False
        self.thread.join()
        self.port.close()


def ask(text):
    input(f"\n>>> {text}\n    Press Enter when ready.")


def ask_yes_no(text):
    while True:
        answer = input(f"  {text} [y/n] ").strip().lower()
        if answer in ("y", "n"):
            return answer == "y"


def save_log(robot, mode, rows):
    folder = LOG_DIR / robot
    folder.mkdir(parents=True, exist_ok=True)
    stamp = datetime.datetime.now().strftime("%Y-%m-%d_%H%M%S")
    path = folder / f"{stamp}_test{mode}.csv"
    with path.open("w", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["seconds", "step", "line"])
        writer.writerows(rows)
    return path


def load_log(path):
    with open(path, newline="") as f:
        reader = csv.DictReader(f)
        return [(float(r["seconds"]), r["step"], r["line"]) for r in reader]


def save_result(robot, mode, result, log_path):
    folder = LOG_DIR / robot
    folder.mkdir(parents=True, exist_ok=True)
    results_file = folder / "results.json"
    data = json.loads(results_file.read_text()) if results_file.exists() else {"robot": robot, "tests": {}}
    entry = {"date": datetime.datetime.now().isoformat(timespec="seconds"),
             "log": log_path.name if log_path else None, **result}
    data["tests"].setdefault(str(mode), []).append(entry)
    results_file.write_text(json.dumps(data, indent=2))


# ---------------------------------------------------------------- analysis

def sensor_rows(rows, step):
    """All S1..S5 readings recorded during one step, as lists of 5 ints."""
    out = []
    for _, row_step, text in rows:
        if row_step != step:
            continue
        values = [int(v) for _, v in DATA_LINE.findall(text)]
        if len(values) == SENSORS:
            out.append(values)
    return out


def analyse_test1(rows):
    min_contrast = int(read_constant("MIN_CONTRAST"))
    white = sensor_rows(rows, "white")
    sweep = sensor_rows(rows, "sweep")
    if not white or not sweep:
        return {"verdict": "NO DATA", "note": "white or sweep step has no readings"}

    sensors = []
    for i in range(SENSORS):
        white_value = statistics.median(r[i] for r in white)
        # The black reading is the sweep value furthest away from white.
        black_value = max((r[i] for r in sweep), key=lambda v: abs(v - white_value))
        sensors.append({"sensor": f"S{i + 1}", "white": white_value, "black": black_value,
                        "contrast": abs(black_value - white_value),
                        "black_is_low": black_value < white_value})

    directions = {s["black_is_low"] for s in sensors}
    passed = all(s["contrast"] > min_contrast for s in sensors) and len(directions) == 1
    print(f"\n  Sensor  white  black  contrast  (need > {min_contrast})")
    for s in sensors:
        ok = "PASS" if s["contrast"] > min_contrast else "FAIL"
        print(f"  {s['sensor']:6} {s['white']:6.0f} {s['black']:6d} {s['contrast']:8.0f}  {ok}")

    result = {"verdict": "PASS" if passed else "FAIL", "sensors": sensors}
    if len(directions) == 1:
        black_low = directions.pop()
        result["BLACK_GIVES_LOW_NUMBER"] = black_low
        print(f"\n  Black reads {'LOWER' if black_low else 'HIGHER'} than white "
              f"-> BLACK_GIVES_LOW_NUMBER = {'true' if black_low else 'false'}")
    else:
        print("\n  Sensors disagree on black vs white: check the wiring of the odd one.")
    return result


def analyse_test2(rows):
    threshold = int(read_constant("BLACK_THRESHOLD"))
    table = [m.groups() for _, _, t in rows if (m := TABLE_LINE.match(t))]
    calibration = [{"sensor": f"S{s}", "min": int(lo), "max": int(hi), "contrast": int(c), "result": r}
                   for s, lo, hi, c, r in table]
    calibration_ok = bool(calibration) and all(c["result"] == "PASS" for c in calibration)

    # Sideways sweep: line position must change smoothly.
    positions, gap_frames, weakest = [], 0, None
    for _, step, text in rows:
        if step != "sweep":
            continue
        values = [int(v) for _, v in DATA_LINE.findall(text)]
        pos = POS_LINE.search(text)
        if len(values) != SENSORS or not pos:
            continue
        positions.append(int(pos.group(1)))
        seen_a_bit = sum(v > 100 for v in values) >= 2        # line partly under two sensors
        if seen_a_bit:
            strongest = max(values)
            weakest = strongest if weakest is None else min(weakest, strongest)
            if strongest < threshold:
                gap_frames += 1                                # line lost between sensors
    jumps = sum(abs(b - a) > 1500 for a, b in zip(positions, positions[1:]))
    sweep_ok = bool(positions) and jumps == 0 and gap_frames == 0

    print("\n  Calibration table:")
    for c in calibration:
        print(f"  {c['sensor']}  min {c['min']:4d}  max {c['max']:4d}  contrast {c['contrast']:4d}  {c['result']}")
    print(f"\n  Sweep: {len(positions)} readings, {jumps} big position jumps, "
          f"{gap_frames} moments the line was lost between sensors")
    result = {"verdict": "PASS" if calibration_ok and sweep_ok else "FAIL",
              "calibration": calibration, "sweep_jumps": jumps, "gap_frames": gap_frames}
    if weakest is not None:
        print(f"  Weakest reading with the line between two sensors: {weakest} "
              f"(BLACK_THRESHOLD is {threshold})")
        if weakest < threshold:
            suggestion = max(100, int(weakest * 0.8) // 50 * 50)
            result["BLACK_THRESHOLD"] = suggestion
            print(f"  -> suggest BLACK_THRESHOLD = {suggestion}")
            if suggestion < 250:
                print("  !! That is very low: the sensors are too far apart for this line width.")
                print("     A lower threshold will also see noise. Fix the sensor spacing in the CAD.")
    if not calibration:
        print("  No calibration table received. Was the battery on?")
    return result


# ---------------------------------------------------------------- the tests

def run_test1(rec):
    print("\nTEST 1: raw sensors (motors are not used, battery may stay off)")
    ask("Put the robot FLAT on WHITE (maze board or white paper), no line under it.")
    rec.record_step("white", 6)
    ask("Get ready to SLIDE the robot slowly sideways across a BLACK line, back and forth.")
    rec.record_step("sweep", 15)
    return analyse_test1(rec.rows)


def run_test2(rec):
    print("\nTEST 2: calibration. The robot spins by itself about 3 s after Enter.")
    if not rec.wait_for("CALIBRATION:", 15):
        print("  No calibration result from the robot.")
    ask("Now get ready to SLIDE the robot slowly sideways across the line, back and forth.")
    rec.record_step("sweep", 15)
    return analyse_test2(rec.rows)


def run_test3(rec):
    print("\nTEST 3: motors. Follow what the robot prints.")
    finished = rec.wait_for("Done.", 30)
    answers = {
        "left_forward": ask_yes_no("Did the LEFT wheel go FORWARD first?"),
        "left_backward": ask_yes_no("Then the LEFT wheel BACKWARD?"),
        "right_forward": ask_yes_no("Then the RIGHT wheel FORWARD?"),
        "right_backward": ask_yes_no("Then the RIGHT wheel BACKWARD?"),
        "straight": ask_yes_no("Did the floor drive drift less than a hand width?"),
    }
    passed = finished and all(answers.values())
    return {"verdict": "PASS" if passed else "FAIL", **answers}


def run_drive_test(mode):
    """Tests 4 and 5 run without USB, so we only collect the person's result."""
    print(f"\nTEST {mode}: unplug USB, reconnect L298N 5V -> shield VCC, switch the battery on.")
    if mode == 4:
        print("Put the robot at the START of the straight practice line.")
        passed = ask_yes_no("Did it reach the end without losing the line or taking a branch?")
        result = {"verdict": "PASS" if passed else "FAIL"}
    else:
        print("Put the robot at the START of the grid maze. Count 10 turns.")
        good = int(input("  How many of 10 turns landed back on the line? "))
        skids = ask_yes_no("Did the skids stay clear (no catching)?")
        result = {"verdict": "PASS" if good == 10 and skids else "FAIL", "good_turns": good,
                  "skids_ok": skids}
    result["notes"] = input("  Notes (optional): ").strip()
    print("Remember: disconnect L298N 5V -> VCC again before plugging USB back in.")
    return result


# ---------------------------------------------------------------- commands

def apply_settings(result):
    changes = {k: result[k] for k in ("BLACK_GIVES_LOW_NUMBER", "BLACK_THRESHOLD") if k in result}
    if not changes:
        print("  Nothing to change in the sketch.")
        return
    today = datetime.date.today().isoformat()
    for name, value in changes.items():
        text_value = ("true" if value else "false") if isinstance(value, bool) else str(value)
        write_constant(name, text_value, f"set by robot_test.py on {today}")
        print(f"  Sketch updated: {name} = {text_value}")


def cmd_run(args):
    if args.mode in (4, 5):
        if not args.no_upload:
            ask("Switch the battery OFF (so it doesn't drive off the desk), USB plugged in.")
            upload(args.mode, find_port(args.port))
        result = run_drive_test(args.mode)
        save_result(args.robot, args.mode, result, None)
        print(f"\nTest {args.mode}: {result['verdict']}  (saved for robot '{args.robot}')")
        return

    port = find_port(args.port)
    if not args.no_upload:
        if args.mode in (2, 3):
            ask("Switch the battery OFF for the upload. L298N 5V -> VCC wire must be disconnected.")
        upload(args.mode, port)
    if args.mode == 2:
        ask("Battery ON. Robot on the board with the line under the MIDDLE sensor (S3).")
    if args.mode == 3:
        ask("Battery ON. Lift the robot so the wheels spin in the air.")

    rec = Recorder(port, echo=True)
    try:
        result = {1: run_test1, 2: run_test2, 3: run_test3}[args.mode](rec)
    finally:
        rec.stop()
    log_path = save_log(args.robot, args.mode, rec.rows)
    save_result(args.robot, args.mode, result, log_path)
    print(f"\nTest {args.mode}: {result['verdict']}")
    print(f"Saved: {log_path}")
    if args.apply:
        apply_settings(result)
    elif any(k in result for k in ("BLACK_GIVES_LOW_NUMBER", "BLACK_THRESHOLD")):
        print("Run again with --apply to write the suggested settings into the sketch.")


def cmd_analyze(args):
    rows = load_log(args.log)
    mode = int(re.search(r"test(\d)", Path(args.log).name).group(1))
    result = {1: analyse_test1, 2: analyse_test2}[mode](rows)
    print(f"\nTest {mode}: {result['verdict']}")
    if args.apply:
        apply_settings(result)


def cmd_summary(args):
    files = sorted(LOG_DIR.glob("*/results.json"))
    if not files:
        print("No results yet.")
        return
    print(f"{'robot':12} " + " ".join(f"T{m:<5}" for m in range(1, 10)))
    for f in files:
        data = json.loads(f.read_text())
        latest = [data["tests"].get(str(m), [{}])[-1].get("verdict", "-") for m in range(1, 10)]
        print(f"{data['robot']:12} " + " ".join(f"{v:<6}" for v in latest))


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command", required=True)

    run = sub.add_parser("run", help="upload and run one test, guided")
    run.add_argument("mode", type=int, choices=range(1, 6))
    run.add_argument("--robot", required=True, help="robot name, e.g. proto or team07")
    run.add_argument("--port", help="serial port (default: auto)")
    run.add_argument("--no-upload", action="store_true", help="test is already on the board")
    run.add_argument("--apply", action="store_true", help="write suggested settings into the sketch")
    run.set_defaults(func=cmd_run)

    analyze = sub.add_parser("analyze", help="re-check a saved test 1 or 2 log")
    analyze.add_argument("log")
    analyze.add_argument("--apply", action="store_true")
    analyze.set_defaults(func=cmd_analyze)

    summary = sub.add_parser("summary", help="latest result of every robot")
    summary.set_defaults(func=cmd_summary)

    args = parser.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
