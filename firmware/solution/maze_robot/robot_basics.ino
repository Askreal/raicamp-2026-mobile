// =====================================================================
//  robot_basics.ino  -  the robot's BODY: eyes, wheels, steering, memory.
//  RAI CAMP 2026 - Line-Maze Robot
//
//  You don't need to change this file. Read it to see how things work!
//  Your robot's BRAIN is in the other tab (maze_robot).
//
//  This file needs these 4 numbers from YOUR tab (maze_robot):
//    BASE_SPEED, KP, KD, DRIVE_TO_AXLE_MS
//
//  STATUS: PROOF OF CONCEPT (2026-12-05). Taken from the prototype test
//  sketch. Tuned on ONE robot only: retune on hardware (11 Dec).
// =====================================================================

#include <EEPROM.h>   // the Uno's memory that survives switching off


// ======================= WIRING (pin map v1) =========================
// The same on every RAI CAMP robot. Don't change it: fix the wires instead.

const int SENSOR_COUNT = 5;
const int SENSOR_PINS[SENSOR_COUNT] = {A0, A1, A2, A3, A4};  // S1 (RIGHT) ... S5 (LEFT)
// Seen from behind the robot: S5 S4 S3 S2 S1  (left ... right)
const int RIGHT_SENSOR  = 0;   // S1, far right  (its place in the lists above)
const int MIDDLE_SENSOR = 2;   // S3, centre
const int LEFT_SENSOR   = 4;   // S5, far left

const int ENA = 5;    // left motor speed (PWM)
const int IN1 = 6;    // left motor direction
const int IN2 = 7;    // left motor direction
const int IN3 = 8;    // right motor direction
const int IN4 = 9;    // right motor direction
const int ENB = 10;   // right motor speed (PWM)
const int LED_PIN = 13;   // the small "L" LED on the Uno


// ======================= STAFF SETTINGS ==============================
// Campers tune BASE_SPEED, KP, KD and DRIVE_TO_AXLE_MS in their own tab.
// The numbers below are for staff, when one robot behaves oddly.

// ---- Sensors ----
const bool BLACK_GIVES_LOW_NUMBER = true;  // our sensors: black line = LOWER raw number
const int  BLACK_THRESHOLD = 400;   // calibrated value (0..1000) above this = "sees black"
const int  MIN_CONTRAST = 300;      // a sensor must see at least this much difference black vs white

// ---- Steering ----
const int PID_PERIOD_MS = 10;       // steer every 10 ms, so KD works the same at any loop speed
const int MAX_WHEEL_SPEED = 90;     // a wheel never goes faster than this (percent)
const int MIN_WHEEL_SPEED = -15;    // a wheel may run slightly backward in sharp curves

// ---- Calibration ----
const int START_DELAY_MS = 3000;    // time to put the robot down after switching on
const int CALIBRATION_SPEED = 40;   // spin speed while calibrating (percent)
const unsigned long CALIBRATION_TIMEOUT_MS = 1500;  // give up a spin after this long
const unsigned long CENTRE_TIMEOUT_MS = 3000;       // give up centring after this long
const int NUDGE_SPEED = 45;         // centring: power of one short push
const int NUDGE_MS = 30;            // centring: how long one push lasts
const int CENTRE_TOLERANCE = 250;   // "centred" = line within 250 of the middle (~2 mm)

// ---- Junctions and turns ----
const int STRAIGHT_ERROR_LIMIT = 800;  // junctions only count when the robot drives fairly straight
const int BRANCH_LOOK_MS = 150;     // keep looking for side branches this long while rolling
const int FINISH_BLACK_MS = 150;    // all 5 black longer than this while rolling = FINISH bar
const int TURN_SPEED = 35;          // spin speed for turns (percent)
const int TURN_SLOW_SPEED = 30;     // ...slower once the new line reaches the outer sensor
const int BRAKE_PULSE_MS = 30;      // stop quickly: push the other way this long (0 = off)
const int TURN_ESCAPE_MS = 200;     // spin blind this long first, so we leave the old line
const int TURN_TIMEOUT_MS = 3000;   // give up a turn after this long (safety)

// ---- Safety ----
const unsigned long LOST_MS = 2000;        // line gone this long = robot is lost
const unsigned long MAX_RUN_MS = 180000;   // a run never lasts longer than 3 minutes


// ======================= VARIABLES ===================================

int sensorMin[SENSOR_COUNT];        // smallest raw reading seen during calibration
int sensorMax[SENSOR_COUNT];        // biggest raw reading seen during calibration
int sensorValues[SENSOR_COUNT];     // latest readings, 0 = white ... 1000 = black

long lastPosition = 2000;           // where the line was last time (2000 = centre)
int  lastError = 0;                 // steering error from the previous step
unsigned long lastPidTime = 0;      // when the robot last steered

bool leftBranch = false;            // driveToAxle(): did it see a branch on the left?
bool rightBranch = false;           // ...on the right?
unsigned long blackTimeMs = 0;      // driveToAxle(): how long were ALL 5 sensors black?

unsigned long runStartTime = 0;     // when this run started
unsigned long lineSeenTime = 0;     // when the line was last seen

const int MAX_TURNS = 100;
char turnsDone[MAX_TURNS];          // every turn the robot really made this run (for memory)
int  turnsDoneCount = 0;


// ======================= START-UP ====================================

// Set up the pins and the Serial Monitor. Call it first in setup().
void setupRobot() {
  Serial.begin(115200);
  pinMode(ENA, OUTPUT);
  pinMode(IN1, OUTPUT);
  pinMode(IN2, OUTPUT);
  pinMode(IN3, OUTPUT);
  pinMode(IN4, OUTPUT);
  pinMode(ENB, OUTPUT);
  pinMode(LED_PIN, OUTPUT);
  stopMotors();
  Serial.println();
  Serial.println("RAI CAMP maze robot is awake.");
}

void blinkLed(int times, int ms) {
  for (int i = 0; i < times; i++) {
    digitalWrite(LED_PIN, HIGH);
    delay(ms);
    digitalWrite(LED_PIN, LOW);
    delay(ms);
  }
}

// Something is wrong (or we are done): stand still and blink slowly.
// Only the RESET button (or switching off and on) gets out of here.
void waitForReset() {
  stopMotors();
  Serial.println("Waiting for RESET.");
  while (true) blinkLed(1, 500);
}

// Start the clocks of a new run (dry run or fast run).
void startRunClock() {
  runStartTime = millis();
  lineSeenTime = millis();
  turnsDoneCount = 0;
}


// ======================= EYES: THE 5 LINE SENSORS ====================

// Read every sensor 4 times and keep the average (less noise).
// Raw numbers go from 0 to 1023.
void readRawSensors(int raw[]) {
  const int SAMPLES = 4;
  for (int i = 0; i < SENSOR_COUNT; i++) {
    long total = 0;
    for (int s = 0; s < SAMPLES; s++) {
      total += analogRead(SENSOR_PINS[i]);
    }
    raw[i] = total / SAMPLES;
  }
}

// During calibration: is sensor i over black right now? It only says yes
// once that sensor has seen BOTH white and black (a big enough difference),
// and the reading is in the "black third" of what it has seen.
bool calibrationSeesBlack(int i, int raw) {
  int range = sensorMax[i] - sensorMin[i];
  if (range < MIN_CONTRAST) return false;          // has not met the line yet
  if (BLACK_GIVES_LOW_NUMBER) return raw < sensorMin[i] + range / 3;
  return raw > sensorMax[i] - range / 3;
}

// Spin and record min/max until the line is under stopSensor.
// Returns false if that takes too long (no line under the robot?).
bool calibrateWhileSpinning(int leftSpeed, int rightSpeed, int stopSensor) {
  int raw[SENSOR_COUNT];
  setMotors(leftSpeed, rightSpeed);
  unsigned long startTime = millis();
  while (millis() - startTime < CALIBRATION_TIMEOUT_MS) {
    readRawSensors(raw);
    for (int i = 0; i < SENSOR_COUNT; i++) {
      if (raw[i] < sensorMin[i]) sensorMin[i] = raw[i];
      if (raw[i] > sensorMax[i]) sensorMax[i] = raw[i];
    }
    if (calibrationSeesBlack(stopSensor, raw[stopSensor])) {
      stopMotors();
      return true;                                 // the line reached stopSensor
    }
  }
  stopMotors();
  return false;
}

// The real work of calibration. Returns true if it worked.
bool tryToCalibrate() {
  for (int i = 0; i < SENSOR_COUNT; i++) {
    sensorMin[i] = 1023;            // start "too high" so any reading is smaller
    sensorMax[i] = 0;               // start "too low" so any reading is bigger
  }

  // Which sensor is darkest right now? That is roughly where the line is.
  int raw[SENSOR_COUNT];
  readRawSensors(raw);
  int darkest = 0;
  for (int i = 1; i < SENSOR_COUNT; i++) {
    if (BLACK_GIVES_LOW_NUMBER ? raw[i] < raw[darkest] : raw[i] > raw[darkest]) darkest = i;
  }

  // Sweep the line across ALL sensors, edge to edge, then centre on it.
  // Spinning left moves the line towards S1 (right); spinning right moves it
  // towards S5 (left). Go towards the far edge first, so the robot never
  // spins away from the line.
  if (darkest < MIDDLE_SENSOR) {
    // Line is on the RIGHT side: spin right until S5 sees it, then left until S1 does.
    if (!calibrateWhileSpinning(CALIBRATION_SPEED, -CALIBRATION_SPEED, LEFT_SENSOR)) return false;
    delay(100);                                    // let the robot settle
    if (!calibrateWhileSpinning(-CALIBRATION_SPEED, CALIBRATION_SPEED, RIGHT_SENSOR)) return false;
    lastPosition = 0;                              // the line is now on the RIGHT (under S1)
  } else {
    // Line is in the middle or on the LEFT: spin left until S1 sees it, then right until S5 does.
    if (!calibrateWhileSpinning(-CALIBRATION_SPEED, CALIBRATION_SPEED, RIGHT_SENSOR)) return false;
    delay(100);
    if (!calibrateWhileSpinning(CALIBRATION_SPEED, -CALIBRATION_SPEED, LEFT_SENSOR)) return false;
    lastPosition = 4000;                           // the line is now on the LEFT (under S5)
  }
  delay(100);
  centreOnLine();
  readSensors();
  return lineIsVisible();                          // false = centring lost the line
}

// Put the robot ON the line (at START) and call this in setup().
// The robot wiggles left and right to learn what black and white look like,
// then lines itself up on the line. If it fails, the LED blinks slowly
// forever: put the robot back on the line and press RESET.
void calibrateSensors() {
  Serial.println("Put me on the START line. Calibrating in 3 seconds...");
  delay(START_DELAY_MS);
  blinkLed(3, 150);                                // 3 blinks = "here I go"
  if (!tryToCalibrate()) {
    Serial.println("Calibration FAILED: is the robot on the line? Is every sensor wired?");
    waitForReset();
  }
  Serial.println("Calibration OK.");
  delay(1000);                                     // short pause before driving off
  startRunClock();
}

// Turn on the spot in small pushes until the line is under the middle sensor:
// push, stop, look, push again. One long turn does not work: slow, the wheels
// stall; fast, the robot coasts past the line (the sensors are 10 cm in front
// of the wheels, so a small extra turn moves them past 2 sensors).
void centreOnLine() {
  unsigned long startTime = millis();
  while (millis() - startTime < CENTRE_TIMEOUT_MS) {
    int error = readLinePosition() - 2000;       // + = line to the LEFT
    if (abs(error) < CENTRE_TOLERANCE) break;    // centred: done
    if (error > 0) setMotors(-NUDGE_SPEED, NUDGE_SPEED);   // line left -> turn left
    else           setMotors(NUDGE_SPEED, -NUDGE_SPEED);   // line right -> turn right
    delay(NUDGE_MS);                             // one short push...
    stopMotors();
    delay(50);                                   // ...then stand still and look again
  }
  stopMotors();
  // Start steering with the REAL error, not 0, so junction checks wait
  // until the robot has really lined up with the line.
  lastError = readLinePosition() - 2000;
}

// Read the sensors and turn each one into 0 (white) ... 1000 (black),
// using the numbers from calibration. Results go into sensorValues[].
void readSensors() {
  int raw[SENSOR_COUNT];
  readRawSensors(raw);
  for (int i = 0; i < SENSOR_COUNT; i++) {
    if (sensorMax[i] <= sensorMin[i]) {   // calibration failed for this sensor
      sensorValues[i] = 0;                // treat it as "white" instead of crashing
      continue;
    }
    long value;
    if (BLACK_GIVES_LOW_NUMBER) {
      value = map(raw[i], sensorMin[i], sensorMax[i], 1000, 0);  // low number = black = 1000
    } else {
      value = map(raw[i], sensorMin[i], sensorMax[i], 0, 1000);  // high number = black = 1000
    }
    sensorValues[i] = constrain(value, 0, 1000);  // keep inside 0..1000
  }
}

// Does sensor i see black? Uses the latest readSensors().
bool sensorSeesBlack(int i) {
  return sensorValues[i] > BLACK_THRESHOLD;
}

bool leftSensorSeesBlack()   { return sensorSeesBlack(LEFT_SENSOR); }    // S5, far left
bool rightSensorSeesBlack()  { return sensorSeesBlack(RIGHT_SENSOR); }   // S1, far right
bool middleSensorSeesBlack() { return sensorSeesBlack(MIDDLE_SENSOR); }  // S3, centre

// Is there line under the middle three sensors (S2, S3 or S4)?
bool middleSeesLine() {
  return sensorSeesBlack(1) || sensorSeesBlack(MIDDLE_SENSOR) || sensorSeesBlack(3);
}

// Do all 5 sensors see black?
bool allSensorsBlack() {
  for (int i = 0; i < SENSOR_COUNT; i++) {
    if (!sensorSeesBlack(i)) return false;
  }
  return true;
}

// Does at least one sensor see black?
bool lineIsVisible() {
  for (int i = 0; i < SENSOR_COUNT; i++) {
    if (sensorSeesBlack(i)) return true;
  }
  return false;
}

// Where is the line under the robot?
//   0 = under S1 (far RIGHT), 2000 = centre (S3), 4000 = under S5 (far LEFT)
// It is a weighted average: each sensor "votes" with how black it sees.
long readLinePosition() {
  readSensors();
  if (!lineIsVisible()) {
    // Line lost: say it is far to the side where we saw it last,
    // so the steering keeps turning back towards it.
    if (lastPosition < 2000) return 0;
    return 4000;
  }
  long weightedSum = 0;
  long total = 0;
  for (int i = 0; i < SENSOR_COUNT; i++) {
    weightedSum += (long)sensorValues[i] * (i * 1000);  // sensor i sits at position i*1000
    total += sensorValues[i];
  }
  lastPosition = weightedSum / total;
  return lastPosition;
}

// Is the robot driving fairly straight along the line right now?
// When it swings back hard to the line, the line crosses the sensors at a
// slant and can look like a junction or a dead end: don't trust it then.
bool drivingStraight() {
  return abs(lastError) < STRAIGHT_ERROR_LIMIT;
}


// ======================= WHEELS ======================================

// Drive one motor. speedPercent: -100 (full backward) ... 100 (full forward).
void setOneMotor(int enablePin, int pinA, int pinB, int speedPercent) {
  speedPercent = constrain(speedPercent, -100, 100);
  int pwm = abs(speedPercent) * 255 / 100;   // percent -> 0..255 for analogWrite
  if (speedPercent > 0) {          // forward
    digitalWrite(pinA, HIGH);
    digitalWrite(pinB, LOW);
  } else if (speedPercent < 0) {   // backward
    digitalWrite(pinA, LOW);
    digitalWrite(pinB, HIGH);
  } else {                         // 0 = brake: both HIGH, full enable locks the wheel
    digitalWrite(pinA, HIGH);
    digitalWrite(pinB, HIGH);
    pwm = 255;
  }
  analogWrite(enablePin, pwm);
}

// Drive both wheels: -100 (full backward) ... 100 (full forward).
// A wheel that spins the wrong way: swap its two motor wires on the L298N.
// Never change the code for that.
void setMotors(int leftPercent, int rightPercent) {
  setOneMotor(ENA, IN1, IN2, leftPercent);
  setOneMotor(ENB, IN3, IN4, rightPercent);
}

void stopMotors() {
  setMotors(0, 0);
}

// Stop quickly: a short push the other way cancels the coasting, then brake.
// leftSpeed/rightSpeed = how the motors were just driving.
void stopQuickly(int leftSpeed, int rightSpeed) {
  setMotors(-leftSpeed, -rightSpeed);
  delay(BRAKE_PULSE_MS);
  stopMotors();
}


// ======================= STEERING: PID LINE FOLLOWING ================

// One small steering correction. Call it again and again in loop().
// It only steers once every PID_PERIOD_MS. Uses KP, KD, BASE_SPEED from your tab.
void followLineStep() {
  if (millis() - lastPidTime < PID_PERIOD_MS) return;   // not time yet
  lastPidTime = millis();

  long position = readLinePosition();
  int error = position - 2000;               // + = line is to the LEFT, - = to the RIGHT
  float correction = KP * error + KD * (error - lastError);
  lastError = error;

  // Line to the left (+) -> left wheel slower, right wheel faster -> robot turns left.
  int leftSpeed  = constrain(BASE_SPEED - (int)correction, MIN_WHEEL_SPEED, MAX_WHEEL_SPEED);
  int rightSpeed = constrain(BASE_SPEED + (int)correction, MIN_WHEEL_SPEED, MAX_WHEEL_SPEED);
  setMotors(leftSpeed, rightSpeed);
}


// ======================= MOVES AT A JUNCTION =========================

// Roll forward for DRIVE_TO_AXLE_MS so the WHEELS (not the sensors) sit on
// the junction. On the way it keeps looking:
//   - for side branches (a crooked junction shows its 2nd branch a bit later)
//   - how long ALL 5 sensors stay black (a thin line passes quickly, the
//     thick FINISH bar takes about twice as long)
// Afterwards ask: leftBranchSeen(), rightBranchSeen(), sawFinishBar().
void driveToAxle() {
  readSensors();
  leftBranch = leftSensorSeesBlack();        // what it sees right at the junction
  rightBranch = rightSensorSeesBlack();
  blackTimeMs = 0;

  setMotors(BASE_SPEED, BASE_SPEED);
  unsigned long startTime = millis();
  unsigned long lastCheck = startTime;
  while (millis() - startTime < (unsigned long)DRIVE_TO_AXLE_MS) {
    readSensors();
    unsigned long now = millis();
    if (allSensorsBlack()) blackTimeMs += now - lastCheck;
    lastCheck = now;
    if (now - startTime < (unsigned long)BRANCH_LOOK_MS) {   // only in the first part of the roll
      if (leftSensorSeesBlack()) leftBranch = true;
      if (rightSensorSeesBlack()) rightBranch = true;
    }
  }
  stopQuickly(BASE_SPEED, BASE_SPEED);       // no coasting past the junction
  readSensors();                             // the sensors are now past the junction
}

bool leftBranchSeen()  { return leftBranch; }    // last driveToAxle(): a line to the left?
bool rightBranchSeen() { return rightBranch; }   // last driveToAxle(): a line to the right?
bool sawFinishBar()    { return blackTimeMs > (unsigned long)FINISH_BLACK_MS; }

// Spin on the spot until the middle sensor (S3) finds a line again.
// leftSpeed/rightSpeed decide the direction of the spin.
void spinUntilLine(int leftSpeed, int rightSpeed) {
  bool spinningLeft = leftSpeed < rightSpeed;
  // The new line comes in from the side we turn to: S5 first when turning
  // left, S1 first when turning right. When it gets there, slow down.
  int firstSensor = spinningLeft ? LEFT_SENSOR : RIGHT_SENSOR;
  int slowLeft  = spinningLeft ? -TURN_SLOW_SPEED : TURN_SLOW_SPEED;
  int slowRight = -slowLeft;

  setMotors(leftSpeed, rightSpeed);
  delay(TURN_ESCAPE_MS);                     // first get off the line we are on
  unsigned long startTime = millis();
  bool slowedDown = false;
  readSensors();
  while (!sensorSeesBlack(MIDDLE_SENSOR)) {  // wait until S3 sees the line
    if (millis() - startTime > (unsigned long)TURN_TIMEOUT_MS) break;  // safety: never spin forever
    if (!slowedDown && sensorSeesBlack(firstSensor)) {
      setMotors(slowLeft, slowRight);        // the line is near: creep the last bit
      slowedDown = true;
    }
    readSensors();
  }
  if (slowedDown) stopQuickly(slowLeft, slowRight);
  else            stopQuickly(leftSpeed, rightSpeed);
  // If it still went a little past the line, nudge back so the line is under S3.
  lastPosition = spinningLeft ? 0 : 4000;    // spinning left -> any overshoot puts the line RIGHT
  centreOnLine();
}

void turnLeft()   { spinUntilLine(-TURN_SPEED, TURN_SPEED); }
void turnRight()  { spinUntilLine(TURN_SPEED, -TURN_SPEED); }
void turnAround() { spinUntilLine(TURN_SPEED, -TURN_SPEED); }  // U-turn: keep spinning right

// Do one turn: 'L' left, 'R' right, 'B' back (U-turn), 'S' straight on.
// It also writes the turn down, so printMemory() can show every turn made.
void doTurn(char turn) {
  if (turnsDoneCount < MAX_TURNS) {
    turnsDone[turnsDoneCount] = turn;
    turnsDoneCount++;
  }
  if (turn == 'L') turnLeft();
  if (turn == 'R') turnRight();
  if (turn == 'B') turnAround();
  // 'S': nothing to do, just keep following the line
}


// ======================= START AND SAFETY ============================

// Wait (standing still, LED on) until the robot is picked up and then put
// down on a line for 2 seconds. Use it to start the fast run:
// pick the robot up at the finish, put it back on START, let go.
void waitForStart() {
  stopMotors();
  digitalWrite(LED_PIN, HIGH);               // LED on = waiting
  Serial.println("Pick me up and put me back on START...");

  // 1. Wait until the robot is lifted: in the air, every sensor reads "dark".
  unsigned long liftedSince = 0;
  while (true) {
    readSensors();
    if (!allSensorsBlack()) liftedSince = 0;
    else if (liftedSince == 0) liftedSince = millis();
    if (liftedSince != 0 && millis() - liftedSince > 300) break;
  }

  // 2. Wait until it stands on a line (S3 black, S1 and S5 white) for 2 s.
  unsigned long onLineSince = 0;
  while (true) {
    readSensors();
    bool onStartLine = middleSensorSeesBlack() && !leftSensorSeesBlack() && !rightSensorSeesBlack();
    if (!onStartLine) onLineSince = 0;
    else if (onLineSince == 0) onLineSince = millis();
    if (onLineSince != 0 && millis() - onLineSince > 2000) break;
  }

  digitalWrite(LED_PIN, LOW);
  blinkLed(3, 150);                          // 3 blinks = "here I go"
  lastPosition = 2000;
  lastError = readLinePosition() - 2000;     // start steering from where the line really is
  startRunClock();
  Serial.println("GO!");
}

// Is the robot lost? True if it has not seen the line for LOST_MS,
// or the run is taking longer than MAX_RUN_MS.
bool robotIsLost() {
  if (lineIsVisible()) lineSeenTime = millis();
  if (millis() - lineSeenTime > LOST_MS) return true;
  if (millis() - runStartTime > MAX_RUN_MS) return true;
  return false;
}


// ======================= MEMORY (EEPROM) =============================
//
// What is saved (one run, the newest one):
//   address 0   MEMORY_MARK (says "this is ours"; a new Uno has 255 here)
//   address 1   why the run ended: 'F' finish, 'L' lost
//   address 2   how many turns the robot really made
//   address 3   how long the path is
//   then        the turns made, then the path

const byte MEMORY_MARK = 0xB1;
const int  MEMORY_TURNS_START = 4;

// Save this run, so it can be read later with printMemory().
// reason: 'F' = reached the finish, 'L' = lost the line.
void saveToMemory(char reason, char path[], int length) {
  length = constrain(length, 0, MAX_TURNS);
  EEPROM.update(1, reason);
  EEPROM.update(2, turnsDoneCount);
  EEPROM.update(3, length);
  for (int i = 0; i < turnsDoneCount; i++) {
    EEPROM.update(MEMORY_TURNS_START + i, turnsDone[i]);
  }
  for (int i = 0; i < length; i++) {
    EEPROM.update(MEMORY_TURNS_START + turnsDoneCount + i, path[i]);
  }
  EEPROM.update(0, MEMORY_MARK);             // write the mark LAST: a half-saved run never counts
}

// Print turns from memory: "L S R ..."
void printTurnsFromMemory(int address, int count) {
  for (int i = 0; i < count; i++) {
    Serial.print((char)EEPROM.read(address + i));
    Serial.print(' ');
  }
  Serial.println();
}

// Print the last saved run to the Serial Monitor.
void printMemory() {
  Serial.println("--- Last run (from memory) ---");
  int turnsCount = EEPROM.read(2);
  int pathCount = EEPROM.read(3);
  if (EEPROM.read(0) != MEMORY_MARK || turnsCount > MAX_TURNS || pathCount > MAX_TURNS) {
    Serial.println("No run saved yet.");
    return;
  }
  char reason = EEPROM.read(1);
  Serial.print("Stopped because: ");
  if (reason == 'F') Serial.println("FINISH");
  else if (reason == 'L') Serial.println("LOST the line (or took too long)");
  else Serial.println("?");
  Serial.print("Turns made (");
  Serial.print(turnsCount);
  Serial.print("): ");
  printTurnsFromMemory(MEMORY_TURNS_START, turnsCount);
  Serial.print("Path (");
  Serial.print(pathCount);
  Serial.print("):       ");
  printTurnsFromMemory(MEMORY_TURNS_START + turnsCount, pathCount);
  Serial.println("------------------------------");
}
