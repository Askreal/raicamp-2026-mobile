// =====================================================================
//  maze_robot.ino  -  my robot's BRAIN.          Team: ______________
//  RAI CAMP 2026 - Line-Maze Robot  (SOLUTION, for staff)
//
//  The other tab (robot_basics) is the robot's BODY: eyes, wheels,
//  steering, memory. This tab decides WHERE to go.
//
//  How to use the robot:
//    1. Put it on the START line, switch on: it calibrates and explores
//       the maze with the left-hand rule (the DRY RUN).
//    2. At the FINISH it stops with the LED on.
//    3. Pick it up, put it back on START: after 2 s it races the
//       short path (the FAST RUN). Repeat step 3 for another fast run.
//    Plug in USB + open the Serial Monitor (115200) to see what it did.
//
//  STATUS: PROOF OF CONCEPT (2026-12-05). Retune on hardware (11 Dec).
// =====================================================================


// ---------- Tuning: change these for YOUR robot ----------
const int   BASE_SPEED = 35;        // driving speed (percent). Too slow = wheels stall
const float KP = 0.025;             // how hard it steers back to the line
const float KD = 0.05;              // how much it calms the wobble
const int   DRIVE_TO_AXLE_MS = 300; // how long to roll so the WHEELS reach the junction

// ---------- What the robot saw at a junction  (Step 2) ----------
bool canGoLeft = false;
bool canGoStraight = false;
bool canGoRight = false;

// ---------- The path the robot remembers  (Step 4) ----------
const int MAX_PATH = 100;
char path[MAX_PATH];     // the turns: 'L', 'S', 'R' or 'B' (back)
int  pathLength = 0;     // how many turns are in the path

// ---------- Fast run  (Step 6) ----------
bool pathIsReady = false;  // true once a dry run reached the FINISH
bool fastRun = false;      // false = explore (dry run), true = race the short path
int  fastStep = 0;         // which turn of the path comes next


void setup() {
  setupRobot();          // pins + Serial Monitor
  printMemory();         // show what the last run saved
  calibrateSensors();    // learn black and white, line up on START
}

void loop() {
  if (robotIsLost()) {
    endRun('L');
    return;
  }

  readSensors();
  if (isAtDeadEnd()) {                     // Step 1: the line ended
    stopMotors();
    canGoLeft = false;
    canGoStraight = false;
    canGoRight = false;
  } else if (isAtJunction()) {             // Step 1: a junction
    lookAtJunction();                      // Step 2: which ways can I go?
    if (sawFinishBar()) {
      endRun('F');
      return;
    }
    if (!canGoLeft && !canGoRight) return; // only "straight on": the line just wobbled
  } else {
    followLineStep();                      // nothing special: stay on the line
    return;
  }

  printJunction();

  // Step 6: in the fast run, the path is used up = this is the finish
  if (fastRun && fastStep >= pathLength) {
    endRun('F');
    return;
  }

  char turn;
  if (fastRun) {
    turn = path[fastStep];                 // Step 6: replay the short path
    fastStep = fastStep + 1;
  } else {
    turn = chooseTurn();                   // Step 3: left-hand rule
    addToPath(turn);                       // Step 4 + 5: remember it, shorten it
  }
  Serial.print("  -> ");
  Serial.println(turn);
  doTurn(turn);
}


// ---------- Step 1: am I at a junction? ----------
// A junction = the middle sensor is on the line AND an outer sensor
// (far left or far right) sees black too, because a branch sticks out.
bool isAtJunction() {
  if (allSensorsBlack()) return true;      // a T or a cross: always a junction
  if (!drivingStraight()) return false;    // swinging back to the line: don't trust it
  return middleSensorSeesBlack() && (leftSensorSeesBlack() || rightSensorSeesBlack());
}

// A dead end = the line is gone while the robot drives straight.
bool isAtDeadEnd() {
  return !lineIsVisible() && drivingStraight();
}


// ---------- Step 2: which ways can I go? ----------
void lookAtJunction() {
  driveToAxle();                           // roll the wheels onto the junction, looking left and right
  canGoLeft = leftBranchSeen();
  canGoRight = rightBranchSeen();
  canGoStraight = middleSeesLine();        // still line ahead? then straight on is possible
}

// Show the junction on the Serial Monitor.
void printJunction() {
  Serial.print("Junction: left=");
  Serial.print(canGoLeft);
  Serial.print(" straight=");
  Serial.print(canGoStraight);
  Serial.print(" right=");
  Serial.print(canGoRight);
}


// ---------- Step 3: the left-hand rule (LSRB) ----------
// Left if you can, else Straight, else Right, else Back.
char chooseTurn() {
  if (canGoLeft) return 'L';
  if (canGoStraight) return 'S';
  if (canGoRight) return 'R';
  return 'B';                              // dead end: turn around
}


// ---------- Step 4: remember the turn ----------
void addToPath(char turn) {
  if (pathLength >= MAX_PATH) return;      // the list is full: stop writing
  path[pathLength] = turn;
  pathLength = pathLength + 1;
  shortenPath();                           // Step 5
}


// ---------- Step 5: cut out the dead ends ----------
// A 'B' in the middle of the last 3 turns means: we drove into a dead end
// and came back out. Those 3 turns together = ONE turn.
// Add up their angles:  S = 0, R = 90, B = 180, L = 270  (wrap at 360).
// Example: L B R = 270 + 180 + 90 = 540 -> 540 - 360 = 180 -> B
void shortenPath() {
  if (pathLength < 3) return;
  if (path[pathLength - 2] != 'B') return;
  int total = turnAngle(path[pathLength - 3]) + turnAngle(path[pathLength - 2]) +
              turnAngle(path[pathLength - 1]);
  path[pathLength - 3] = angleToTurn(total % 360);  // % 360 = "wrap around"
  pathLength = pathLength - 2;             // 3 turns became 1
}

// A turn as an angle (turning right = +90).
int turnAngle(char turn) {
  if (turn == 'R') return 90;
  if (turn == 'B') return 180;
  if (turn == 'L') return 270;
  return 0;                                // 'S'
}

// An angle back to a turn.
char angleToTurn(int angle) {
  if (angle == 90) return 'R';
  if (angle == 180) return 'B';
  if (angle == 270) return 'L';
  return 'S';
}


// ---------- Step 6: end of a run ----------
// reason: 'F' = finish, 'L' = lost
void endRun(char reason) {
  stopMotors();
  saveToMemory(reason, path, pathLength);
  Serial.print(reason == 'F' ? "FINISH! " : "LOST. ");
  Serial.print("Path: ");
  for (int i = 0; i < pathLength; i++) {
    Serial.print(path[i]);
    Serial.print(' ');
  }
  Serial.println();

  if (reason == 'F') pathIsReady = true;   // a dry run made it: we know the short path
  if (!pathIsReady) waitForReset();        // dry run failed: press RESET to try again

  fastRun = true;                          // next run = the fast run
  fastStep = 0;
  waitForStart();                          // pick up, put back on START, go
}
