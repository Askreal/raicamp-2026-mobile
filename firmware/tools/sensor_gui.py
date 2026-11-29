#!/usr/bin/env python3
"""RAI CAMP 2026 - guided sensor check with a window.

Shows the 5 line sensors live as bars and tells you, step by step, where to
put the robot: first on white, then with the black line under S1, S2 ... S5,
then in the air. At the end it shows white/black/contrast for every sensor,
PASS/FAIL, which way round the sensors read, and how much the neighbours
see the line (tells you if the sensor spacing suits the line width).

  python3 sensor_gui.py            # real robot on USB
  python3 sensor_gui.py --demo     # fake sensors, to try the window

Results are saved the same way as robot_test.py (firmware/test_logs/<robot>/),
so `python3 robot_test.py summary` shows them too.

Power rule: with USB plugged in, disconnect the wire L298N 5V -> shield VCC.
"""

import argparse
import queue
import random
import statistics
import threading
import time
import tkinter as tk
from tkinter import ttk, messagebox

import robot_test as rt          # upload, sketch settings and saving are shared

SENSORS = rt.SENSORS
RECORD_SECONDS = 3
BAR_MAX = 1023

# Every step of the guided check: (step tag, title, what to do, which sensor gets the line)
STEPS = [("white", "All sensors on WHITE",
          "Put the robot flat on a white part of the board.\nNo black line under any sensor.", None)]
for n in range(1, SENSORS + 1):
    STEPS.append((f"black_S{n}", f"Black line under S{n}",
                  f"Slide the robot sideways until the black line is\nexactly under sensor S{n} "
                  f"(bar S{n} turns orange).\nKeep the robot flat on the board.", n - 1))
STEPS.append(("air", "Robot in the AIR",
              "Lift the robot about 10 cm off the board.\n(Shows what 'nothing below' reads.)", None))


class SensorSource:
    """Reads 'S1:.. S2:..' lines from the robot (or makes fake ones) in the background."""

    def __init__(self, out_queue, port=None, demo_step=None):
        self.out = out_queue
        self.port_name = port
        self.demo_step = demo_step     # function -> current step index (demo only)
        self.running = True
        self.serial = None
        threading.Thread(target=self._run, daemon=True).start()

    def _run(self):
        if self.demo_step:
            self._run_demo()
            return
        try:
            self.serial = rt.serial.Serial(self.port_name, rt.BAUD, timeout=0.2)
        except Exception as error:
            self.out.put(("status", f"Could not open {self.port_name}: {error}"))
            return
        self.out.put(("status", f"Connected to {self.port_name}"))
        while self.running:
            try:
                raw = self.serial.readline()
            except Exception as error:
                self.out.put(("status", f"Lost the robot: {error}"))
                return
            text = raw.decode(errors="replace").strip()
            values = [int(v) for _, v in rt.DATA_LINE.findall(text)]
            if len(values) == SENSORS:
                self.out.put(("values", values, text))

    def _run_demo(self):
        self.out.put(("status", "DEMO mode: fake sensors"))
        white = [966, 977, 976, 968, 978]   # measured on the prototype, 2026-11-29
        black = 170
        while self.running:
            tag, _, _, target = STEPS[min(self.demo_step(), len(STEPS) - 1)]
            values = []
            for i in range(SENSORS):
                if tag == "air":
                    v = 115
                elif target is not None:
                    v = white[i] + (black - white[i]) * max(0, 1 - abs(i - target) * 0.35)
                else:
                    v = white[i]
                values.append(int(v + random.randint(-6, 6)))
            text = " ".join(f"S{i + 1}:{v}" for i, v in enumerate(values))
            self.out.put(("values", values, text))
            time.sleep(0.05)

    def stop(self):
        self.running = False
        if self.serial:
            self.serial.close()


class SensorCheckApp(tk.Tk):
    def __init__(self, demo):
        super().__init__()
        self.title("RAI CAMP - sensor check")
        self.geometry("980x640")
        self.demo = demo
        self.queue = queue.Queue()
        self.source = None
        self.latest = [0] * SENSORS
        self.rows = []                     # (seconds, step tag, line) for the log file
        self.start_time = time.time()
        self.step_index = 0
        self.recording_tag = "between"
        self.measured = {}                 # step tag -> list of 5 medians
        self.min_contrast = int(rt.read_constant("MIN_CONTRAST"))
        self.result = None

        self._build_top_bar()
        self._build_bars()
        self._build_instructions()
        self._build_results()
        self._show_step()
        self.after(50, self._poll)
        self.protocol("WM_DELETE_WINDOW", self._close)
        if demo:
            self._connect(port=None)

    # ------------------------------------------------------------ layout

    def _build_top_bar(self):
        bar = ttk.Frame(self, padding=8)
        bar.pack(fill="x")
        ttk.Label(bar, text="Robot name:").pack(side="left")
        self.robot_name = tk.StringVar(value="proto")
        ttk.Entry(bar, textvariable=self.robot_name, width=12).pack(side="left", padx=(4, 12))
        self.upload_button = ttk.Button(bar, text="Upload test 1 + connect",
                                        command=lambda: self._connect_clicked(upload=True))
        self.upload_button.pack(side="left")
        self.connect_button = ttk.Button(bar, text="Connect only",
                                         command=lambda: self._connect_clicked(upload=False))
        self.connect_button.pack(side="left", padx=6)
        self.status = tk.StringVar(value="Plug in USB (L298N 5V -> VCC wire OFF), then press a button.")
        ttk.Label(bar, textvariable=self.status, foreground="#555").pack(side="left", padx=12)

    def _build_bars(self):
        frame = ttk.LabelFrame(self, text="Live sensors (seen from behind the robot: S5 left ... S1 right)",
                               padding=8)
        frame.pack(side="left", fill="both", expand=True, padx=8, pady=4)
        self.canvas = tk.Canvas(frame, width=460, height=360, bg="white", highlightthickness=0)
        self.canvas.pack(fill="both", expand=True)
        self.line_hint = tk.StringVar(value="")
        ttk.Label(frame, textvariable=self.line_hint, font=("TkDefaultFont", 12, "bold")).pack(pady=4)

    def _build_instructions(self):
        frame = ttk.LabelFrame(self, text="What to do", padding=12)
        frame.pack(side="top", fill="both", expand=True, padx=8, pady=4)
        self.step_title = tk.StringVar()
        self.step_text = tk.StringVar()
        ttk.Label(frame, textvariable=self.step_title, font=("TkDefaultFont", 16, "bold")).pack(anchor="w")
        ttk.Label(frame, textvariable=self.step_text, font=("TkDefaultFont", 12),
                  justify="left").pack(anchor="w", pady=10)
        self.check_text = tk.StringVar()
        self.check_label = ttk.Label(frame, textvariable=self.check_text, font=("TkDefaultFont", 12))
        self.check_label.pack(anchor="w")
        buttons = ttk.Frame(frame)
        buttons.pack(anchor="w", pady=10)
        self.record_button = ttk.Button(buttons, text=f"Record ({RECORD_SECONDS} s)", command=self._record)
        self.record_button.pack(side="left")
        ttk.Button(buttons, text="Back", command=self._back).pack(side="left", padx=6)
        self.skip_button = ttk.Button(buttons, text="Skip", command=self._next_step)
        self.skip_button.pack(side="left")
        self.progress = ttk.Progressbar(frame, length=320, maximum=RECORD_SECONDS * 20)
        self.progress.pack(anchor="w")

    def _build_results(self):
        frame = ttk.LabelFrame(self, text="Results", padding=8)
        frame.pack(side="top", fill="both", expand=True, padx=8, pady=4)
        columns = ("white", "black", "contrast", "result", "neighbours")
        self.table = ttk.Treeview(frame, columns=columns, height=5)
        self.table.heading("#0", text="Sensor")
        self.table.column("#0", width=60)
        for col, text, width in zip(columns, ("White", "Black", "Contrast", "Result", "Neighbours see line"),
                                    (60, 60, 70, 60, 140)):
            self.table.heading(col, text=text)
            self.table.column(col, width=width, anchor="center")
        self.table.pack(fill="x")
        self.summary = tk.StringVar()
        ttk.Label(frame, textvariable=self.summary, justify="left", wraplength=460).pack(anchor="w", pady=4)
        buttons = ttk.Frame(frame)
        buttons.pack(anchor="w")
        self.save_button = ttk.Button(buttons, text="Save results", command=self._save, state="disabled")
        self.save_button.pack(side="left")
        self.apply_button = ttk.Button(buttons, text="Write setting into sketch", command=self._apply,
                                       state="disabled")
        self.apply_button.pack(side="left", padx=6)

    # ------------------------------------------------------------ connecting

    def _connect_clicked(self, upload):
        try:
            port = rt.find_port(None)
        except SystemExit as error:
            self.status.set(str(error))
            return
        self.upload_button.config(state="disabled")
        self.connect_button.config(state="disabled")
        if not upload:
            self._connect(port)
            return
        self.status.set("Uploading test 1 ... (about 15 s)")

        def do_upload():
            try:
                rt.upload(1, port)
                self.queue.put(("uploaded", port))
            except SystemExit as error:
                self.queue.put(("status", f"Upload failed: {error}"))
                self.queue.put(("buttons",))
        threading.Thread(target=do_upload, daemon=True).start()

    def _connect(self, port):
        if self.source:
            self.source.stop()
        demo_step = (lambda: self.step_index) if self.demo else None
        self.source = SensorSource(self.queue, port, demo_step)

    # ------------------------------------------------------------ live update

    def _poll(self):
        while not self.queue.empty():
            message = self.queue.get()
            kind = message[0]
            if kind == "values":
                self.latest = message[1]
                self.rows.append((round(time.time() - self.start_time, 3), self.recording_tag, message[2]))
            elif kind == "status":
                self.status.set(message[1])
            elif kind == "uploaded":
                self._connect(message[1])
            elif kind == "buttons":
                self.upload_button.config(state="normal")
                self.connect_button.config(state="normal")
        self._draw_bars()
        self._update_check()
        self.after(50, self._poll)

    def line_sensor(self):
        """Index of the sensor that sees the line now (furthest from its white value), or None."""
        white = self.measured.get("white")
        if not white:
            return None
        differences = [abs(v - w) for v, w in zip(self.latest, white)]
        if sum(d > self.min_contrast for d in differences) >= 4:
            return None                    # (almost) all dark = robot lifted, not a line
        best = max(range(SENSORS), key=lambda i: differences[i])
        return best if differences[best] > self.min_contrast else None

    def _draw_bars(self):
        c = self.canvas
        c.delete("all")
        width, height = c.winfo_width(), c.winfo_height()
        top, bottom = 20, height - 40
        slot = width / SENSORS
        under_line = self.line_sensor()
        target = STEPS[self.step_index][3] if self.step_index < len(STEPS) else None

        def y_of(value):
            return bottom - (bottom - top) * value / BAR_MAX

        for i, value in enumerate(self.latest):
            place = SENSORS - 1 - i            # S1 is on the robot's RIGHT, so draw it on the right
            x0, x1 = place * slot + slot * 0.2, place * slot + slot * 0.8
            colour = "#f08c00" if i == under_line else "#8a99a8"
            c.create_rectangle(x0, y_of(value), x1, bottom, fill=colour, outline="")
            c.create_text((x0 + x1) / 2, y_of(value) - 10, text=str(value), font=("TkDefaultFont", 11))
            name = f"S{i + 1}" + (" (right)" if i == 0 else " (left)" if i == SENSORS - 1 else "")
            weight = "bold" if i == target else "normal"
            c.create_text((x0 + x1) / 2, bottom + 16, text=name, font=("TkDefaultFont", 11, weight))
            if "white" in self.measured:   # dashed line = this sensor's white level
                y = y_of(self.measured["white"][i])
                c.create_line(x0 - 4, y, x1 + 4, y, dash=(4, 3), fill="#2b8a3e", width=2)
        c.create_line(0, bottom, width, bottom, fill="#ccc")
        if "white" in self.measured:
            c.create_text(8, 10, text="green dashes = white level", anchor="w", fill="#2b8a3e")

        if not self.source:
            self.line_hint.set("Not connected")
        elif "white" not in self.measured:
            self.line_hint.set("Measure WHITE first, then the line will be found automatically")
        elif under_line is None:
            white = self.measured["white"]
            dark = sum(abs(v - w) > self.min_contrast for v, w in zip(self.latest, white))
            self.line_hint.set("All sensors dark: robot lifted?" if dark >= 4 else "No line seen")
        else:
            self.line_hint.set(f"Line is under S{under_line + 1}")

    def _update_check(self):
        """Tell the person whether the robot is placed right for this step."""
        if self.step_index >= len(STEPS) or self.recording_tag != "between":
            return
        tag, _, _, target = STEPS[self.step_index]
        if not self.source:
            self.check_text.set("Connect the robot first (button at the top).")
            self.record_button.config(state="disabled")
            return
        self.record_button.config(state="normal")
        if target is None:
            self.check_text.set("Press Record when the robot is in place and still.")
        elif self.line_sensor() == target:
            self.check_text.set(f"OK: the line is under S{target + 1}. Press Record.")
        else:
            seen = self.line_sensor()
            where = f"S{seen + 1}" if seen is not None else "no sensor"
            self.check_text.set(f"Not yet: the line is under {where}. Move it to S{target + 1}.")

    # ------------------------------------------------------------ steps

    def _show_step(self):
        if self.step_index >= len(STEPS):
            self.step_title.set("All done")
            self.step_text.set("See the results below. Press 'Save results' to keep them.")
            self.check_text.set("")
            self.record_button.config(state="disabled")
            self.skip_button.config(state="disabled")
            self.progress["value"] = 0
            self._finish()
            return
        _, title, text, _ = STEPS[self.step_index]
        self.step_title.set(f"Step {self.step_index + 1} of {len(STEPS)}: {title}")
        self.step_text.set(text)
        self.skip_button.config(state="normal" if STEPS[self.step_index][0] == "air" else "disabled")
        self.progress["value"] = 0

    def _record(self):
        tag = STEPS[self.step_index][0]
        self.recording_tag = tag
        self.record_button.config(state="disabled")
        self.check_text.set("Recording... keep the robot still.")
        self.progress["value"] = 0
        self._tick_recording(tag, 0)

    def _tick_recording(self, tag, ticks):
        if ticks < RECORD_SECONDS * 20:
            self.progress["value"] = ticks
            self.after(50, self._tick_recording, tag, ticks + 1)
            return
        self.recording_tag = "between"
        readings = [[int(v) for _, v in rt.DATA_LINE.findall(text)]
                    for _, step, text in self.rows if step == tag]
        readings = [r for r in readings if len(r) == SENSORS]
        if not readings:
            messagebox.showwarning("No data", "No sensor readings came in. Is the robot connected?")
            return
        self.measured[tag] = [statistics.median(r[i] for r in readings) for i in range(SENSORS)]
        moved = any(max(r[i] for r in readings) - min(r[i] for r in readings) > 80 for i in range(SENSORS))
        if moved and not messagebox.askyesno(
                "Robot moved?", "The readings changed a lot while recording.\nKeep this measurement anyway?"):
            del self.measured[tag]
            return
        self._next_step()

    def _next_step(self):
        self.step_index += 1
        self._show_step()

    def _back(self):
        if self.step_index > 0:
            self.step_index -= 1
            self.measured.pop(STEPS[self.step_index][0], None)
            self.save_button.config(state="disabled")
            self.apply_button.config(state="disabled")
            self._show_step()

    # ------------------------------------------------------------ results

    def _finish(self):
        white = self.measured.get("white")
        if not white:
            return
        self.table.delete(*self.table.get_children())
        sensors = []
        for i in range(SENSORS):
            black_step = self.measured.get(f"black_S{i + 1}")
            black = black_step[i]
            contrast = abs(black - white[i])
            # How much of the line the neighbours see when it is centred under this sensor (0-100 %).
            neighbours = []
            for j in (i - 1, i + 1):
                if 0 <= j < SENSORS:
                    j_contrast = abs(self.measured[f"black_S{j + 1}"][j] - white[j])
                    if j_contrast <= self.min_contrast:
                        continue           # that neighbour's own step failed: can't compare
                    neighbours.append(round(100 * abs(black_step[j] - white[j]) / j_contrast))
            passed = contrast > self.min_contrast
            sensors.append({"sensor": f"S{i + 1}", "white": white[i], "black": black, "contrast": contrast,
                            "black_is_low": black < white[i], "neighbours_percent": neighbours})
            self.table.insert("", "end", text=f"S{i + 1}",
                              values=(f"{white[i]:.0f}", f"{black:.0f}", f"{contrast:.0f}",
                                      "PASS" if passed else "FAIL", " / ".join(f"{n}%" for n in neighbours)))

        directions = {s["black_is_low"] for s in sensors}
        all_pass = all(s["contrast"] > self.min_contrast for s in sensors) and len(directions) == 1
        lines = [f"TEST 1: {'PASS' if all_pass else 'FAIL'}  (contrast must be above {self.min_contrast})"]
        self.result = {"verdict": "PASS" if all_pass else "FAIL", "method": "sensor_gui", "sensors": sensors}
        if "air" in self.measured:
            self.result["air"] = self.measured["air"]
        if len(directions) == 1:
            black_low = directions.pop()
            self.result["BLACK_GIVES_LOW_NUMBER"] = black_low
            lines.append(f"Black reads {'LOWER' if black_low else 'HIGHER'} than white "
                         f"-> BLACK_GIVES_LOW_NUMBER = {'true' if black_low else 'false'}")
            self.apply_button.config(state="normal")
        else:
            lines.append("Sensors disagree on black vs white: check the wiring of the odd one.")
        # Spacing check: neighbours should see a little of the line, otherwise there is a blind gap.
        lowest = min((n for s in sensors for n in s["neighbours_percent"]), default=None)
        if lowest is None:
            lines.append("Spacing: not enough good steps to check. Redo the failed ones.")
        elif lowest < 10:
            lines.append(f"Spacing: a neighbour sees only {lowest}% of the line -> the line may be lost "
                         "BETWEEN sensors. Check in test 2, maybe sensors closer in the CAD.")
        else:
            lines.append(f"Spacing OK: neighbours always see at least {lowest}% of the line.")
        self.summary.set("\n".join(lines))
        self.save_button.config(state="normal")

    def _save(self):
        robot = self.robot_name.get().strip() or "proto"
        log_path = rt.save_log(robot, 1, self.rows)
        rt.save_result(robot, 1, self.result, log_path)
        messagebox.showinfo("Saved", f"Saved for robot '{robot}':\n{log_path}")

    def _apply(self):
        value = self.result["BLACK_GIVES_LOW_NUMBER"]
        if messagebox.askyesno("Write into sketch",
                               f"Set BLACK_GIVES_LOW_NUMBER = {'true' if value else 'false'} "
                               "in prototype_test.ino?"):
            rt.apply_settings({"BLACK_GIVES_LOW_NUMBER": value})
            messagebox.showinfo("Done", "Sketch updated. Upload it again to use the new setting.")

    def _close(self):
        if self.source:
            self.source.stop()
        self.destroy()


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--demo", action="store_true", help="fake sensors, no robot needed")
    args = parser.parse_args()
    SensorCheckApp(args.demo).mainloop()


if __name__ == "__main__":
    main()
