# RAI CAMP 2026 — Mobile workshop (line-maze robot)

> **Status: proof of concept.** The firmware shows that the CAD robot and the LSRB logic work
> on the prototype. It is **not final**. Expect to re-tune the constants (PID, speeds,
> `DRIVE_TO_AXLE_MS`, turn and calibration settings) on more robots, boards and batteries
> before the camp. The camper sketches compile but are not yet tested on the robot.

Campers build a line-tracking robot (Arduino Uno + Sensor Shield V5, L298N, 5 IR line sensors, 2S LiPo)
and teach it to solve a line maze with the LSRB (left-hand rule) algorithm. Camp: 18–20 Dec 2026.

## What is here

| Path | What |
|---|---|
| `firmware/prototype_test/prototype_test.ino` | One sketch, 10 test modes (`TEST_MODE` at the top). The sensor / motor / PID parts are the camper **provided layer**. |
| `firmware/prototype_test/TEST_SHEET.md` | How to run each test, PASS criteria, what to change when it fails. |
| `firmware/solution/maze_robot/` | Day-2 camper sketch, full **solution**: `maze_robot.ino` (brain) + `robot_basics.ino` (toolbox). |
| `firmware/starter/maze_robot/` | Fallback starter: tuning + `setup()`/`loop()` that only follows the line, + the same `robot_basics.ino`. |
| `firmware/tests/run_tests.sh` | Host tests of the brain logic, compiles both sketches, checks the toolbox copies match. |
| `docs/cheatsheets/` | Day-2 cheat sheets: `student_cheatsheet.md`, `staff_cheatsheet.md`. |
| `firmware/tools/` | PC tools (Python 3 + pyserial, Tk): upload a test, record and judge it, tune live, read the robot's EEPROM log. |
| `firmware/test_logs/<robot>/` | Recorded runs and `results.json` (PASS/FAIL history per robot). |
| `build_guide/` | Day-1 camper build page (3D build steps, wiring). |
| `maze_arena.png` | Competition maze. `IMG_20261129_191227.jpg` = the RG-2 practice board. |
| `CLAUDE.md` | Project notes: people, schedule, hardware, **pin map v1**, code conventions. |

CAD (`robot_design/`, ~86 MB) is not in git.

## Test modes

| # | Test | Cable | Tool |
|---|---|---|---|
| 1 | Raw sensors | USB | `sensor_gui.py` |
| 2 | Calibration + line position | USB | `robot_test.py run 2` |
| 3 | Motors | USB | `robot_test.py run 3` |
| 4 | Line follow | none | `robot_test.py run 4` |
| 5 | Turns | none | `robot_test.py run 5` |
| 6 | Live PID tuner (straight line) | USB | `tune_gui.py` |
| 7 | Junction check (stop + name it) | USB | `junction_gui.py` |
| 8 | Junction check, logged to EEPROM | none | `junction_gui.py` → Read robot memory |
| 9 | Full maze: LSRB dry run → fast run | none | `maze_log.py --upload`, `maze_log.py` |
| 10 | Demo: LSRB forever on a looped board | none | `maze_log.py --demo`, `maze_log.py` |

## Quick start

```bash
pip install pyserial            # plus arduino-cli with the arduino:avr core
cd firmware/tools
python3 robot_test.py summary   # PASS/FAIL of every robot
python3 maze_log.py --demo      # put the demo on the robot
python3 maze_log.py             # read what the robot saved (then clears it)
```

**Power rule:** never feed the Uno from USB and the L298N 5V at the same time.
USB in → disconnect the L298N `5V` → shield `VCC` wire (keep GND). No USB → reconnect it.

## Prototype status (2026-11-30): proof of concept

Tests 2, 3 and 6 PASS. Junction detection (tests 7 and 8) and the looped demo (test 10) work on one prototype robot.
The values are tuned on that one robot only: `KP 0.025`, `KD 0.05`, `BASE_SPEED 35`, `DRIVE_TO_AXLE_MS 300`.

## Day-2 camper software (2026-12-08)

Campers make a new sketch `maze_robot` in the Arduino IDE with **two tabs**:
`maze_robot.ino` (their brain: tuning + 6 steps) and our `robot_basics.ino` (toolbox: sensors, motors, PID, turns, memory).
Nothing campers need is camp-only: just the Arduino IDE and the Serial Monitor, so they can rebuild the robot at home.

- `firmware/solution/maze_robot/`: full solution (staff). `firmware/starter/maze_robot/`: fallback starter.
- Check without a robot: `firmware/tests/run_tests.sh` (logic tests on the PC + compile both sketches + toolbox copies match).
- Cheat sheets: `docs/cheatsheets/student_cheatsheet.pdf` and `staff_cheatsheet.pdf`. Edit the `*_magic.html` (and the matching `.md`), then run `python3 make_pdf.py` there.
- Design and plan: `docs/superpowers/specs/2026-12-05-camper-software-design.md`, `docs/superpowers/plans/2026-12-05-camper-software.md`.

## What we haven't done yet

Counted back from the camp (18 Dec 2026).

**On hardware (from 11 Dec, in the lab)**
- [ ] Upload `firmware/solution/maze_robot` to the prototype and check the 6 Day-2 steps one by one. So far it is only compiled and tested on the PC.
- [ ] Full maze run on a board **with a finish bar**: dry run → fast run. Confirm `FINISH_BLACK_MS` and tune the values marked *(check 11 Dec)* (`KP`, `KD`, `BASE_SPEED`, `DRIVE_TO_AXLE_MS`).
- [ ] Re-run prototype tests 1, 4 and 5 (test 1's record is a FAIL from a mis-run; 4 and 5 not re-run after tuning). The test-10 demo still leaves the loop now and then.
- [ ] Tune 2–3 more robots when parts arrive, so every robot can share one set of values (by 14 Dec).

**Decisions (head)**
- [ ] Power rule: campers must unplug the L298N 5V wire for every USB upload. Decide a hardware fix (e.g. a plug on that wire).
- [ ] Competition rules: what counts as a finish, how many runs, timing.
- [ ] Teammate's simulator app (`68011448-Pattanan/Mobile-Robot-RAI`): use it only as projector material? Ask to switch its sensor names to our S1 (right) … S5 (left)?

**Prep**
- [ ] Day-2 slides that walk through the 6 steps.
- [ ] Check which Uno boards we bought (CH340 driver?) and set up the team laptops (IDE, board, driver, `robot_basics.ino`).
- [ ] Measure the real competition maze board.
- [ ] Update both cheat sheets with the tuned numbers after 11 Dec (`.md` and `_magic.html` together).
- [ ] Staff dry run of Day 2, timed against the 3-hour slot (by 16 Dec).
