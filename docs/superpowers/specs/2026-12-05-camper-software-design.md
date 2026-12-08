# Camper software: `robot_basics` + `maze_robot` (design)

Date: 2026-12-05. Status: draft for the head's approval.

## Why

On Day 2, campers write the maze solver in the Arduino IDE. The aim is that a team can
**rebuild the maze-solving robot on its own at home**, after the camp. So everything they
depend on is ordinary Arduino: the IDE, the Serial Monitor and plain `.ino` files.
**Nothing a camper needs exists only at this camp.**

## Goals

- Two files in one sketch folder, which the IDE shows as two tabs:
  - `robot_basics.ino`: the toolbox we give them (eyes, wheels, steering, moves, start/finish, memory).
    Campers read it and don't edit it.
  - `maze_robot.ino`: the robot's brain. Campers create it from a blank sketch and write it
    step by step on Day 2.
- Two versions of `maze_robot.ino`: a **starter** with simple functions to improve plus `TODO`s,
  and the full **solution** for staff.
- The robot prints its last run to the **Serial Monitor**. That is the only way to read its memory.
- Two cheat sheets: one for **students**, one for **staff**.

## Non-goals

- No Python GUI for campers or staff. The existing `firmware/tools/*.py` stay as prototype tools only.
- No web app or simulator that the Day-2 workflow depends on. The teammate's simulator
  (`68011448-Pattanan/Mobile-Robot-RAI`) may become an optional extra later. It is not part of this design.
- No Arduino library and no `#include` of our own code.
- No new robot behaviour. Everything comes from `prototype_test.ino`, test 9.

## Anti-goals (a failure, even if the code works)

- The camper's file reads like our test sketch: bit codes, test modes, EEPROM byte formats.
- A team cannot tell which code is theirs.
- Getting a tuning number right means editing `robot_basics`.

## Constraints

- Hardware and pin map v1, as in `CLAUDE.md`. Sensors S1 (right) to S5 (left) on A0–A4. L298N on D5–D10.
- The provided code comes from `prototype_test.ino` (sensors, calibration and centring, motors,
  PID, turns, junction roll, finish bar, lift-and-put-back start). It is a **proof of concept**:
  the full maze run (test 9) is not proven yet, and the robot occasionally leaves the loop in test 10.
  The head is back in the lab on **11 Dec 2026**. Until then, the code is checked by compiling
  (`arduino-cli`) only.
- Beginner style, as in the code conventions in `CLAUDE.md`.
- **Power rule:** USB and the L298N 5V must never feed the Uno at the same time.
  Uploading and reading memory both need USB, so the cheat sheets must make the safe procedure easy.

## Approaches considered

| | Approach | Trade-off |
|---|---|---|
| **A (chosen)** | New sketch + `robot_basics.ino` as a second tab | The camper's file holds only their ideas. Our code is real code they can read. Works the same at home. They need to learn one fact: tabs share functions. |
| B | One long `.ino`: paste our block, write below it | Simple, but their work is buried under 300+ lines of ours and is easy to break. |
| C | Arduino library `RaiRobot.h` | Clean calls, but it hides how the robot works behind a camp-only library. This goes against the main rule. |

The head chose A (2026-12-05) and also chose the Arduino IDE over a web editor
("it still has the vibe of robotics engineering").

## How it works

### Sketch layout

```
maze_robot/
  maze_robot.ino     camper's tab (main)
  robot_basics.ino   our toolbox
```

There is no `#include`. The IDE puts the main tab first and the other tabs after it, then adds
function declarations, so the two tabs see each other's functions. Because the main tab comes first,
`robot_basics` can use the tuning constants that are defined in the camper's tab.

### Where things live

| In `maze_robot.ino` (camper) | In `robot_basics.ino` (toolbox) |
|---|---|
| Tuning: `BASE_SPEED`, `KP`, `KD`, `DRIVE_TO_AXLE_MS` | Pin map v1, sensor polarity, thresholds |
| `setup()` / `loop()` | `setupRobot()` |
| Step 1: `isAtJunction()`, `isAtDeadEnd()` | Eyes: `calibrateSensors()`, `readSensors()`, `leftSensorSeesBlack()`, `rightSensorSeesBlack()`, `middleSeesLine()`, `allSensorsBlack()`, `lineIsVisible()`, `drivingStraight()` |
| Step 2: `lookAtJunction()` → `canGoLeft/Straight/Right` | Wheels: `setMotors()`, `stopMotors()` |
| Step 3: `chooseTurn()` (left-hand rule, LSRB) | Steering: `followLineStep()` (PID) |
| Step 4: `addToPath()` | Moves: `driveToAxle()` (also watches the sides while rolling), `turnLeft/Right/Around()`, `doTurn()` |
| Step 5: `shortenPath()`, `turnAngle()`, `angleToTurn()` | Start/finish: `waitForStart()` (lift, then put down on START), `isAtFinish()` |
| Step 6: fast run in `loop()`, `finishRun()` | Memory: `saveToMemory()`, `printMemory()` |

Rule for the split: **an idea** goes in the camper's tab; **timing, tuning and hardware** go in
the toolbox. For example, the left-hand rule is an idea, so the camper writes it. How long to
watch for a side branch while rolling is timing, so it stays in the toolbox.

### The six Day-2 steps (each ends with something visible on the robot)

1. **Stop at junctions:** the robot follows the line and stops at every junction or dead end.
2. **Name the junction:** it prints `left / straight / right` to the Serial Monitor.
3. **Left-hand rule:** it explores the maze.
4. **Remember the path:** it prints the path at the finish.
5. **Shorten the path:** the dead ends disappear from the printed path.
6. **Fast run:** after the finish, lift it and put it back on START, and it races the short path.

Steps 1 and 3 start from a "simple version" that teams improve
(`isAtJunction` sees only the left sensor; `chooseTurn` always returns `'S'`).

### The starter and the solution

- **Solution** (`maze_robot.ino`): the complete brain, about 100–130 lines. Staff use it to tell a
  hardware fault from a code fault: if the robot works with the solution, the problem is the camper's code.
- **Starter:** not a file to download. Campers type their file from blank, following the student
  cheat sheet / slides. Each step's code is shown there with the simple version and the `TODO`.
  A `maze_robot_starter.ino` that holds only the tuning block plus `setup()`/`loop()` is the
  fallback for a team that falls behind.

### Memory printout

After a run, the robot saves the raw path, the short path and the reason it stopped
(finish / lost the line / too slow). When it powers up with USB attached, `printMemory()` prints:

```
--- Last run ---
Stopped because: FINISH
Junctions: 12
Path:  L S R L L
```

This replaces the binary log and `maze_log.py` for campers.

## Cheat-sheet topics

### Student cheat sheet (beginner English, pictures first, 2 pages)

1. **Your sketch:** two tabs, the folder rule, "do you see two tabs?", never `#include`.
2. **Upload safely:** board/port, Compile → Upload, the USB-and-battery power rule as a picture.
3. **The toolbox:** each `robot_basics` function in one plain sentence (eyes, wheels, steering, moves, start/finish, memory).
4. **Tuning knobs:** symptom → which number, which way (wobbles → lower `KP`/raise `KD`; misses turns → `DRIVE_TO_AXLE_MS`; too slow → `BASE_SPEED`).
5. **The six steps:** one line each + "your robot should now…".
6. **Junction picture table:** what the 5 sensors see → junction name → left-hand-rule choice.
7. **Shortening the path:** angle table (S 0, R 90, B 180, L 270) + one worked example.
8. **Reading memory:** plug in USB, open the Serial Monitor, what each line means.
9. **Compile errors in plain words:** `was not declared in this scope`, `redefinition of`, `expected ';'`, upload/port errors.
10. **The robot does X → check Y:** spins forever, misses junctions, sees fake junctions, turns the wrong way, stops halfway.

### Staff cheat sheet (1–2 pages, for 2nd-years, 1st-years and Day-2 helpers)

1. **Laptop setup per team:** IDE, board, port, USB driver, sketch folder.
2. **Pin map v1 + 30-second wiring check.**
3. **The power rule and the USB procedure** for upload and memory reading.
4. **Triage ladder:** compiles? → uploads? → prints? → calibrates? → follows the line? → stops at junctions? → turns correctly?
5. **Swap test:** upload the solution to tell a hardware fault from a camper-code fault.
6. **Toolbox constants** that only staff touch (thresholds, turn speeds, timeouts) and what each one fixes.
7. **Per step:** the solution + the 2–3 most common camper mistakes.
8. **Reading the memory printout:** stop reasons and what to do about each.
9. **Competition procedure:** calibration, dry run, lift and put back, fast run, what counts as a finish.
10. **Known limits:** proof-of-concept status and which constants to retune per robot or board.

## Left to the builder

- Exact function bodies, lifted from `prototype_test.ino` and renamed to the names above.
- The exact text of the memory printout and its EEPROM layout.
- The format of the cheat sheets (page vs. PDF), decided once the topics are approved.

## Timeline (counted back from 18 Dec)

- **By 8 Dec:** `robot_basics.ino` + the solution `maze_robot.ino`, compiling. Cheat-sheet drafts.
- **11 Dec (head in the lab):** upload the solution to the prototype; check steps 1–6 one by one and retune.
- **By 14 Dec:** cheat sheets final; solution proven on the full maze (with a finish bar).
- **By 16 Dec:** staff dry run of the Day-2 steps, timed against the 3-hour slot.
