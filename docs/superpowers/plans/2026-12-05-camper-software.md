# Camper software Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build the Day-2 camper sketch (`robot_basics.ino` toolbox + `maze_robot.ino` brain, as a solution and a fallback starter) and the student and staff cheat sheets.

**Architecture:** One Arduino sketch folder with two tabs. `robot_basics.ino` is lifted from `firmware/prototype_test/prototype_test.ino` (test 9 path), with the test modes, the tuner and the binary log removed. `maze_robot.ino` holds the tuning settings and the six Day-2 steps. A host g++ test includes `maze_robot.ino` against stubs, to check the pure logic.

**Tech Stack:** Arduino C++ (Uno, `arduino:avr`), `arduino-cli` for compile checks, g++ for host logic tests, Markdown cheat sheets.

**Spec:** `docs/superpowers/specs/2026-12-05-camper-software-design.md`

## Global Constraints

- Pin map v1: sensors S1 (right) to S5 (left) → `A0`–`A4`; `ENA IN1 IN2 IN3 IN4 ENB` → `D5 D6 D7 D8 D9 D10`.
- Tuning constants live at the top of `maze_robot.ino`: `BASE_SPEED = 35`, `KP = 0.025`, `KD = 0.05`, `DRIVE_TO_AXLE_MS = 300`. All other constants stay in `robot_basics.ino`, with the values from `prototype_test.ino`.
- No `#include` of our own files; no libraries beyond `EEPROM.h`.
- Beginner style: plain names, short functions, a comment on every non-obvious line.
- Serial at 115200.
- Both sketches carry the header note "PROOF OF CONCEPT, retune on hardware (11 Dec)".

## File Structure

```
firmware/solution/maze_robot/maze_robot.ino     full brain (staff)
firmware/solution/maze_robot/robot_basics.ino   toolbox (master copy)
firmware/starter/maze_robot/maze_robot.ino      fallback: tuning + setup/loop that only follows the line
firmware/starter/maze_robot/robot_basics.ino    identical copy of the master
firmware/tests/arduino_stub.h                   fake Arduino API for host tests
firmware/tests/test_maze_logic.cpp              host tests of the camper logic
firmware/tests/run_tests.sh                     compiles both sketches, runs the host tests, checks the toolbox copies match
docs/cheatsheets/student_cheatsheet.md
docs/cheatsheets/staff_cheatsheet.md
```

## Interfaces (toolbox → brain)

`robot_basics.ino` provides:
`void setupRobot()`, `void calibrateSensors()` (blinks slowly forever on failure),
`void readSensors()`, `bool leftSensorSeesBlack()`, `bool rightSensorSeesBlack()`,
`bool middleSeesLine()`, `bool allSensorsBlack()`, `bool lineIsVisible()`, `bool drivingStraight()`,
`void setMotors(int left, int right)`, `void stopMotors()`, `void followLineStep()`,
`void driveToAxle()` (rolls; while rolling it records the side branches in `bool branchLeftWhileRolling`
and `bool branchRightWhileRolling`, plus the all-black time), `bool sawFinishBar()`,
`void turnLeft()`, `void turnRight()`, `void turnAround()`, `void doTurn(char turn)`
(it also records every turn in the toolbox's `turnsDone[]` for memory),
`void waitForStart()` (blocking: lift, then put down on the line for 2 s), `bool robotIsLost()`
(line unseen for 2 s, or the run is longer than 3 min), `void saveToMemory(char reason, char path[], int length)`,
`void printMemory()`.

`maze_robot.ino` provides: `bool isAtJunction()`, `bool isAtDeadEnd()`, `void lookAtJunction()`,
`char chooseTurn()`, `void addToPath(char turn)`, `void shortenPath()`, `int turnAngle(char turn)`,
`char angleToTurn(int angle)`, `void endRun(char reason)` (`'F'` finish, `'L'` lost).

## Review Focus

1. A junction where only the straight branch is found (a wobble) must not be recorded as a turn. It is ignored, as in prototype test 9.
2. The path array is full (100 turns) → no write past the end; the robot keeps driving.
3. The fast run uses up its path → the next junction counts as the finish, as in the prototype.
4. A fresh Uno with an empty or foreign EEPROM → `printMemory()` says "no run saved yet" instead of printing garbage.
5. Shortening chains such as `S B L B L` must collapse step by step to the right single turn (each `addToPath` shortens once).

---

### Task 1: Toolbox + solution brain + host tests

**Files:** create `firmware/solution/maze_robot/*.ino`, `firmware/tests/*`.

- [ ] **Step 1: Write the host tests** in `test_maze_logic.cpp`:
  - `chooseTurn` gives L/S/R/B for all 8 left/straight/right combinations.
  - `addToPath` + shortening: `L B R` → `B`; `S B L` → `R`; `L B L` → `S`; `R B L` → `B`; the chain `S B L B L` → `L`.
  - 101 turns added → `pathLength` stays ≤ 100.
  - `turnAngle`/`angleToTurn` round-trip for L S R B.
- [ ] **Step 2: Run `run_tests.sh`.** Expected: FAIL, because the sketch does not exist yet.
- [ ] **Step 3: Write `robot_basics.ino`** from the prototype, giving it the interface above.
  EEPROM layout: `[0] = 0xB1` mark, `[1]` reason, `[2]` turns-done count, `[3]` short-path count, then the turns done, then the short path.
- [ ] **Step 4: Write the solution `maze_robot.ino`.** It has the tuning block, globals, `setup()` (`setupRobot`, `printMemory`, `calibrateSensors`), and `loop()` that handles lost / dead end / junction / follow, with a Serial line for each junction. It also has the six step functions and `endRun`. After the dry-run finish, it calls `waitForStart()` and starts the fast run.
- [ ] **Step 5: Run `run_tests.sh`.** Expected: host tests PASS and `arduino-cli compile` succeeds for the solution.

### Task 2: Starter

- [ ] **Step 1:** Write `firmware/starter/maze_robot/maze_robot.ino` (tuning block + `setup()` + a `loop()` that only calls `followLineStep()`) and copy the toolbox.
- [ ] **Step 2:** Extend `run_tests.sh` to compile the starter and `diff` the two toolbox copies. Run it. Expected: PASS.

### Task 3: Cheat sheets

- [ ] Write `docs/cheatsheets/student_cheatsheet.md` and `staff_cheatsheet.md`, covering the 10 topics each listed in the spec. All code shown must match the solution. Values that still need hardware checks are marked "(check 11 Dec)".

### Task 4: Docs

- [ ] Add the new folders to the `README.md` table and to the Files section of `CLAUDE.md`. Run `run_tests.sh` one last time.
