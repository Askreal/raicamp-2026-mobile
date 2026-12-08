// =====================================================================
//  maze_robot.ino  -  my robot's BRAIN.          Team: ______________
//  RAI CAMP 2026 - Line-Maze Robot  (STARTER)
//
//  The other tab (robot_basics) is the robot's BODY: eyes, wheels,
//  steering, memory. This tab decides WHERE to go.
//
//  Right now the robot only follows the line. Follow the cheat sheet
//  and add the steps below one by one. After each step, upload and
//  check that the robot does the new thing.
//
//    Step 1  Stop at junctions        isAtJunction(), isAtDeadEnd()
//    Step 2  Name the junction        lookAtJunction()
//    Step 3  Left-hand rule           chooseTurn()
//    Step 4  Remember the path        addToPath()
//    Step 5  Shorten the path         shortenPath()
//    Step 6  Fast run                 endRun()
// =====================================================================


// ---------- Tuning: change these for YOUR robot ----------
const int   BASE_SPEED = 35;        // driving speed (percent). Too slow = wheels stall
const float KP = 0.025;             // how hard it steers back to the line
const float KD = 0.05;              // how much it calms the wobble
const int   DRIVE_TO_AXLE_MS = 300; // how long to roll so the WHEELS reach the junction

// TODO Step 2: what the robot saw at a junction (canGoLeft, canGoStraight, canGoRight)
// TODO Step 4: the path (path[], pathLength)
// TODO Step 6: fast run (pathIsReady, fastRun, fastStep)


void setup() {
  setupRobot();          // pins + Serial Monitor
  printMemory();         // show what the last run saved
  calibrateSensors();    // learn black and white, line up on START
}

void loop() {
  // TODO Step 1: stop when the robot reaches a junction or a dead end
  followLineStep();      // stay on the line
}
