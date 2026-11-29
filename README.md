# RAI CAMP 2026 — Mobile workshop (line-maze robot)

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

## Prototype status (2026-11-30)

Tests 2, 3 and 6 PASS. Junction detection (7/8) and the looped demo (10) work.
Tuned values: `KP 0.025`, `KD 0.05`, `BASE_SPEED 35`, `DRIVE_TO_AXLE_MS 300`.
