# RAI CAMP 2026 — Mobile workshop (line-maze robot)

> **Status: proof of concept.** The firmware shows that the CAD robot and the LSRB logic work
> on the prototype. It is **not final**. Expect to re-tune the constants (PID, speeds,
> `DRIVE_TO_AXLE_MS`, turn and calibration settings) on more robots, boards and batteries
> before the camp. The camper starter/solution sketches still have to be written.

Campers build a line-tracking robot (Arduino Uno + Sensor Shield V5, L298N, 5 IR line sensors, 2S LiPo)
and teach it to solve a line maze with the LSRB (left-hand rule) algorithm. Camp: 18–20 Dec 2026.

## What is here

| Path | What |
|---|---|
| `firmware/prototype_test/prototype_test.ino` | One sketch, 10 test modes (`TEST_MODE` at the top). The sensor / motor / PID parts are the camper **provided layer**. |
| `firmware/prototype_test/TEST_SHEET.md` | How to run each test, PASS criteria, what to change when it fails. |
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

Still to do:
- Tune on more robots and boards. The demo still leaves the loop now and then; check with `maze_log.py`.
- Test 9 (full maze with a FINISH bar and a fast run) is not yet proven: the practice board has no finish bar.
- Tests 4 and 5 were never re-run after tuning, and test 1's record is a FAIL from a mis-run.
- Write the camper layer: a starter sketch with TODOs, plus the full solution.
