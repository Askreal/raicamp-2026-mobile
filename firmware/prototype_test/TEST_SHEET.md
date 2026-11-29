# Prototype go/no-go test sheet

**Quick way: let the helper script do it.** It uploads the test, tells you what to do at each step, records the data, and saves the result in `firmware/test_logs/<robot>/`:

```bash
cd firmware/tools
python3 robot_test.py run 1 --robot proto           # tests 1-5, one at a time
python3 robot_test.py run 1 --robot proto --apply   # also writes the fixed settings into the sketch
python3 robot_test.py summary                       # PASS/FAIL table of every robot
python3 sensor_gui.py                               # test 1 in a window: live bars + step-by-step
python3 tune_gui.py                                 # test 6: tune line following live on a straight line
python3 junction_gui.py                             # test 7/8: stop at a junction and name it
python3 maze_log.py --upload                        # test 9: put the full maze run on the robot
python3 maze_log.py                                 # test 9: read what the robot saved, PASS/FAIL
```

**Test 6 (tuner)** comes between tests 3 and 4. Put the robot on a straight line of about 1 m, with the USB cable plugged in and slack, the 5V→VCC wire disconnected, and the battery on. Change KP, KD and speed in the window and press Space to drive. Each run gets a score: average error, wobbles, and how many times it lost the line. Keep going until runs have 0 lost and few wobbles at a speed you like, then press **Save values to sketch**. Tests 4 and 5 then use those values.

**Test 7 (junction check)** comes after test 6, with the same USB setup. Put the robot about 20 cm before a junction and press Space. It follows the line, rolls over the junction, stops, and names it: LEFT corner, RIGHT corner, T, LEFT + straight, RIGHT + straight, CROSS or DEAD END. Press Y if that's right, or pick the real type and press N. PASS = 10 or more junctions, all correct, covering every type the arena has.

**Test 8 (junction check, no cable)** does the same job as test 7 when the USB cable is too short. Each run is saved in the Uno's EEPROM (1 KB, enough for about 15 runs).
1. With USB in and the 5V→VCC wire off, open `junction_gui.py` and click **Upload test 8**. Then unplug USB and reconnect the 5V→VCC wire.
2. Each power-on, or each press of the Uno's RESET button, is one run. You have 3 s to put the robot down about 20 cm before a junction. The LED blinks 3×, the robot spins to calibrate, then drives to the first junction and stops. The LED stays **on** once the run is saved, and **fast blinking** means the memory is full. Write down which junctions you drove, in order.
3. To read the runs: battery off, 5V→VCC wire off, USB in, then **Read robot memory**. The runs come up one by one with an error graph; mark each one Y or N. Then **Save results** and **Clear memory**.

**Test 9 (full maze, no cable)** is the final test.
- **No bar or tape?** Pick the robot up when it reaches your finish during the dry run; being lifted reads like the bar. The fast run stops by itself once the path is used up.
- **Finish bar:** otherwise it needs a FINISH bar about 2× the line width (two strips of tape side by side), laid across the end of a line, as on the competition maze.
- **Dry run:** put the robot on START with its sensors just past the start bar, then switch on. It calibrates, explores with LSRB, and stops at the FINISH bar with the LED on.
- **Fast run:** pick the robot up and put it back on START. After 2 s it blinks 3× and drives the shortened path. Repeat for more fast runs.
- **New dry run:** press RESET. This also starts a new log.
- **Reading the result:** run `maze_log.py` to read the memory. PASS needs a finished dry run and a finished fast run.
- **Tuning the finish:** each junction logs `black_ms`, how long all 5 sensors were black. Set `FINISH_BLACK_MS` between the normal crossings and the finish bar.

**Test 10 (demo loop)** is for showing the robot to the team. Upload it with `maze_log.py --demo`, then put the robot on any line and switch on. It explores with LSRB forever. On the RG-2 practice board this is a 24-junction lap with 4 U-turns. Pick it up to pause, and put it back on a line to continue. `maze_log.py` reads its log (the first ~170 junctions).

The manual way works too. Sketch: `prototype_test.ino`. For each test:
1. Set `TEST_MODE` at the top of the sketch.
2. Upload it.
3. Open the Serial Monitor at **115200** baud.

Run the tests in order. If a test fails, fix that before you go on.

**Never have USB and the L298N's 5V feeding the Uno at the same time.**
- **Tests 1–3 (USB plugged in):** disconnect the wire from L298N `5V` to shield `VCC`, and keep GND connected. USB powers the Uno and the sensors; the battery powers only the motors.
- **Tests 4–5 (no USB):** unplug USB, then reconnect L298N `5V` to shield `VCC`. This is the normal wiring.

Before you start:
- The battery is charged (2S LiPo, about 8.4 V when full).
- The build guide's safety checklist is done.
- The robot is on the maze board, not on a table, because the sensors must see the real board.

| # | Test | How | PASS if | Result | Notes |
|---|------|-----|---------|--------|-------|
| 1 | Raw sensors | USB plugged in, motors not needed. Hold each sensor over white, then over black. Tools → Serial Plotter helps. | Every S1–S5 number jumps clearly. Write down whether black is **lower** or **higher**, then set `BLACK_GIVES_LOW_NUMBER` to match. | ☐ PASS ☐ FAIL | black = low / high |
| 2 | Calibration | Robot on the line, centred. It spins for about 2 s, then prints a table. Then slide it slowly sideways across the line. | Every sensor shows `PASS` (contrast > 300). `pos` moves smoothly 0 → 4000, with no jump back to 0 or 4000 between sensors. | ☐ PASS ☐ FAIL | lowest contrast: ___ |
| 3 | Motors | Wheels in the air first, then on the floor when it says so. | The wheel and direction match each printed line. The 2 s straight drive drifts less than a hand width. | ☐ PASS ☐ FAIL | |
| 4 | Line follow | Unplug USB. Robot on the START of the straight practice line. | It reaches the end without losing the line or turning into the side branches, then stops by itself. | ☐ PASS ☐ FAIL | |
| 5 | Turns | Unplug USB. Robot on the START of the grid maze. | It makes 10 turns in a row (left, right, U-turn) and lands back on the line every time. The skids don't catch. | ☐ PASS ☐ FAIL | __/10 good turns |

## If a test fails: what to change

| What you see | Try in code (top of the sketch) | If that doesn't fix it, it's the design |
|--------------|---------------------------------|------------------------------------------|
| Test 1 or 2: small contrast on some sensors | (nothing) | Sensor height above the board is wrong. Change it in the CAD. |
| Test 2: `pos` jumps between two sensors | Lower `BLACK_THRESHOLD` (e.g. 300) | Sensors are too far apart for the line width. |
| Test 3: a wheel turns the wrong way | Don't change code. Swap that motor's two wires. | (none) |
| Test 3: the robot curves a lot | (nothing; PID corrects this in test 4) | One motor is much weaker. Swap the motor. |
| Test 4: it wobbles side to side | Lower `KP` or raise `KD` | (none) |
| Test 4: it loses the line in curves | Raise `KP`, or lower `BASE_SPEED` | (none) |
| Test 5: it turns too late or too early | Change `DRIVE_TO_AXLE_MS` (bigger = rolls further) | (none) |
| Test 5: it sees junctions that aren't there | Raise `BLACK_THRESHOLD` | (none) |
| Test 5: it misses turns, or spins past the line | Lower `TURN_SPEED` | Wheelbase or skids drag. Check the CAD. |
| Robot resets when the motors start | (nothing) | The battery is low, or the 5V feed from the L298N sags. Check the wiring. |

## Bring back as feedback
- The PASS/FAIL column above.
- The test 2 table (copy it from the Serial Monitor).
- Any values you changed at the top of the sketch.
