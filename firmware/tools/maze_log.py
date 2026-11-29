#!/usr/bin/env python3
"""RAI CAMP 2026 - TEST 9 (full maze): upload, and read what the robot saved.

  python3 maze_log.py --upload      # put test 9 on the robot (it stays still afterwards)
  python3 maze_log.py --demo        # put test 10 on the robot: explore the loop FOREVER (demo)
  python3 maze_log.py               # read the robot's memory, save it, PASS/FAIL

Power rule for both: battery OFF, L298N 5V -> shield VCC wire OFF, then USB in.
Then unplug USB, reconnect the 5V -> VCC wire, and drive:

  1. Put the robot on START with its SENSORS just past the start bar.
  2. Switch on (or press RESET). LED blinks 3x, it calibrates, then explores (DRY RUN).
  3. At the FINISH bar it stops, LED on. No bar? Pick it up at your finish spot.
  4. Pick it up, put it back on START. After 2 s it blinks 3x and does the FAST RUN.
     Repeat step 4 for more fast runs. RESET = a new dry run (the memory starts over).
"""

import argparse
import time
from datetime import datetime

import robot_test as rt


def connect_and(port, command, seconds=15, clear_after=False):
    """Open the port (this resets the robot), answer MAZE READY with command, return the lines."""
    link = rt.serial.Serial(port, rt.BAUD, timeout=0.2)
    lines = []
    start = time.time()
    while time.time() - start < seconds:
        text = link.readline().decode(errors="replace").strip()
        if not text:
            continue
        lines.append(text)
        if "TEST_MODE =" in text and not (text.endswith("= 9") or text.endswith("= 10")):
            link.close()
            raise SystemExit(f"The robot is not running test 9 or 10 ({text}). Use --upload or --demo first.")
        if text == "MAZE READY":
            link.write((command + "\n").encode())       # answer within 3 s, or it drives off
            if command != "dump":
                break
        if text == "MAZE LOG END":
            if clear_after:                             # saved on the PC now: empty the robot
                link.write(b"clear\n")
                time.sleep(0.5)
            break
    link.close()
    return lines


# The LSRB lap on the RG-2 practice board (from IMG_20261129_191227.jpg), starting
# on the bottom stem facing up: (place, type the robot should see, turn).
DEMO_LAP = [
    ("bottom T (from the stem)", "T", "L"),
    ("bottom-left corner", "RIGHT_CORNER", "R"),
    ("left side, lower branch", "RIGHT_STRAIGHT", "S"),
    ("left side, upper branch", "RIGHT_STRAIGHT", "S"),
    ("left cross (going up)", "CROSS", "L"),
    ("left end of the middle line", "DEAD_END", "B"),
    ("left cross (coming back)", "CROSS", "L"),
    ("top-left corner", "RIGHT_CORNER", "R"),
    ("square, left side", "T", "L"),
    ("square, top-left corner", "RIGHT_CORNER", "R"),
    ("square top, stem branch", "LEFT_STRAIGHT", "L"),
    ("top stem end (basket)", "DEAD_END", "B"),
    ("square top (coming back down the stem)", "T", "L"),
    ("square, top-right corner", "RIGHT_CORNER", "R"),
    ("square, right side", "LEFT_STRAIGHT", "L"),
    ("top-right corner", "RIGHT_CORNER", "R"),
    ("right cross (going down)", "CROSS", "L"),
    ("right end of the middle line", "DEAD_END", "B"),
    ("right cross (coming back)", "CROSS", "L"),
    ("right side, upper branch", "RIGHT_STRAIGHT", "S"),
    ("right side, lower branch", "RIGHT_STRAIGHT", "S"),
    ("bottom-right corner", "RIGHT_CORNER", "R"),
    ("bottom T (from the right)", "LEFT_STRAIGHT", "L"),
    ("bottom stem end", "DEAD_END", "B"),
]


def check_demo(lines):
    """Match each demo run against DEMO_LAP and say where it first left the lap."""
    runs, current = [], None
    for text in lines:
        if text == "DEMO START":
            current = []
            runs.append(current)
        elif current is not None and text.startswith("JUNCTION"):
            fields = dict(part.split("=", 1) for part in text.split()[2:])
            current.append(fields)
        elif current is not None and text.startswith(("PAUSED", "STOPPED")):
            current.append({"event": text})
    for number, run in enumerate(runs, 1):
        junctions = [j for j in run if "type" in j]
        print(f"\nDemo run {number}: {len(junctions)} junctions"
              + (f", then {run[-1]['event']}" if run and "event" in run[-1] else ""))
        if not junctions:
            continue
        # The robot may start anywhere on the lap: try every starting point.
        best_offset, best_good = 0, -1
        for offset in range(len(DEMO_LAP)):
            good = 0
            for k, j in enumerate(junctions):
                place, kind, turn = DEMO_LAP[(offset + k) % len(DEMO_LAP)]
                if j["type"] != kind or j["turn"] != turn:
                    break
                good += 1
            if good > best_good:
                best_offset, best_good = offset, good
        laps = best_good / len(DEMO_LAP)
        print(f"  matched the lap for {best_good} junctions in a row ({laps:.1f} laps), "
              f"starting at: {DEMO_LAP[best_offset][0]}")
        if best_good < len(junctions):
            place, kind, turn = DEMO_LAP[(best_offset + best_good) % len(DEMO_LAP)]
            j = junctions[best_good]
            print(f"  LEFT THE LAP at junction {best_good + 1}: expected '{place}' = {kind}, turn {turn};")
            print(f"     robot saw {j['type']} (sensors {j.get('seen', '?')}, err {j.get('err', '?')}, "
                  f"black_ms {j.get('black_ms', '?')}) and turned {j['turn']}")
            if best_good > 0:
                before = DEMO_LAP[(best_offset + best_good - 1) % len(DEMO_LAP)][0]
                print(f"     (the junction before was '{before}')")


def judge(lines):
    """PASS = a dry run reached the FINISH and at least one fast run did too."""
    runs = []                                           # [kind, finished, junctions]
    for text in lines:
        if text in ("DRY RUN", "FAST RUN"):
            runs.append([text, False, 0])
        elif runs and text.startswith("JUNCTION"):
            runs[-1][2] += 1
        elif runs and text.startswith("FINISH"):
            runs[-1][1] = True
    dry_ok = any(kind == "DRY RUN" and done for kind, done, _ in runs)
    fast_ok = any(kind == "FAST RUN" and done for kind, done, _ in runs)
    return ("PASS" if dry_ok and fast_ok else "FAIL"), runs


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--robot", default="proto")
    parser.add_argument("--port")
    parser.add_argument("--upload", action="store_true", help="upload test 9 (dry run + fast run)")
    parser.add_argument("--demo", action="store_true", help="upload test 10 (explore the loop forever)")
    parser.add_argument("--keep", action="store_true", help="do not clear the robot memory after reading")
    args = parser.parse_args()
    port = rt.find_port(args.port)

    if args.upload or args.demo:
        mode = 10 if args.demo else 9
        rt.upload(mode, port)
        connect_and(port, "stay", seconds=8)            # reset it once more and keep it still
        print(f"Test {mode} is on the robot. Unplug USB, reconnect 5V -> VCC, put it on a line, switch on.")
        return

    lines = connect_and(port, "dump", clear_after=not args.keep)
    body = [l for l in lines if not l.startswith(("RAI CAMP", "MAZE READY"))]
    print("\n".join(body))

    if "DEMO START" in body:
        check_demo(body)
    verdict, runs = judge(body)
    folder = rt.LOG_DIR / args.robot
    folder.mkdir(parents=True, exist_ok=True)
    log_path = folder / f"{datetime.now():%Y-%m-%d_%H%M%S}_test9_maze.txt"
    log_path.write_text("\n".join(body) + "\n")
    rt.save_result(args.robot, 9, {"verdict": verdict,
                                   "runs": [{"kind": k, "finished": f, "junctions": j} for k, f, j in runs]},
                   log_path)
    print(f"\nTest 9: {verdict}  (needs a finished dry run AND a finished fast run)")
    print(f"Saved {log_path}")


if __name__ == "__main__":
    main()
