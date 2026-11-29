#!/usr/bin/env python3
"""RAI CAMP 2026 - junction check (TEST 7).

The robot follows the line, and at the first junction (or dead end) it STOPS
and says what it found: LEFT_CORNER, RIGHT_CORNER, T, LEFT_STRAIGHT,
RIGHT_STRAIGHT, CROSS or DEAD_END. You press Correct or Wrong, put the robot
before the next junction, and press GO again. At the end you get a score per
junction type.

  python3 junction_gui.py            # real robot on USB
  python3 junction_gui.py --demo     # simulated robot

No cable long enough? Use TEST 8: "Upload test 8 (no cable)", then each power-on
of the robot is one run, saved in its EEPROM. Plug USB back in and press
"Read robot memory" to check the saved runs here one by one.

Power rule: USB plugged in -> L298N 5V -> shield VCC wire disconnected, battery ON.
Give the USB cable slack.
"""

import argparse
import queue
import random
import re
import threading
import time
import tkinter as tk
from tkinter import ttk, messagebox

import robot_test as rt
from tune_gui import SerialRobot

TYPES = ["LEFT_CORNER", "RIGHT_CORNER", "T", "LEFT_STRAIGHT", "RIGHT_STRAIGHT", "CROSS", "DEAD_END"]
NICE = {"LEFT_CORNER": "LEFT corner", "RIGHT_CORNER": "RIGHT corner", "T": "T  (left + right)",
        "LEFT_STRAIGHT": "LEFT + straight", "RIGHT_STRAIGHT": "RIGHT + straight", "CROSS": "CROSS",
        "DEAD_END": "DEAD END", "STRAIGHT_ONLY": "straight only (?)"}
JUNCTION_LINE = re.compile(r"JUNCTION left=([01]) straight=([01]) right=([01]) type=(\w+)")
RUN_LINE = re.compile(r"RUN (\d+) left=([01]) straight=([01]) right=([01]) type=(\w+) samples=(\d+)")
LOST_SAMPLE = 127          # test 8 stores error / 16 in one byte; 127 = line lost
SAMPLE_MS = 20             # test 8 saves one sample every 20 ms


class SimulatedRobot:
    """Pretends to drive to a random junction, for trying the window."""

    def __init__(self, out_queue):
        self.out = out_queue
        self.out.put(("line", "JUNCTION TEST READY"))

    def send(self, command):
        if command == "cal":
            threading.Timer(1.5, lambda: self.out.put(("line", "CALIBRATION: PASS"))).start()
        elif command == "go":
            self.out.put(("line", "START"))
            kind = random.choice(TYPES)
            left = int(kind in ("LEFT_CORNER", "T", "LEFT_STRAIGHT", "CROSS"))
            right = int(kind in ("RIGHT_CORNER", "T", "RIGHT_STRAIGHT", "CROSS"))
            straight = int(kind in ("LEFT_STRAIGHT", "RIGHT_STRAIGHT", "CROSS"))
            text = f"JUNCTION left={left} straight={straight} right={right} type={kind}"
            threading.Timer(1.2, lambda: (self.out.put(("line", text)),
                                          self.out.put(("line", "END junction")))).start()
        elif command == "dump":                       # pretend 3 runs were saved
            self.out.put(("line", "LOG BEGIN used=180 of 1021"))
            for run, (bits, kind) in enumerate([("101", "T"), ("111", "CROSS"), ("100", "LEFT_CORNER")], 1):
                errors = [round(20 * random.uniform(-1, 1) - 8) for _ in range(55)] + [LOST_SAMPLE] * (run == 2)
                self.out.put(("line", f"RUN {run} left={bits[0]} straight={bits[1]} right={bits[2]} "
                                      f"type={kind} samples={len(errors)}"))
                self.out.put(("line", "E " + " ".join(map(str, errors))))
            self.out.put(("line", "LOG END"))
        elif command == "clear":
            self.out.put(("line", "LOG CLEARED"))

    def close(self):
        pass


class JunctionApp(tk.Tk):
    def __init__(self, demo):
        super().__init__()
        self.title("RAI CAMP - junction check (test 7)")
        self.geometry("980x640")
        self.queue = queue.Queue()
        self.robot = None
        self.calibrated = False
        self.running = False
        self.last = None              # (left, straight, right, type) of the last junction
        self.results = []             # dicts: seen, real, correct
        self.pending = []             # test 8: runs read from the robot, not yet checked
        self.reading_run = None       # test 8: the RUN line waiting for its "E" line
        self.current_errors = None    # test 8: error samples of the run on screen
        self.from_memory = False      # results came from test 8 (EEPROM)?
        self.want = "dump"            # what to send when the test 8 robot says LOGGER READY
        self.log_rows = []
        self.start_time = time.time()
        self._build()
        self.bind("<space>", lambda e: self._go())
        self.bind("<Escape>", lambda e: self.robot and self.robot.send("stop"))
        self.bind("y", lambda e: self._mark(True))
        self.bind("n", lambda e: self._mark(False))
        if demo:
            self.robot = SimulatedRobot(self.queue)
        self.after(30, self._poll)
        self._update_buttons()

    # ------------------------------------------------------------ layout

    def _build(self):
        top = ttk.Frame(self, padding=8)
        top.pack(fill="x")
        ttk.Label(top, text="Robot name:").pack(side="left")
        self.robot_name = tk.StringVar(value="proto")
        ttk.Entry(top, textvariable=self.robot_name, width=10).pack(side="left", padx=(4, 10))
        self.upload_button = ttk.Button(top, text="Upload test 7 + connect", command=lambda: self._connect(True))
        self.upload_button.pack(side="left")
        self.connect_button = ttk.Button(top, text="Connect only", command=lambda: self._connect(False))
        self.connect_button.pack(side="left", padx=6)
        ttk.Separator(top, orient="vertical").pack(side="left", fill="y", padx=6)
        ttk.Label(top, text="No cable:").pack(side="left")
        self.upload8_button = ttk.Button(top, text="Upload test 8", command=lambda: self._connect(True, 8))
        self.upload8_button.pack(side="left", padx=4)
        self.read_button = ttk.Button(top, text="Read robot memory", command=lambda: self._read_memory("dump"))
        self.read_button.pack(side="left")
        self.clear_button = ttk.Button(top, text="Clear memory", command=self._clear_memory)
        self.clear_button.pack(side="left", padx=4)
        status_row = ttk.Frame(self, padding=(8, 0))
        status_row.pack(fill="x")
        self.status = tk.StringVar(value="USB in, L298N 5V -> VCC wire OFF, battery ON. Then connect.")
        ttk.Label(status_row, textvariable=self.status, foreground="#555").pack(side="left")

        body = ttk.Frame(self, padding=(8, 0))
        body.pack(fill="both", expand=True)
        left = ttk.Frame(body)
        left.pack(side="left", fill="y", padx=(0, 8))

        run = ttk.LabelFrame(left, text="Run", padding=10)
        run.pack(fill="x")
        ttk.Label(run, text="1. Robot on a straight line.", foreground="#555").pack(anchor="w")
        self.cal_button = ttk.Button(run, text="Calibrate (robot spins)", command=self._calibrate)
        self.cal_button.pack(fill="x", pady=(2, 4))
        self.cal_result = tk.StringVar(value="Not calibrated yet")
        ttk.Label(run, textvariable=self.cal_result).pack(anchor="w")
        ttk.Label(run, text="2. Put it ~20 cm BEFORE a junction,\n    centred on the line.",
                  foreground="#555").pack(anchor="w", pady=(8, 0))
        self.go_button = ttk.Button(run, text="GO  (Space)", command=self._go)
        self.go_button.pack(fill="x", pady=2)
        ttk.Label(run, text="It stops at the first junction it finds.", foreground="#555").pack(anchor="w")

        score = ttk.LabelFrame(left, text="Score per junction type", padding=10)
        score.pack(fill="x", pady=8)
        self.score_text = tk.StringVar(value="No junctions yet.")
        ttk.Label(score, textvariable=self.score_text, font="TkFixedFont", justify="left").pack(anchor="w")
        self.save_button = ttk.Button(left, text="Save results", command=self._save)
        self.save_button.pack(fill="x")

        right = ttk.Frame(body)
        right.pack(side="left", fill="both", expand=True)
        seen = ttk.LabelFrame(right, text="The robot says", padding=10)
        seen.pack(fill="x")
        row = ttk.Frame(seen)
        row.pack(fill="x")
        self.canvas = tk.Canvas(row, width=170, height=170, bg="white", highlightthickness=0)
        self.canvas.pack(side="left")
        words = ttk.Frame(row)
        words.pack(side="left", fill="both", expand=True, padx=16)
        self.seen_text = tk.StringVar(value="-")
        ttk.Label(words, textvariable=self.seen_text, font=("TkDefaultFont", 26, "bold")).pack(anchor="w")
        self.detail_text = tk.StringVar(value="")
        ttk.Label(words, textvariable=self.detail_text, foreground="#555").pack(anchor="w")
        self.graph = tk.Canvas(words, width=420, height=70, bg="white", highlightthickness=0)
        buttons = ttk.Frame(words)
        buttons.pack(anchor="w", pady=10)
        self.ok_button = ttk.Button(buttons, text="Correct  (Y)", command=lambda: self._mark(True))
        self.ok_button.pack(side="left")
        self.bad_button = ttk.Button(buttons, text="Wrong  (N)", command=lambda: self._mark(False))
        self.bad_button.pack(side="left", padx=6)
        ttk.Label(words, text="If wrong, it really was:").pack(anchor="w")
        self.real_type = tk.StringVar(value=TYPES[0])
        ttk.Combobox(words, textvariable=self.real_type, values=TYPES, state="readonly", width=18).pack(anchor="w")

        table_frame = ttk.LabelFrame(right, text="All junctions", padding=6)
        table_frame.pack(fill="both", expand=True, pady=8)
        self.table = ttk.Treeview(table_frame, columns=("seen", "real", "ok"), height=10)
        self.table.heading("#0", text="#")
        self.table.column("#0", width=40)
        for col, title in (("seen", "Robot said"), ("real", "Really was"), ("ok", "Correct?")):
            self.table.heading(col, text=title)
            self.table.column(col, width=170, anchor="center")
        self.table.pack(fill="both", expand=True)
        self._draw(None)

    # ------------------------------------------------------------ robot

    def _connect(self, upload, mode=7):
        try:
            port = rt.find_port(None)
        except SystemExit as error:
            self.status.set(str(error))
            return
        if self.robot:
            self.robot.close()                 # free the port (upload needs it too)
            self.robot = None
        self.upload_button.config(state="disabled")
        self.connect_button.config(state="disabled")

        def work():
            try:
                if upload:
                    self.queue.put(("status", f"Uploading test {mode} ... (about 15 s)"))
                    rt.upload(mode, port)
                self.queue.put(("connected", port))
            except SystemExit as error:
                self.queue.put(("status", f"Upload failed: {error}"))
                self.queue.put(("buttons", None))
        threading.Thread(target=work, daemon=True).start()

    def _read_memory(self, command):
        """Test 8: connect; when the robot says LOGGER READY we send dump or clear."""
        self.want = command
        if isinstance(self.robot, SimulatedRobot):
            self.robot.send(command)
            return
        self._connect(False, 8)

    def _clear_memory(self):
        if messagebox.askyesno("Clear robot memory?",
                               "Delete every run saved on the robot?\n"
                               "Do this only after you checked them here."):
            self._read_memory("clear")

    def _calibrate(self):
        self.calibrated = False
        self.cal_result.set("Calibrating... robot spins")
        self.robot.send("cal")

    def _go(self):
        if not (self.robot and self.calibrated) or self.running or self.last:
            return
        self.robot.send("go")

    def _update_buttons(self):
        ready = self.robot is not None and not self.running
        waiting = self.last is not None
        self.cal_button.config(state="normal" if ready and not waiting else "disabled")
        self.go_button.config(state="normal" if ready and self.calibrated and not waiting else "disabled")
        self.ok_button.config(state="normal" if waiting else "disabled")
        self.bad_button.config(state="normal" if waiting else "disabled")
        self.save_button.config(state="normal" if self.results else "disabled")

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
                    self.upload_button.config(state="normal")
                    self.connect_button.config(state="normal")
                    self.status.set(f"Connected to {data}. Waiting for the robot...")
                except Exception as error:
                    self.status.set(f"Could not open {data}: {error}")
            elif kind == "line":
                self._handle_line(data)
            self._update_buttons()
        self.after(30, self._poll)

    def _handle_line(self, text):
        self.log_rows.append((round(time.time() - self.start_time, 3), "test8" if self.from_memory else "test7", text))
        found = JUNCTION_LINE.match(text)
        run = RUN_LINE.match(text)
        if text == "JUNCTION TEST READY":
            self.status.set("Robot ready (test 7). Put it on a line and Calibrate.")
        elif text == "LOGGER READY":
            # Test 8 robot on USB. Answer at once, or it starts driving after 3 s.
            self.robot.send(self.want)
            if self.want == "dump":
                self.status.set("Test 8 on the robot. Reading its memory...")
            else:
                self.status.set("Test 8 on the robot (after upload: memory kept). "
                                "Unplug USB, reconnect 5V -> VCC, and drive.")
            self.want = "dump"
        elif re.search(r"TEST_MODE = (\d)", text) and not re.search(r"= [78]$", text):
            self.status.set("The robot is not running test 7 or 8. Use an Upload button.")
        elif text.startswith("LOG BEGIN"):
            self.pending = []
            self.status.set(f"Robot memory: {text[10:]} bytes used")
        elif run:
            self.reading_run = run
        elif text.startswith("E") and self.reading_run:
            run = self.reading_run
            self.reading_run = None
            samples = [int(x) for x in text.split()[1:]]
            self.pending.append(((int(run[2]), int(run[3]), int(run[4]), run[5]), int(run[1]), samples))
        elif text == "LOG END":
            self.status.set(f"Read {len(self.pending)} runs from the robot. "
                            "Check each one; they are in the order you drove them.")
            self.from_memory = True
            self._show_next_pending()
        elif text == "LOG CLEARED":
            self.status.set("Robot memory cleared. Unplug USB, reconnect 5V -> VCC, and drive.")
        elif text.startswith("CALIBRATION:"):
            self.calibrated = text.endswith("PASS")
            self.cal_result.set("Calibration PASS" if self.calibrated else "Calibration FAIL: robot on the line?")
        elif text == "START":
            self.running = True
            self.seen_text.set("driving...")
            self.detail_text.set("")
            self._draw(None)
        elif found:
            left, straight, right, kind = int(found[1]), int(found[2]), int(found[3]), found[4]
            self.last = (left, straight, right, kind)
            self.seen_text.set(NICE.get(kind, kind))
            self.detail_text.set(f"left branch: {'yes' if left else 'no'}   straight on: {'yes' if straight else 'no'}"
                                 f"   right branch: {'yes' if right else 'no'}")
            self.real_type.set(kind if kind in TYPES else TYPES[0])
            self._draw(self.last)
        elif text.startswith("END "):
            self.running = False
            if text == "END time":
                self.seen_text.set("no junction in 10 s")
                self.detail_text.set("Put it closer to a junction and press GO.")

    # ------------------------------------------------------------ results

    def _mark(self, correct):
        if not self.last:
            return
        seen = self.last[3]
        real = seen if correct else self.real_type.get()
        if not correct and real == seen:
            messagebox.showinfo("Which one?", "Pick what the junction really was in the list first.")
            return
        self.results.append({"seen": seen, "real": real, "correct": correct,
                             "left": self.last[0], "straight": self.last[1], "right": self.last[2],
                             "errors_x16": self.current_errors})
        self.current_errors = None
        n = len(self.results)
        self.table.insert("", "end", text=str(n), values=(NICE.get(seen, seen), NICE.get(real, real),
                                                          "yes" if correct else "NO"))
        self.table.see(self.table.get_children()[-1])
        self.last = None
        self.seen_text.set("-")
        self.detail_text.set("Put the robot before the next junction and press GO.")
        self._draw(None)
        self._update_score()
        self._show_next_pending()
        self._update_buttons()

    def _show_next_pending(self):
        """Test 8: put the next saved run on screen, with its error graph."""
        if not self.pending:
            self.graph.pack_forget()
            if self.from_memory:
                self.detail_text.set("All saved runs checked. Save results, then Clear memory.")
            return
        found, number, samples = self.pending.pop(0)
        self.last = found
        self.current_errors = samples
        kind = found[3]
        self.seen_text.set(f"Run {number}: {NICE.get(kind, kind)}")
        errors = [s * 16 for s in samples if s != LOST_SAMPLE]
        lost = sum(1 for s in samples if s == LOST_SAMPLE)
        avg = round(sum(abs(e) for e in errors) / len(errors)) if errors else 0
        self.detail_text.set(f"left: {'yes' if found[0] else 'no'}   straight: {'yes' if found[1] else 'no'}   "
                             f"right: {'yes' if found[2] else 'no'}\n"
                             f"{len(samples) * SAMPLE_MS / 1000:.1f} s driving, avg error {avg}, "
                             f"line lost {lost}x  (graph: red = lost)")
        self.real_type.set(kind if kind in TYPES else TYPES[0])
        self._draw(found)
        self._draw_graph(samples)

    def _draw_graph(self, samples):
        g = self.graph
        g.pack(anchor="w", pady=(6, 0))
        g.delete("all")
        w, h = 420, 70
        g.create_line(0, h / 2, w, h / 2, fill="#ccc")                    # error 0 = centred
        if len(samples) < 2:
            return
        step = w / (len(samples) - 1)
        for i in range(1, len(samples)):
            a, b = samples[i - 1], samples[i]
            if b == LOST_SAMPLE:
                g.create_line(i * step, 0, i * step, h, fill="#f99")
                continue
            if a == LOST_SAMPLE:
                continue
            g.create_line((i - 1) * step, h / 2 - a * h / 260, i * step, h / 2 - b * h / 260,
                          fill="#1f6feb", width=2)
        g.create_text(4, 2, text="line LEFT", anchor="nw", font=("TkDefaultFont", 7), fill="#888")
        g.create_text(4, h - 2, text="line RIGHT", anchor="sw", font=("TkDefaultFont", 7), fill="#888")

    def _update_score(self):
        lines = []
        for kind in TYPES:
            tries = [r for r in self.results if r["real"] == kind]
            if tries:
                good = sum(r["correct"] for r in tries)
                lines.append(f"{NICE[kind]:<18} {good}/{len(tries)}")
        total = sum(r["correct"] for r in self.results)
        lines.append(f"{'ALL':<18} {total}/{len(self.results)}")
        self.score_text.set("\n".join(lines))

    def _save(self):
        robot = self.robot_name.get().strip() or "proto"
        total = sum(r["correct"] for r in self.results)
        kinds = {r["real"] for r in self.results}
        verdict = "PASS" if total == len(self.results) and len(self.results) >= 10 else "FAIL"
        mode = 8 if self.from_memory else 7
        log_path = rt.save_log(robot, mode, self.log_rows)
        rt.save_result(robot, mode, {"verdict": verdict, "correct": total, "tried": len(self.results),
                                  "types_tried": sorted(kinds), "junctions": self.results}, log_path)
        messagebox.showinfo("Saved", f"{total}/{len(self.results)} correct -> {verdict}\n"
                                     f"(PASS needs 10+ junctions, all correct)\n{log_path}")

    # ------------------------------------------------------------ picture

    def _draw(self, found):
        """Draw the junction as the robot sees it: it arrives from the bottom."""
        c = self.canvas
        c.delete("all")
        mid, w = 85, 14
        if not found:
            c.create_text(mid, mid, text="?", font=("TkDefaultFont", 40), fill="#ccc")
            return
        left, straight, right, kind = found
        c.create_rectangle(mid - w / 2, mid, mid + w / 2, 165, fill="#222", outline="")      # where it came from
        if kind == "DEAD_END":
            c.create_rectangle(mid - 22, mid - 4, mid + 22, mid + 4, fill="#d33", outline="")
        if left:
            c.create_rectangle(5, mid - w / 2, mid + w / 2, mid + w / 2, fill="#222", outline="")
        if right:
            c.create_rectangle(mid - w / 2, mid - w / 2, 165, mid + w / 2, fill="#222", outline="")
        if straight:
            c.create_rectangle(mid - w / 2, 5, mid + w / 2, mid + w / 2, fill="#222", outline="")
        c.create_polygon(mid - 12, 145, mid + 12, 145, mid, 125, fill="#1f6feb")              # the robot
        c.create_text(mid, 158, text="robot came from here", font=("TkDefaultFont", 8), fill="#1f6feb")


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--demo", action="store_true", help="simulated robot, no hardware needed")
    JunctionApp(parser.parse_args().demo).mainloop()


if __name__ == "__main__":
    main()
