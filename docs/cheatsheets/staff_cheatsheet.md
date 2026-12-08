# Maze Robot Cheat Sheet (staff)

RAI CAMP 2026 · Day 2 · For 2nd-years, 1st-years and every helper.

> **DRAFT 2026-12-05.** The firmware is a proof of concept: tuned on one prototype. Items marked *(check 11 Dec)* are not yet proven on hardware.

Sketches: `firmware/solution/maze_robot/` (full brain) and `firmware/starter/maze_robot/` (fallback). Both use the **same** `robot_basics.ino`.

---

## 1. Laptop setup per team (before Day 2)

- [ ] Arduino IDE 2.x installed, **Board: Arduino Uno**
- [ ] USB driver works: plug in a robot and a port appears (CH340 clones need the CH340 driver) *(check which Unos we bought)*
- [ ] `robot_basics.ino` on the laptop (Desktop), and the student cheat sheet open
- [ ] A test upload of the **solution** works on that laptop

## 2. Pin map v1 + 30-second wiring check

```
Sensors  S1 (RIGHT) A0 · S2 A1 · S3 A2 · S4 A3 · S5 (LEFT) A4      from behind: S5 S4 S3 S2 S1
L298N    ENA D5 · IN1 D6 · IN2 D7 · IN3 D8 · IN4 D9 · ENB D10      (ENA/ENB jumper caps OFF)
Motors   left → OUT1/OUT2 · right → OUT3/OUT4
Power    LiPo+ → switch → 12V · LiPo− → GND · L298N 5V → shield VCC · GND → shield GND · SEL jumper ON
```

Check: yellow sensor wires in A0–A4 in the right order · six signal wires in D5–D10 without crossing · the ENA/ENB caps are off · the SEL jumper is on.

## 3. Power rule

USB and the L298N 5V must never both feed the Uno. **USB in:** battery OFF + 5V wire off the shield VCC. **USB out:** 5V wire back on, then battery ON.
⚠ 40 teams uploading again and again will forget this. Watch for it, and decide on a hardware fix (a plug on the 5V wire) before camp *(open)*.

## 4. Triage ladder (go top to bottom, stop at the first "no")

| # | Question | If NO |
|---|---|---|
| 1 | Does it compile? | Read the error (student sheet §8). Two tabs? A stray `#include`? |
| 2 | Does it upload? | Port, cable, driver, power rule |
| 3 | Does the Serial Monitor print "awake" at 115200? | Wrong baud, or the sketch crashes (blank `loop`?) |
| 4 | Does calibration end with "Calibration OK"? | Slow blink = failed: robot not on the line, a sensor unplugged, or the wrong sensor order |
| 5 | Does it follow a straight line? | Run the **swap test** (§5). Tune `KP`/`KD`/`BASE_SPEED` |
| 6 | Does it stop at junctions? | `isAtJunction()` (§7, step 1) |
| 7 | Does it turn the right way? | Wheel wires swapped? `chooseTurn()` order? `DRIVE_TO_AXLE_MS`? |

## 5. Swap test: hardware or code?

Upload the **solution** `maze_robot.ino` + `robot_basics.ino` to the team's robot.
- Works with the solution → the problem is in the team's tab. Compare it function by function.
- Fails with the solution too → **hardware**: wiring, sensors, motors, battery. Then re-upload their code.

## 6. Staff-only constants (in `robot_basics.ino`, "STAFF SETTINGS")

| Constant | Default | Change it when… |
|---|---|---|
| `BLACK_THRESHOLD` | 400 | It sees black where there is none (raise) or misses thin lines (lower) |
| `MIN_CONTRAST` | 300 | Calibration fails on a dim board (lower, ≥ 150) |
| `CALIBRATION_SPEED` | 40 | Calibration spins too far (lower) or stalls (raise) |
| `STRAIGHT_ERROR_LIMIT` | 800 | Fake junctions while wobbling (lower) or real ones missed (raise) |
| `BRANCH_LOOK_MS` | 150 | The second branch of a crooked junction is missed (raise) |
| `FINISH_BLACK_MS` | 150 | A normal cross is taken as the finish (raise) or the bar is missed (lower) *(check 11 Dec, needs a finish bar)* |
| `TURN_SPEED` / `TURN_SLOW_SPEED` | 35 / 30 | Turns overshoot (lower) or stall (raise) |
| `TURN_ESCAPE_MS` | 200 | The turn stops on the old line (raise) |
| `LOST_MS` / `MAX_RUN_MS` | 2000 / 180000 | Safety stops |

Campers' knobs (their tab): `BASE_SPEED 35`, `KP 0.025`, `KD 0.05`, `DRIVE_TO_AXLE_MS 300` *(check 11 Dec)*.

## 7. Per step: the answer + common mistakes

| Step | Solution (see `firmware/solution`) | Common mistakes |
|---|---|---|
| 1 | `isAtJunction`: all black → true; not `drivingStraight()` → false; else middle && (left \|\| right). `isAtDeadEnd`: `!lineIsVisible() && drivingStraight()` | Only checks the left; forgets the middle (stops on wobble); uses `=` instead of `==` |
| 2 | `driveToAxle()`, then the three `canGo…` from `leftBranchSeen()`, `rightBranchSeen()`, `middleSeesLine()` | Reads the sensors **before** `driveToAxle()` for straight (still on the junction) |
| 3 | `if L → 'L'; if S → 'S'; if R → 'R'; return 'B'` | Wrong order; forgets `return 'B'` |
| 4 | Store, then `pathLength = pathLength + 1` | Increments first (skips index 0); no full-list check |
| 5 | Last 3 with `B` in the middle → one turn by angle sum `% 360` | Checks `path[pathLength-1]` for B; forgets `pathLength - 2` |
| 6 | In `loop`: fast run reads `path[fastStep]`; path used up = finish. `endRun` saves, then `waitForStart()` | Forgets `fastStep = 0`; keeps calling `addToPath` in the fast run |

Not a junction: if only "straight" is found (no left, no right), the line just wobbled. The solution ignores it (`return`) and records nothing.

## 8. Reading the memory printout

Open the Serial Monitor at 115200 (power rule!). The robot resets and prints the last run.

| Line | Meaning / action |
|---|---|
| `No run saved yet.` | Fresh Uno, or the run never ended. Normal on the first use |
| `Stopped because: FINISH` | Good. If the fast run fails anyway, compare the **Path** with the maze by hand |
| `Stopped because: LOST …` | Line gone 2 s, or more than 3 min. The **last** of "Turns made" is where it went wrong |
| "Turns made" has a `B` where there's no dead end | Missed a branch: `BRANCH_LOOK_MS`, sensor height, or `DRIVE_TO_AXLE_MS` |
| "Path" still contains `B` | Shortening (step 5) is broken, or the maze really needs it |

Only the **newest** run is kept: a fast run overwrites the dry run's record.

## 9. Competition procedure

1. The team puts the robot on **START** and switches on. It waits 3 s, blinks 3×, calibrates (wiggles), then explores = **dry run**. No touching.
2. At the **FINISH bar** it stops with the LED on. (If it gets lost, it blinks slowly: dry run failed, RESET, and try again if time allows.)
3. The team lifts it and puts it on START. After 2 s standing on the line it blinks 3× and does the **fast run**. **Time this run.**
4. Another fast run: lift and put back again. Power off = the path is gone (a new dry run is needed).

Finish = the robot stops on the finish bar by itself, with nobody touching it. *(Rules: to be fixed by the head.)*

## 10. Known limits

- Tuned on **one** prototype. Every new robot, board or battery may need `KP`/`KD`/`DRIVE_TO_AXLE_MS` changes.
- The full maze run with a finish bar and a fast run is **not proven yet** *(check 11 Dec)*.
- The looped practice board: the left-hand rule can circle forever in a loop; the competition maze must reach the finish with the left-hand rule from START.
- The path is lost when switched off (only the printout is saved).
