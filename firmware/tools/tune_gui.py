#!/usr/bin/env python3
"""RAI CAMP 2026 - straight-line tuner (TEST 6).

Put the robot on a straight line (about 1 m) with the USB cable attached
and give the cable slack. Change KP / KD / speed with the sliders, press GO
(or Space), and compare runs: every run gets a score and a hint about what
to change next. 'Save to sketch' writes the best values into
prototype_test.ino so tests 4 and 5 (no USB) use them.

  python3 tune_gui.py            # real robot on USB
  python3 tune_gui.py --demo     # simulated robot, to try the window

Power rule: with USB plugged in, disconnect the wire L298N 5V -> shield VCC.
The battery must be ON (it drives the motors).
"""

import argparse
import math
import queue
import random
import re
import threading
import time
import tkinter as tk
from tkinter import ttk, messagebox

import robot_test as rt

STEP_LINE = re.compile(r"T:(\d+) E:(-?\d+) L:(-?\d+) R:(-?\d+) V:([01])")
WOBBLE_BAND = 300        # error must cross from +300 to -300 (or back) to count as one wobble
GOOD_AVG_ERROR = 400     # average |error| below this = tracking well (2000 = line at an edge sensor)
WHEEL_LIMITS = (90, -15) # MAX_WHEEL_SPEED and MIN_WHEEL_SPEED in the sketch
SLOWEST_USEFUL_SPEED = 25  # TT motors stall below about this much power


# ---------------------------------------------------------------- robot links

class SerialRobot:
    """Talks to the real robot running TEST_MODE 6."""

    def __init__(self, port, out_queue):
        self.out = out_queue
        self.port = rt.serial.Serial(port, rt.BAUD, timeout=0.2)   # opening resets the Uno
        self.running = True
        threading.Thread(target=self._read, daemon=True).start()

    def _read(self):
        while self.running:
            try:
                raw = self.port.readline()
            except Exception as error:
                self.out.put(("status", f"Lost the robot: {error}"))
                return
            if raw:
                self.out.put(("line", raw.decode(errors="replace").strip()))

    def send(self, command):
        self.port.write((command + "\n").encode())
        time.sleep(0.03)                 # let the robot read one command at a time

    def close(self):
        self.running = False
        self.port.close()


class SimulatedRobot:
    """A rough model of the robot on a straight line, speaking the same commands."""

    def __init__(self, out_queue):
        self.out = out_queue
        self.kp, self.kd, self.speed = 0.012, 0.2, 50
        self.commands = queue.Queue()
        self.running = True
        threading.Thread(target=self._run, daemon=True).start()

    def send(self, command):
        self.commands.put(command)

    def close(self):
        self.running = False

    def _values(self):
        self.out.put(("line", f"VALUES kp={self.kp:.4f} kd={self.kd:.3f} speed={self.speed}"))

    def _run(self):
        self.out.put(("line", "RAI CAMP prototype test, TEST_MODE = 6"))
        self.out.put(("line", "TUNER READY"))
        self._values()
        while self.running:
            command = self.commands.get()
            if command.startswith("kp "):
                self.kp = float(command[3:])
            elif command.startswith("kd "):
                self.kd = float(command[3:])
            elif command.startswith("speed "):
                self.speed = int(command[6:])
            elif command == "cal":
                time.sleep(1.6)
                for i, (lo, hi) in enumerate([(98, 970), (112, 980), (124, 979), (116, 973), (137, 982)]):
                    self.out.put(("line", f"S{i + 1}\t{lo}\t{hi}\t{hi - lo}\t\tPASS"))
                self.out.put(("line", "CALIBRATION: PASS"))
            elif command == "go":
                self._values()
                self._drive()
                continue
            self._values()

    def _drive(self):
        """Robot 103 mm sensor arm, 133 mm wheel track, sensors span +-18 mm."""
        self.out.put(("line", "START"))
        y, heading = random.uniform(-6, 6), random.uniform(-0.12, 0.12)   # mm off the line, rad
        left = right = 0.0
        last_error, lost_since, t = 0, 0, 0
        length_ms = 1000 / (0.0058 * self.speed)       # a 1 m line takes this long
        while self.running:
            if not self.commands.empty() and self.commands.get() == "stop":
                self.out.put(("line", "END stopped"))
                return
            sensor_y = y + 103 * math.sin(heading) + random.gauss(0, 0.3)
            visible = abs(sensor_y) < 24 and t < length_ms
            if visible:
                error = int(max(-2000, min(2000, sensor_y * 111)))    # robot right of line = line to its left = +
            else:
                error = 2000 if last_error > 0 else -2000
            correction = self.kp * error + self.kd * (error - last_error)
            last_error = error
            want_left = max(-15, min(90, self.speed - int(correction)))
            want_right = max(-15, min(90, self.speed + int(correction)))
            left += (want_left - left) * 0.15                 # motors need time to speed up
            right += (want_right - right) * 0.15
            v_left, v_right = left * 0.0058, right * 0.0058   # mm per ms at that power
            heading += (v_left - v_right) / 133 * 10          # left faster -> turns right
            y += (v_left + v_right) / 2 * math.sin(heading) * 10
            heading += random.gauss(0, 0.004)                 # bumps in the floor
            self.out.put(("line", f"T:{t} E:{error} L:{want_left} R:{want_right} V:{1 if visible else 0}"))
            if visible:
                lost_since = t
            elif t - lost_since > 500:
                self.out.put(("line", "END line_end"))
                return
            if t > 10000:
                self.out.put(("line", "END time"))
                return
            t += 10
            time.sleep(0.01)


# ---------------------------------------------------------------- scoring

def score_run(steps, reason):
    """steps: list of (ms, error, left, right, visible). Returns a dict of numbers."""
    if not steps:
        return None
    # Cut off the end of the line: after the tape ends the robot swings around and its
    # sensors may brush the tape end for a few steps. Those are not real tracking.
    # The run "ends" at the last loss that is not followed by 200 ms (20 steps) of line.
    end = len(steps)
    if reason == "line_end":
        seen_in_a_row = 0
        for k in range(len(steps) - 1, -1, -1):        # walk backwards from the end
            seen_in_a_row = seen_in_a_row + 1 if steps[k][4] else 0
            if seen_in_a_row >= 20:                    # a real stretch of tracking
                end = k + seen_in_a_row
                break
    body = steps[:end] or steps
    errors = [abs(s[1]) for s in body]
    lost_moments = sum(1 for a, b in zip(body, body[1:]) if a[4] and not b[4])
    wobbles, side = 0, 0
    for s in body:
        if s[1] > WOBBLE_BAND and side < 0:
            wobbles += 1
        if s[1] < -WOBBLE_BAND and side > 0:
            wobbles += 1
        if abs(s[1]) > WOBBLE_BAND:
            side = 1 if s[1] > 0 else -1
    seconds = body[-1][0] / 1000 if body else 0
    # How often the steering slammed a wheel to full power or full reverse (%)
    slams = round(100 * sum(1 for s in body if s[2] in WHEEL_LIMITS or s[3] in WHEEL_LIMITS) / len(body))
    return {"seconds": round(seconds, 2), "avg_error": round(sum(errors) / len(errors)),
            "max_error": max(errors), "wobbles": wobbles, "lost": lost_moments, "slams": slams, "end": reason}


def hint_for(score, speed, best=None):
    """best = the best earlier run without losing the line (or None)."""
    if speed < SLOWEST_USEFUL_SPEED:
        return (f"Speed {speed} is too low: TT motors stall below ~{SLOWEST_USEFUL_SPEED}%, so the robot "
                "jerks or stops. Use 30-40 and fix the steering with KP/KD instead.")
    if score.get("slams", 0) > 15:
        return (f"Steering slams a wheel to full/reverse {score['slams']}% of the time: KD is too high "
                "(it over-reacts to every change). Halve KD.")
    if score["lost"] > 0:
        return ("Lost the line in the middle. Steer harder (raise KP by ~30%) "
                f"or slow down (speed {max(20, speed - 5)}).")
    if score["end"] == "line_end" and score["seconds"] < 1.0:
        return "Run ended very early: was the robot on the line? Calibrate again?"
    if best and score["avg_error"] > best["avg_error"] * 1.5:
        return (f"Worse than your best run (#{best['n']}: KP {best['kp']}, KD {best['kd']}, "
                f"speed {best['speed']}). Undo your last change: click run #{best['n']} in the table.")
    if score["wobbles"] >= 3:
        return ("Snaking left-right. Lower KP by ~20%. If it shakes fast and jittery instead, "
                "KD is too high: lower KD.")
    if score["avg_error"] > GOOD_AVG_ERROR:
        return "Lazy: it stays off-centre. Raise KP by ~30%."
    return f"Good run. Try more speed (speed {min(100, speed + 5)}) and see if it still holds."


# ---------------------------------------------------------------- window

class TunerApp(tk.Tk):
    def __init__(self, demo):
        super().__init__()
        self.title("RAI CAMP - straight-line tuner (test 6)")
        self.geometry("1080x700")
        self.demo = demo
        self.queue = queue.Queue()
        self.robot = None
        self.calibrated = False
        self.running = False
        self.steps = []               # this run
        self.previous_steps = []      # last run, drawn in grey
        self.runs = []                # all scored runs
        self.log_rows = []            # every line, for the saved log
        self.start_time = time.time()

        self.kp = tk.DoubleVar(value=float(rt.read_constant("KP")))
        self.kd = tk.DoubleVar(value=float(rt.read_constant("KD")))
        self.speed = tk.IntVar(value=int(rt.read_constant("BASE_SPEED")))

        self._build()
        self.bind("<space>", lambda e: self._go_or_stop())
        self.bind("<Escape>", lambda e: self._stop())
        self.after(30, self._poll)
        self.protocol("WM_DELETE_WINDOW", self._close)
        if demo:
            self.robot = SimulatedRobot(self.queue)
            self.status.set("DEMO: simulated robot")
        self._update_buttons()

    # ------------------------------------------------------------ layout

    def _build(self):
        top = ttk.Frame(self, padding=8)
        top.pack(fill="x")
        ttk.Label(top, text="Robot name:").pack(side="left")
        self.robot_name = tk.StringVar(value="proto")
        ttk.Entry(top, textvariable=self.robot_name, width=10).pack(side="left", padx=(4, 10))
        self.upload_button = ttk.Button(top, text="Upload test 6 + connect", command=lambda: self._connect(True))
        self.upload_button.pack(side="left")
        self.connect_button = ttk.Button(top, text="Connect only", command=lambda: self._connect(False))
        self.connect_button.pack(side="left", padx=6)
        self.status = tk.StringVar(value="USB in, L298N 5V -> VCC wire OFF, battery ON. Then connect.")
        ttk.Label(top, textvariable=self.status, foreground="#555").pack(side="left", padx=10)

        body = ttk.Frame(self, padding=(8, 0))
        body.pack(fill="both", expand=True)
        left = ttk.Frame(body)
        left.pack(side="left", fill="y", padx=(0, 8))

        sliders = ttk.LabelFrame(left, text="Values to try", padding=10)
        sliders.pack(fill="x")
        self._slider(sliders, "KP  (steer harder)", self.kp, 0.0, 0.10, "{:.4f}")
        self._slider(sliders, "KD  (calm wobbling)", self.kd, 0.0, 0.5, "{:.3f}")
        self._slider(sliders, "Speed  (%)", self.speed, 20, 100, "{:.0f}")

        actions = ttk.LabelFrame(left, text="Run", padding=10)
        actions.pack(fill="x", pady=8)
        ttk.Label(actions, text="1. Robot on the line, centred.", foreground="#555").pack(anchor="w")
        self.cal_button = ttk.Button(actions, text="Calibrate (robot spins)", command=self._calibrate)
        self.cal_button.pack(fill="x", pady=(2, 6))
        self.cal_result = tk.StringVar(value="Not calibrated yet")
        ttk.Label(actions, textvariable=self.cal_result).pack(anchor="w")
        ttk.Label(actions, text="2. Put it at the START of the straight.", foreground="#555").pack(anchor="w", pady=(8, 0))
        self.go_button = ttk.Button(actions, text="GO  (Space)", command=self._go)
        self.go_button.pack(fill="x", pady=2)
        self.stop_button = ttk.Button(actions, text="STOP  (Esc)", command=self._stop)
        self.stop_button.pack(fill="x", pady=2)

        save = ttk.LabelFrame(left, text="Keep the best", padding=10)
        save.pack(fill="x")
        self.save_button = ttk.Button(save, text="Save values to sketch + log", command=self._save)
        self.save_button.pack(fill="x")
        ttk.Label(save, text="Writes KP, KD, BASE_SPEED into\nprototype_test.ino for tests 4 and 5.",
                  foreground="#555").pack(anchor="w", pady=(4, 0))

        right = ttk.Frame(body)
        right.pack(side="left", fill="both", expand=True)
        graph = ttk.LabelFrame(right, text="Error while driving (0 = line centred; grey = previous run; red = line lost)",
                               padding=6)
        graph.pack(fill="both", expand=True)
        self.canvas = tk.Canvas(graph, bg="white", height=260, highlightthickness=0)
        self.canvas.pack(fill="both", expand=True)

        self.hint = tk.StringVar(value="Calibrate, then press GO.")
        ttk.Label(right, textvariable=self.hint, font=("TkDefaultFont", 12, "bold"),
                  wraplength=700, justify="left").pack(anchor="w", pady=6)

        table_frame = ttk.LabelFrame(right, text="Runs (better = low avg error, 0 lost, few wobbles, slams under 15%)", padding=6)
        table_frame.pack(fill="both", expand=True)
        columns = ("kp", "kd", "speed", "time", "avg", "max", "wobbles", "lost", "slams", "end")
        self.table = ttk.Treeview(table_frame, columns=columns, height=7)
        self.table.heading("#0", text="#")
        self.table.column("#0", width=36)
        titles = ("KP", "KD", "Speed", "Time s", "Avg err", "Max err", "Wobbles", "Lost", "Slams %", "Ended by")
        for col, title in zip(columns, titles):
            self.table.heading(col, text=title)
            self.table.column(col, width=66, anchor="center")
        self.table.pack(fill="both", expand=True)
        self.table.bind("<<TreeviewSelect>>", self._use_selected_run)
        ttk.Label(table_frame, text="Click a run to load its values back into the sliders.",
                  foreground="#555").pack(anchor="w")

    def _slider(self, parent, label, variable, low, high, fmt):
        row = ttk.Frame(parent)
        row.pack(fill="x", pady=4)
        ttk.Label(row, text=label).pack(anchor="w")
        line = ttk.Frame(row)
        line.pack(fill="x")
        shown = tk.StringVar(value=fmt.format(variable.get()))

        def moved(_=None):
            value = variable.get()
            if isinstance(variable, tk.IntVar):
                variable.set(int(round(value)))
            shown.set(fmt.format(variable.get()))

        ttk.Scale(line, from_=low, to=high, variable=variable, command=moved, length=200).pack(side="left")
        entry = ttk.Entry(line, textvariable=shown, width=8)
        entry.pack(side="left", padx=6)

        def typed(_=None):
            try:
                value = float(shown.get())
            except ValueError:
                return
            variable.set(int(value) if isinstance(variable, tk.IntVar) else value)
            moved()
        entry.bind("<Return>", typed)
        entry.bind("<FocusOut>", typed)
        variable.trace_add("write", lambda *a: shown.set(fmt.format(variable.get())))

    # ------------------------------------------------------------ robot

    def _connect(self, upload):
        try:
            port = rt.find_port(None)
        except SystemExit as error:
            self.status.set(str(error))
            return
        self.upload_button.config(state="disabled")
        self.connect_button.config(state="disabled")

        def work():
            try:
                if upload:
                    self.queue.put(("status", "Uploading test 6 ... (about 15 s)"))
                    rt.upload(6, port)
                self.queue.put(("connected", port))
            except SystemExit as error:
                self.queue.put(("status", f"Upload failed: {error}"))
                self.queue.put(("buttons", None))
        threading.Thread(target=work, daemon=True).start()

    def _send_values(self):
        self.robot.send(f"kp {self.kp.get():.4f}")
        self.robot.send(f"kd {self.kd.get():.3f}")
        self.robot.send(f"speed {int(self.speed.get())}")

    def _calibrate(self):
        self.calibrated = False
        self.cal_result.set("Calibrating... robot spins")
        self.robot.send("cal")
        self._update_buttons()

    def _go(self):
        if not (self.robot and self.calibrated) or self.running:
            return
        self._send_values()
        self.previous_steps = self.steps
        self.steps = []
        self.robot.send("go")

    def _stop(self):
        if self.robot:
            self.robot.send("stop")

    def _go_or_stop(self):
        if self.running:
            self._stop()
        else:
            self._go()

    def _update_buttons(self):
        ready = self.robot is not None
        self.cal_button.config(state="normal" if ready and not self.running else "disabled")
        self.go_button.config(state="normal" if ready and self.calibrated and not self.running else "disabled")
        self.stop_button.config(state="normal" if self.running else "disabled")
        self.save_button.config(state="normal" if self.runs else "disabled")

    # ------------------------------------------------------------ messages

    def _poll(self):
        while not self.queue.empty():
            kind, data = self.queue.get()
            if kind == "status":
                self.status.set(data)
            elif kind == "buttons":
                self.upload_button.config(state="normal")
                self.connect_button.config(state="normal")
            elif kind == "connected":
                try:
                    self.robot = SerialRobot(data, self.queue)
                    self.status.set(f"Connected to {data}. Waiting for the robot...")
                except Exception as error:
                    self.status.set(f"Could not open {data}: {error}")
                    self.upload_button.config(state="normal")
                    self.connect_button.config(state="normal")
            elif kind == "line":
                self._handle_line(data)
            self._update_buttons()
        if self.running:
            self._draw()
        self.after(30, self._poll)

    def _handle_line(self, text):
        self.log_rows.append((round(time.time() - self.start_time, 3), "run" if self.running else "idle", text))
        step = STEP_LINE.match(text)
        if step:
            self.steps.append(tuple(int(v) for v in step.groups()))
            return
        if text == "TUNER READY":
            self.status.set("Robot ready (test 6). Put it on the line and Calibrate.")
        elif re.search(r"TEST_MODE = (\d)", text) and not text.endswith("= 6"):
            self.status.set("The robot is not running test 6. Use 'Upload test 6 + connect'.")
        elif text.startswith("CALIBRATION:"):
            self.calibrated = text.endswith("PASS")
            self.cal_result.set("Calibration PASS" if self.calibrated else "Calibration FAIL: robot on the line?")
        elif text == "START":
            self.running = True
            self.hint.set("Driving...")
        elif text.startswith("END "):
            self.running = False
            self._finish_run(text[4:])
        elif text.startswith("VALUES"):
            self.status.set(f"Robot has: {text[7:]}")

    # ------------------------------------------------------------ results

    def _finish_run(self, reason):
        self._draw()
        score = score_run(self.steps, reason)
        if not score:
            self.hint.set("No data came back from that run.")
            return
        run = {"kp": round(self.kp.get(), 4), "kd": round(self.kd.get(), 3), "speed": int(self.speed.get()), **score}
        self.runs.append(run)
        n = len(self.runs)
        self.table.insert("", "end", iid=str(n - 1), text=str(n),
                          values=(run["kp"], run["kd"], run["speed"], run["seconds"], run["avg_error"],
                                  run["max_error"], run["wobbles"], run["lost"], run["slams"], run["end"]))
        self.table.see(str(n - 1))
        earlier = [dict(r, n=i + 1) for i, r in enumerate(self.runs[:-1]) if r["lost"] == 0]
        best = min(earlier, key=lambda r: r["avg_error"]) if earlier else None
        self.hint.set(f"Run {n}: " + hint_for(score, run["speed"], best))

    def _use_selected_run(self, _=None):
        chosen = self.table.selection()
        if not chosen:
            return
        run = self.runs[int(chosen[0])]
        self.kp.set(run["kp"])
        self.kd.set(run["kd"])
        self.speed.set(run["speed"])

    def _save(self):
        robot = self.robot_name.get().strip() or "proto"
        kp, kd, speed = round(self.kp.get(), 4), round(self.kd.get(), 3), int(self.speed.get())
        if not messagebox.askyesno("Save to sketch",
                                   f"Write these into prototype_test.ino?\n\nKP = {kp}\nKD = {kd}\nBASE_SPEED = {speed}\n\n"
                                   "If you change BASE_SPEED, DRIVE_TO_AXLE_MS for test 5\nmay need scaling too."):
            return
        today = time.strftime("%Y-%m-%d")
        rt.write_constant("KP", f"{kp}", f"tuned with tune_gui.py on {today}")
        rt.write_constant("KD", f"{kd}", f"tuned with tune_gui.py on {today}")
        rt.write_constant("BASE_SPEED", f"{speed}", f"tuned with tune_gui.py on {today}")
        good = [r for r in self.runs if r["kp"] == kp and r["kd"] == kd and r["speed"] == speed]
        verdict = "PASS" if good and all(r["lost"] == 0 for r in good) else "FAIL"
        log_path = rt.save_log(robot, 6, self.log_rows)
        rt.save_result(robot, 6, {"verdict": verdict, "kp": kp, "kd": kd, "speed": speed, "runs": self.runs},
                       log_path)
        messagebox.showinfo("Saved", f"Sketch updated, and {len(self.runs)} runs saved:\n{log_path}\n\n"
                                     "Upload test 4 or 5 to drive with these values.")

    # ------------------------------------------------------------ graph

    def _draw(self):
        c = self.canvas
        c.delete("all")
        w, h = max(c.winfo_width(), 200), max(c.winfo_height(), 120)
        pad = 34
        mid = h / 2
        longest = max([s[0] for s in self.steps + self.previous_steps] + [3000])

        def xy(ms, err):
            return pad + (w - pad - 8) * ms / longest, mid - (h / 2 - 12) * err / 2000

        for err, label in ((2000, "+2000 line far left"), (0, "0"), (-2000, "-2000 line far right")):
            y = xy(0, err)[1]
            c.create_line(pad, y, w - 8, y, fill="#ddd" if err else "#999")
            c.create_text(pad + 4, y + (10 if err > 0 else -10 if err < 0 else -8), text=label, anchor="w",
                          fill="#888", font=("TkDefaultFont", 9))
        for s in self.steps:
            if not s[4]:
                x = xy(s[0], 0)[0]
                c.create_line(x, 12, x, h - 12, fill="#ffd6d6")
        for steps, colour in ((self.previous_steps, "#bbb"), (self.steps, "#1f6feb")):
            points = [coord for s in steps for coord in xy(s[0], s[1])]
            if len(points) >= 4:
                c.create_line(*points, fill=colour, width=2)
        seconds = longest / 1000
        for sec in range(0, int(seconds) + 1):
            x = xy(sec * 1000, 0)[0]
            c.create_text(x, h - 4, text=f"{sec}s", anchor="s", fill="#888", font=("TkDefaultFont", 9))

    def _close(self):
        if self.robot:
            try:
                self.robot.send("stop")
            except Exception:
                pass
            self.robot.close()
        self.destroy()


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--demo", action="store_true", help="simulated robot, no hardware needed")
    TunerApp(parser.parse_args().demo).mainloop()


if __name__ == "__main__":
    main()
