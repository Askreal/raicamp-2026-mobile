# Maze Robot Cheat Sheet (students)

RAI CAMP 2026 · Day 2 · Keep this! It's everything you need to build the robot again at home.

> **DRAFT 2026-12-05.** Numbers marked *(check 11 Dec)* are still being tested on the real robot.

---

## 1. Your sketch = two tabs

```
maze_robot/              <- folder (same name as the main file!)
  maze_robot.ino         <- YOUR tab: the robot's BRAIN. You write this.
  robot_basics.ino       <- our tab: the robot's BODY. Read it, don't change it.
```

- Make it: **File → New**, **Save As** `maze_robot`. Then drag `robot_basics.ino` into the `maze_robot` folder and open the sketch again.
- **Check:** do you see **two tabs** at the top of the editor? If not, the file is in the wrong folder.
- You can call any function from the other tab. **Never** write `#include "robot_basics.ino"`.

## 2. Upload safely

1. **Tools → Board → Arduino Uno**. **Tools → Port →** the one that appears when you plug in USB.
2. **✓ Verify** (does it compile?) → **→ Upload**.

**Power rule (important!)**: USB and battery must not power the Arduino at the same time.

```
Plugging in USB?   1. Battery switch OFF
                   2. Unplug the red 5V wire from the shield's VCC screw   (check 11 Dec)
Back to battery?   1. Unplug USB   2. Reconnect the 5V wire   3. Switch ON
```

## 3. The toolbox (in `robot_basics`)

| Part | Function | What it does |
|---|---|---|
| Start | `setupRobot()` | Gets pins and Serial Monitor ready |
| Eyes | `calibrateSensors()` | Wiggles over the line to learn black and white |
| | `leftSensorSeesBlack()` / `rightSensorSeesBlack()` | Far-left / far-right sensor sees the line? |
| | `middleSensorSeesBlack()` | Centre sensor sees the line? |
| | `middleSeesLine()` | Any of the 3 middle sensors sees the line? |
| | `allSensorsBlack()` / `lineIsVisible()` | All 5 see black? / At least 1 sees black? |
| | `drivingStraight()` | Is the robot going nicely straight (not wobbling)? |
| Wheels | `setMotors(left, right)` / `stopMotors()` | Speed −100 … 100 |
| Steering | `followLineStep()` | One small correction to stay on the line |
| Moves | `driveToAxle()` | Roll until the **wheels** sit on the junction |
| | `leftBranchSeen()` / `rightBranchSeen()` / `sawFinishBar()` | What did it see while rolling? |
| | `doTurn('L')` … `'S'` `'R'` `'B'` | Turn left / go straight / turn right / U-turn |
| Start | `waitForStart()` | Waits until you lift the robot and put it back on START |
| Safety | `robotIsLost()` | No line for 2 s? |
| Memory | `saveToMemory(...)` / `printMemory()` | Save the run / show it in the Serial Monitor |

## 4. Tuning knobs (top of YOUR tab)

| Robot does this… | Change | Which way |
|---|---|---|
| Wobbles left-right a lot | `KP` | smaller |
| Wobble grows and grows | `KD` | bigger |
| Drifts off in curves, reacts too late | `KP` | bigger |
| Wheels hum but don't move | `BASE_SPEED` | bigger |
| Turns too early (cuts corners) | `DRIVE_TO_AXLE_MS` | bigger |
| Turns too late (goes past the line) | `DRIVE_TO_AXLE_MS` | smaller |

Change **one** number at a time, upload, test.

## 5. The six steps

| Step | You write | Your robot should now… |
|---|---|---|
| 1 | `isAtJunction()`, `isAtDeadEnd()` | **stop** at every junction and dead end |
| 2 | `lookAtJunction()` | **print** `left=1 straight=0 right=1` in the Serial Monitor |
| 3 | `chooseTurn()` | **explore** the maze with the left-hand rule |
| 4 | `addToPath()` | **print the path** at the finish |
| 5 | `shortenPath()` | print a path **without dead ends** |
| 6 | `endRun()` + fast run | **race** the short path after you put it back on START |

### Step 1: stop at junctions

```cpp
void loop() {
  readSensors();
  if (isAtJunction() || isAtDeadEnd()) {
    stopMotors();
    while (true) { }           // stand still: found one! (press RESET to go again)
  }
  followLineStep();
}

bool isAtJunction() {
  return leftSensorSeesBlack();    // simple version: only sees LEFT turns. Improve it!
}
```

Improve it one idea at a time:
1. Also see right turns: `leftSensorSeesBlack() || rightSensorSeesBlack()`
2. A branch only counts if the **middle** is on the line too: `middleSensorSeesBlack() && (...)`
3. Don't trust it while wobbling: `if (!drivingStraight()) return false;`
4. All 5 black is always a junction (T or cross): `if (allSensorsBlack()) return true;`

```cpp
bool isAtDeadEnd() {
  return !lineIsVisible() && drivingStraight();   // line gone, and we weren't wobbling
}
```

### Step 2: which ways can I go?

```cpp
bool canGoLeft = false;      // put these 3 at the top of your tab
bool canGoStraight = false;
bool canGoRight = false;

void lookAtJunction() {
  driveToAxle();                     // roll the wheels onto the junction, looking left and right
  canGoLeft = leftBranchSeen();
  canGoRight = rightBranchSeen();
  canGoStraight = middleSeesLine();  // still line ahead? then straight on is possible
}
```

### Step 3: the left-hand rule

Put your left hand on the wall of a maze and never let go, and you'll get out. For the robot: **L**eft if you can, else **S**traight, else **R**ight, else **B**ack.

```cpp
char chooseTurn() {
  return 'S';                        // simple version: always straight. Improve it!
}
```

### Step 4: remember the path

```cpp
const int MAX_PATH = 100;
char path[MAX_PATH];
int  pathLength = 0;

void addToPath(char turn) {
  if (pathLength >= MAX_PATH) return;   // list full
  path[pathLength] = turn;
  pathLength = pathLength + 1;
}
```

### Step 5: shorten the path

A **B** means "I went into a dead end and came back". The 3 turns around it are really **one** turn. Add their angles:

| Turn | S | R | B | L |
|---|---|---|---|---|
| Angle | 0 | 90 | 180 | 270 |

Example: **L B R** = 270 + 180 + 90 = 540 → take away 360 → **180 = B**.
Example: **S B L** = 0 + 180 + 270 = 450 → 90 = **R**.

```cpp
void shortenPath() {                  // call it at the end of addToPath()
  if (pathLength < 3) return;
  if (path[pathLength - 2] != 'B') return;
  int total = turnAngle(path[pathLength - 3]) + turnAngle(path[pathLength - 2]) +
              turnAngle(path[pathLength - 1]);
  path[pathLength - 3] = angleToTurn(total % 360);   // % 360 = "wrap around"
  pathLength = pathLength - 2;        // 3 turns became 1
}
```

### Step 6: fast run

At the finish, save the path, wait to be put back on START, then use `path[]` instead of `chooseTurn()`. The full code is in the solution file you get at the end of the day.

## 6. Junction picture table

Sensors seen from behind the robot: `S5 S4 S3 S2 S1` (■ = black).

| What the robot sees while rolling | left | straight | right | Name | Left-hand rule |
|---|---|---|---|---|---|
| ■ □ ■ □ □ → line ahead | 1 | 1 | 0 | left + straight | **L** |
| □ □ ■ □ ■ → nothing ahead | 0 | 0 | 1 | right corner | **R** |
| ■ ■ ■ ■ ■ → nothing ahead | 1 | 0 | 1 | T | **L** |
| ■ ■ ■ ■ ■ → line ahead | 1 | 1 | 1 | cross | **L** |
| □ □ ■ □ ■ → line ahead | 0 | 1 | 1 | right + straight | **S** |
| □ □ □ □ □ | 0 | 0 | 0 | dead end | **B** |
| ■ ■ ■ ■ ■ for a long time | | | | **FINISH bar** | stop |

## 7. Reading the robot's memory

Plug in USB (power rule!), open **Tools → Serial Monitor**, set **115200 baud**. The robot restarts and prints:

```
--- Last run (from memory) ---
Stopped because: FINISH
Turns made (9): L L B L S R B L L
Path (3):       L S R
```

- **Turns made**: everything the robot really did.
- **Path**: what it remembered after shortening. That's the fast-run route.
- **LOST**: it lost the line for 2 seconds. Look at the last turn: that's where things went wrong.

## 8. Error messages in plain words

| Message | Means | Fix |
|---|---|---|
| `'xyz' was not declared in this scope` | The computer doesn't know that name | Check the spelling (capitals count!) or the second tab is missing |
| `expected ';' before ...` | You forgot a `;` | Look at the line **above** the one shown |
| `redefinition of ...` | Something exists twice | You wrote `#include` or pasted a function twice |
| `expected '}' at end of input` | A `{` has no `}` | Count your brackets |
| `avrdude: ... not in sync` / port greyed out | Can't reach the Arduino | Pick the right port, try another cable |

## 9. The robot does X → check Y

| Robot does… | Check |
|---|---|
| Blinks slowly right after calibrating | It wasn't on the line. Put it on START and press RESET |
| Spins and never stops | One sensor wire is loose, or the line is too far away |
| Drives past junctions | `isAtJunction()`: are you checking both sides? |
| Stops on a straight line | Wobble looks like a junction: add the `drivingStraight()` check, or lower `KP` |
| Turns the wrong way | `chooseTurn()` order: L, then S, then R, then B |
| A wheel runs backward | Swap that motor's two wires. Never change the code |
| Fast run goes wrong at once | Did the dry run reach the FINISH? Read the memory |
