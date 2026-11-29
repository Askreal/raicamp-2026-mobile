// =====================================================================
//  RAI CAMP 2026 - Line-Maze Robot - PROTOTYPE TEST SKETCH
//  STATUS: PROOF OF CONCEPT (2026-11-30). Tuned on ONE prototype only; the
//  constants below still need tuning on more robots before the camp.
// ---------------------------------------------------------------------
//  Purpose: prove the robot design works BEFORE we buy parts for
//  every team. Run the tests in order 1 -> 5 and write down PASS/FAIL.
//
//    TEST_MODE 1  Raw sensors   - do the sensors see black vs white?
//    TEST_MODE 2  Calibration   - is the contrast big enough? Is the
//                                 line seen everywhere across the front?
//    TEST_MODE 3  Motors        - right wheel, right direction, straight?
//    TEST_MODE 4  Line follow   - PID follows the practice line?
//    TEST_MODE 5  Turns         - clean 90 degree turns and U-turns?
//    TEST_MODE 6  Tuner         - straight line, USB attached: change
//                                 KP / KD / speed live with tools/tune_gui.py
//    TEST_MODE 7  Junctions     - USB attached: drive to a junction, STOP and
//                                 report its type (tools/junction_gui.py)
//    TEST_MODE 8  Junctions     - same as 7 but WITHOUT USB: each power-on is one
//                 (no cable)      run, saved in EEPROM; read it later with junction_gui.py
//    TEST_MODE 9  Full maze     - no cable: LSRB dry run to the FINISH bar, then
//                                 put it back on START for the fast run (tools/maze_log.py)
//    TEST_MODE 10 Demo loop     - no cable: explore with LSRB FOREVER (for showing it off).
//                                 Pick it up = pause, put it on a line = go on.
//
//  Change TEST_MODE below, upload, open Serial Monitor at 115200 baud.
//  The sensor / motor / PID parts of this file are the "provided layer"
//  campers get on Day 2, so keep them simple and well commented.
// =====================================================================


// ======================= SETTINGS (change here) ======================

#include <EEPROM.h>                 // test 8 saves its runs in the Uno's EEPROM

const int TEST_MODE = 1;            // which test to run: 1 ... 10

// ---- Pin map v1 (same in every RAI CAMP sketch) ----
const int SENSOR_COUNT = 5;
const int SENSOR_PINS[SENSOR_COUNT] = {A0, A1, A2, A3, A4};  // S1 (RIGHT) ... S5 (LEFT)
// Seen from behind the robot: S5 S4 S3 S2 S1  (left ... right)
const int RIGHT_SENSOR  = 0;   // S1, far right  (place in the arrays above and below)
const int MIDDLE_SENSOR = 2;   // S3, centre
const int LEFT_SENSOR   = 4;   // S5, far left

const int ENA = 5;    // left motor speed (PWM)
const int IN1 = 6;    // left motor direction
const int IN2 = 7;    // left motor direction
const int IN3 = 8;    // right motor direction
const int IN4 = 9;    // right motor direction
const int ENB = 10;   // right motor speed (PWM)

// ---- Sensors ----
// Test 1 tells you which way round your sensors are.
// true  = black line gives a LOWER number than the white board.
// false = black line gives a HIGHER number than the white board.
const bool BLACK_GIVES_LOW_NUMBER = true;  // set by robot_test.py on 2026-11-29
const int  BLACK_THRESHOLD = 400;   // calibrated value (0..1000) above this = "sees black"
const int  MIN_CONTRAST = 300;      // test 2 PASS needs (max - min) above this for every sensor

// ---- Line following (PID, we only use the P and D parts) ----
// Starting values: find better ones with test 6 (tools/tune_gui.py, 'Save to sketch').
const int   BASE_SPEED = 35;  // tuned with tune_gui.py on 2026-11-29
const float KP = 0.025;  // tuned with tune_gui.py on 2026-11-29
const float KD = 0.05;  // tuned with tune_gui.py on 2026-11-29
const int   PID_PERIOD_MS = 10;     // steer every 10 ms, so KD works the same at any loop speed
const int   MAX_WHEEL_SPEED = 90;   // a wheel never goes faster than this (percent)
const int   MIN_WHEEL_SPEED = -15;  // a wheel may run slightly backward in sharp curves

// ---- Turning ----
const int CALIBRATION_SPEED = 40;   // spin speed while calibrating (percent)
const unsigned long CALIBRATION_TIMEOUT_MS = 1500;  // give up a spin step after this long
const unsigned long CENTRE_TIMEOUT_MS = 3000;       // give up centring after this long
const int NUDGE_SPEED = 45;         // centring: power of one short push (strong enough to get moving)
const int NUDGE_MS = 30;            // centring: how long one push lasts (bigger = bigger steps)
const int CENTRE_TOLERANCE = 250;   // "centred" = line within 250 of the middle (~2 mm)
const int FINISH_BLACK_MS = 150;    // test 9: all 5 sensors black longer than this while rolling
                                    // over a junction = the thick FINISH bar (a normal line is shorter)
const unsigned long MAZE_MAX_MS = 180000;  // test 9: give up a run after 3 minutes
const unsigned long MAZE_LOST_MS = 2000;   // test 9: give up if the line is gone this long
const int STRAIGHT_ERROR_LIMIT = 800;   // junctions only count when the last PID error was below this
                                    // (good runs stay under ~450; a swing back to the line is 1000+)
const int TURN_SPEED = 35;          // spin speed for turns (percent)
const int TURN_SLOW_SPEED = 30;     // ...slower once the new line reaches the outer sensor
const int BRAKE_PULSE_MS = 30;      // stop quickly: push the other way this long (0 = off)
const int DRIVE_TO_AXLE_MS = 300;   // time to roll forward (at BASE_SPEED) so the WHEELS sit on the junction
                                    // CAD: sensors are ~103 mm in front of the axle.
                                    // 500 and 400 rolled too far on the prototype (2026-11-30).
                                    // Wheels stop PAST the junction -> smaller; BEFORE it -> bigger.
                                    // Change BASE_SPEED? Scale this the other way (faster = shorter).
                                    // Turns too early: raise it. Overshoots: lower it.
const int TURN_ESCAPE_MS = 200;     // spin blind this long first, so we leave the old line
const int TURN_TIMEOUT_MS = 3000;   // give up a turn after this long (safety)
const int LINE_LOST_STOP_MS = 500;  // test 4/6: stop if the line is gone this long (= end of track)
const int TUNER_MAX_RUN_MS = 10000; // test 6/7: a run always stops after 10 s
const int BRANCH_LOOK_MS = 150;     // test 7: keep looking for side branches this long
                                    // while rolling over a junction (~3 cm at speed 35)

const int START_DELAY_MS = 3000;    // time to put the robot down after switching on


// ======================= VARIABLES ===================================

int sensorMin[SENSOR_COUNT];        // smallest raw reading seen during calibration
int sensorMax[SENSOR_COUNT];        // biggest raw reading seen during calibration
int sensorValues[SENSOR_COUNT];     // latest readings, 0 = white ... 1000 = black

long lastPosition = 2000;           // where the line was last time (2000 = centre)
int  lastError = 0;                 // PID error from the previous step
unsigned long lastPidTime = 0;      // when the PID last steered
int  lastLeftSpeed = 0;             // wheel speeds from the last PID step (test 6 sends them)
int  lastRightSpeed = 0;

// The PID uses these. They start as KP, KD and BASE_SPEED;
// test 6 lets you change them from the PC while the robot runs.
float kp = KP;
float kd = KD;
int   baseSpeed = BASE_SPEED;

bool tunerRunning = false;          // test 6: is the robot driving right now?
unsigned long tunerStartTime = 0;   // test 6: when did this run start?
unsigned long lineLostSince = 0;    // test 4: when did we last see the line?


// ======================= PROVIDED LAYER: SENSORS =====================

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

// Spin over the line and remember the darkest and brightest number each
// sensor sees. Put the robot ON the line, centred, first.
int calibrationStepsDone = 0;      // how far calibration got: 1 = first spin, 2 = second spin, 3 = centred
int calibrationDarkest = 0;        // which sensor saw the line before calibration started

// Returns true if it worked: the line passed under every sensor and the
// robot ends with the line under it.
bool calibrateSensors() {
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
  calibrationDarkest = darkest;
  calibrationStepsDone = 0;

  // Sweep the line across ALL sensors, edge to edge, then centre on it.
  // Spinning left moves the line towards S1 (right); spinning right moves it
  // towards S5 (left). Go towards the far edge first, so the robot never
  // spins away from the line.
  if (darkest < MIDDLE_SENSOR) {
    // Line is on the RIGHT side: spin right until S5 sees it, then left until S1 does.
    if (!calibrateWhileSpinning(CALIBRATION_SPEED, -CALIBRATION_SPEED, LEFT_SENSOR)) return false;
    calibrationStepsDone = 1;
    delay(100);                                    // let the robot settle
    if (!calibrateWhileSpinning(-CALIBRATION_SPEED, CALIBRATION_SPEED, RIGHT_SENSOR)) return false;
    lastPosition = 0;                              // the line is now on the RIGHT (under S1)
  } else {
    // Line is in the middle or on the LEFT: spin left until S1 sees it, then right until S5 does.
    if (!calibrateWhileSpinning(-CALIBRATION_SPEED, CALIBRATION_SPEED, RIGHT_SENSOR)) return false;
    calibrationStepsDone = 1;
    delay(100);
    if (!calibrateWhileSpinning(CALIBRATION_SPEED, -CALIBRATION_SPEED, LEFT_SENSOR)) return false;
    lastPosition = 4000;                           // the line is now on the LEFT (under S5)
  }
  calibrationStepsDone = 2;
  delay(100);
  centreOnLine();
  readSensors();
  if (!lineIsVisible()) return false;            // centring lost the line
  calibrationStepsDone = 3;
  return true;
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
  // Start the PID with the REAL error, not 0. If centring failed, junction
  // checks then wait until the robot has really lined up with the line.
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

// True if at least one sensor sees black. Uses the latest readSensors().
bool lineIsVisible() {
  for (int i = 0; i < SENSOR_COUNT; i++) {
    if (sensorValues[i] > BLACK_THRESHOLD) return true;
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
    // so the PID keeps turning back towards it.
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


// ======================= PROVIDED LAYER: MOTORS ======================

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

// Drive both wheels. A wheel that spins the wrong way: swap its two
// motor wires on the L298N. Never change the code for that.
void setMotors(int leftPercent, int rightPercent) {
  setOneMotor(ENA, IN1, IN2, leftPercent);
  setOneMotor(ENB, IN3, IN4, rightPercent);
}

void stopMotors() {
  setMotors(0, 0);
}


// ======================= PROVIDED LAYER: PID =========================

// One small step of line following. Call it again and again.
// It only steers once every PID_PERIOD_MS, and returns true when it did.
bool followLineStep() {
  if (millis() - lastPidTime < PID_PERIOD_MS) return false;   // not time yet
  lastPidTime = millis();

  long position = readLinePosition();
  int error = position - 2000;               // + = line is to the LEFT, - = to the RIGHT
  float correction = kp * error + kd * (error - lastError);
  lastError = error;

  // Line to the left (+) -> left wheel slower, right wheel faster -> robot turns left.
  lastLeftSpeed  = constrain(baseSpeed - (int)correction, MIN_WHEEL_SPEED, MAX_WHEEL_SPEED);
  lastRightSpeed = constrain(baseSpeed + (int)correction, MIN_WHEEL_SPEED, MAX_WHEEL_SPEED);
  setMotors(lastLeftSpeed, lastRightSpeed);
  return true;
}


// ======================= TURN HELPERS ================================

// Roll forward a little so the wheels (not the sensors) sit on the junction.
void driveToAxle() {
  setMotors(BASE_SPEED, BASE_SPEED);
  delay(DRIVE_TO_AXLE_MS);
  stopQuickly(BASE_SPEED, BASE_SPEED);
}

// Stop quickly: a short push the other way cancels the coasting, then brake.
// leftSpeed/rightSpeed = how the motors were just driving.
void stopQuickly(int leftSpeed, int rightSpeed) {
  setMotors(-leftSpeed, -rightSpeed);
  delay(BRAKE_PULSE_MS);
  stopMotors();
}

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
  while (sensorValues[MIDDLE_SENSOR] < BLACK_THRESHOLD) {   // wait until S3 sees the line
    if (millis() - startTime > TURN_TIMEOUT_MS) break;  // safety: never spin forever
    if (!slowedDown && sensorValues[firstSensor] > BLACK_THRESHOLD) {
      setMotors(slowLeft, slowRight);        // the line is near: creep the last bit
      slowedDown = true;
    }
    readSensors();
  }
  if (slowedDown) stopQuickly(slowLeft, slowRight);
  else            stopQuickly(leftSpeed, rightSpeed);
  // If it still went a little past the line, nudge back so the line is under S3.
  lastPosition = spinningLeft ? 0 : 4000;    // spinning left -> any overshoot puts the line RIGHT
  centreOnLine();                            // also sets lastError to the real error
}

void turnLeft()   { spinUntilLine(-TURN_SPEED, TURN_SPEED); }
void turnRight()  { spinUntilLine(TURN_SPEED, -TURN_SPEED); }
void turnAround() { spinUntilLine(TURN_SPEED, -TURN_SPEED); }  // U-turn: keep spinning right


// ======================= JUNCTION DETECTION ==========================

// Is the robot at a junction (corner, T, or crossroads) right now?
// Uses the latest sensorValues[] (0 = white ... 1000 = black).
// Dead ends are NOT handled here - they show up as "line not visible".
bool isAtJunction() {
  // A junction = the middle sensor is still on the line AND an outer
  // sensor (S5 far left or S1 far right) also sees black, because a
  // branch is sticking out to that side.
  // Needing S3 too stops a wobble (outer sensor brushing the line on
  // its own) from looking like a junction.
  bool middleBlack = sensorValues[MIDDLE_SENSOR] > BLACK_THRESHOLD;   // S3
  bool leftBlack   = sensorValues[LEFT_SENSOR] > BLACK_THRESHOLD;     // S5
  bool rightBlack  = sensorValues[RIGHT_SENSOR] > BLACK_THRESHOLD;    // S1
  return middleBlack && (leftBlack || rightBlack);
}


// ======================= THE TESTS ===================================

// Test 1: print raw numbers. Open Tools -> Serial Plotter to see lines.
void showRawSensors() {
  int raw[SENSOR_COUNT];
  readRawSensors(raw);
  for (int i = 0; i < SENSOR_COUNT; i++) {
    Serial.print("S");
    Serial.print(i + 1);
    Serial.print(":");
    Serial.print(raw[i]);
    Serial.print(" ");
  }
  Serial.println();
  delay(50);
}

// Test 2 (part 1): print the calibration result with PASS/FAIL per sensor.
void printCalibrationReport() {
  bool allPassed = true;
  Serial.println("Sensor\tmin\tmax\tcontrast\tresult");
  for (int i = 0; i < SENSOR_COUNT; i++) {
    int contrast = sensorMax[i] - sensorMin[i];
    bool passed = contrast > MIN_CONTRAST;
    if (!passed) allPassed = false;
    Serial.print("S");
    Serial.print(i + 1);
    Serial.print("\t");
    Serial.print(sensorMin[i]);
    Serial.print("\t");
    Serial.print(sensorMax[i]);
    Serial.print("\t");
    Serial.print(contrast);
    Serial.print("\t\t");
    Serial.println(passed ? "PASS" : "FAIL");
  }
  Serial.println(allPassed ? "CALIBRATION: PASS" : "CALIBRATION: FAIL (sensor too high/low, or not over the line?)");
}

// Test 2 (part 2): print calibrated values and the line position.
void showLinePosition() {
  long position = readLinePosition();
  for (int i = 0; i < SENSOR_COUNT; i++) {
    Serial.print("S");
    Serial.print(i + 1);
    Serial.print(":");
    Serial.print(sensorValues[i]);
    Serial.print(" ");
  }
  Serial.print("pos:");
  Serial.println(position);
  delay(50);
}

// Test 3: each wheel in each direction, then drive straight.
void runMotorTest() {
  Serial.println("Lift the wheels off the table. Watch which wheel turns.");
  delay(2000);

  Serial.println("LEFT wheel FORWARD");
  setMotors(BASE_SPEED, 0);
  delay(1500);
  stopMotors();
  delay(500);

  Serial.println("LEFT wheel BACKWARD");
  setMotors(-BASE_SPEED, 0);
  delay(1500);
  stopMotors();
  delay(500);

  Serial.println("RIGHT wheel FORWARD");
  setMotors(0, BASE_SPEED);
  delay(1500);
  stopMotors();
  delay(500);

  Serial.println("RIGHT wheel BACKWARD");
  setMotors(0, -BASE_SPEED);
  delay(1500);
  stopMotors();

  Serial.println("Put the robot on the floor. Driving straight in 5 s...");
  delay(5000);
  setMotors(BASE_SPEED, BASE_SPEED);
  delay(2000);
  stopMotors();
  Serial.println("Done. PASS if it drifted less than a hand width.");
}

// Test 4: follow the line; stop at the end of the track.
void lineFollowTestStep() {
  followLineStep();
  if (lineIsVisible()) {
    lineLostSince = millis();              // still on the line: reset the clock
  } else if (millis() - lineLostSince > LINE_LOST_STOP_MS) {
    stopMotors();                          // line gone for a while = end of track
    while (true) { }                       // stay stopped until reset
  }
}

// Test 5: follow the line, turn where the line goes, U-turn at dead ends.
// Prefers left, so on the maze it behaves like a simple left-hand rule.
void turnTestStep() {
  readSensors();
  if (isAtJunction()) {
    bool leftSeen  = sensorValues[LEFT_SENSOR] > BLACK_THRESHOLD;    // a branch on the left? (S5)
    bool rightSeen = sensorValues[RIGHT_SENSOR] > BLACK_THRESHOLD;   // a branch on the right? (S1)
    stopMotors();
    driveToAxle();
    if (leftSeen) {
      turnLeft();
    } else if (rightSeen) {
      turnRight();
    }
  } else if (!lineIsVisible()) {
    stopMotors();                          // dead end: no line at all
    driveToAxle();
    turnAround();
  } else {
    followLineStep();
  }
}


// ---- Test 6: straight-line tuner, driven by tools/tune_gui.py ----
// The PC sends one command per line:
//   kp 0.03   kd 0.5   speed 40   cal   go   stop
// While driving, the robot sends one line every PID step:
//   T:<ms since go> E:<error> L:<left %> R:<right %> V:<1 = line seen>

void printTunerValues() {
  Serial.print("VALUES kp=");
  Serial.print(kp, 4);                     // 4 digits after the point
  Serial.print(" kd=");
  Serial.print(kd, 3);
  Serial.print(" speed=");
  Serial.println(baseSpeed);
}

void endTunerRun(const char* reason) {
  stopMotors();
  tunerRunning = false;
  Serial.print("END ");
  Serial.println(reason);                  // line_end, time or stopped
}

void handleTunerCommand() {
  if (!Serial.available()) return;         // nothing from the PC
  String command = Serial.readStringUntil('\n');
  command.trim();                          // remove spaces and line endings
  if (command.startsWith("kp ")) {
    kp = command.substring(3).toFloat();
  } else if (command.startsWith("kd ")) {
    kd = command.substring(3).toFloat();
  } else if (command.startsWith("speed ")) {
    baseSpeed = command.substring(6).toInt();
  } else if (command == "cal") {
    calibrateSensors();                    // robot must be on the line
    printCalibrationReport();
  } else if (command == "go") {
    lastPosition = 2000;                   // fresh start...
    lastError = readLinePosition() - 2000; // ...from the REAL error (0 would hide a crooked start)
    lineLostSince = millis();
    tunerStartTime = millis();
    tunerRunning = true;
    Serial.println("START");
  } else if (command == "stop") {
    endTunerRun("stopped");
  }
  printTunerValues();                      // tell the PC what is set now
}

void tunerTestStep() {
  handleTunerCommand();
  if (!tunerRunning) return;
  if (followLineStep()) {                  // it steered: report this step
    Serial.print("T:");
    Serial.print(millis() - tunerStartTime);
    Serial.print(" E:");
    Serial.print(lastError);
    Serial.print(" L:");
    Serial.print(lastLeftSpeed);
    Serial.print(" R:");
    Serial.print(lastRightSpeed);
    Serial.print(" V:");
    Serial.println(lineIsVisible() ? 1 : 0);
  }
  if (lineIsVisible()) {
    lineLostSince = millis();
  } else if (millis() - lineLostSince > LINE_LOST_STOP_MS) {
    endTunerRun("line_end");             // line gone = end of the straight
  }
  if (tunerRunning && millis() - tunerStartTime > TUNER_MAX_RUN_MS) {
    endTunerRun("time");
  }
}


// ---- Test 7: junction check, driven by tools/junction_gui.py ----
// Same commands as test 6 (cal, go, stop). On "go" the robot follows the
// line until it finds a junction or a dead end, then STOPS and sends:
//   JUNCTION left=1 straight=0 right=1 type=T
// This is the same job campers do on Day 2.

// Is there line under the middle three sensors (S2, S3, S4)?
bool middleSeesLine() {
  return sensorValues[1] > BLACK_THRESHOLD ||
         sensorValues[MIDDLE_SENSOR] > BLACK_THRESHOLD ||
         sensorValues[3] > BLACK_THRESHOLD;
}

// Give the junction a name from what the robot found.
const char* junctionName(bool left, bool straight, bool right) {
  if (left && straight && right) return "CROSS";
  if (left && right)             return "T";
  if (left && straight)          return "LEFT_STRAIGHT";
  if (right && straight)         return "RIGHT_STRAIGHT";
  if (left)                      return "LEFT_CORNER";
  if (right)                     return "RIGHT_CORNER";
  if (straight)                  return "STRAIGHT_ONLY";   // should not happen at a junction
  return "DEAD_END";
}

void reportJunction(bool left, bool straight, bool right) {
  Serial.print("JUNCTION left=");
  Serial.print(left ? 1 : 0);
  Serial.print(" straight=");
  Serial.print(straight ? 1 : 0);
  Serial.print(" right=");
  Serial.print(right ? 1 : 0);
  Serial.print(" type=");
  Serial.println(junctionName(left, straight, right));
  endTunerRun("junction");               // stop and wait for the next "go"
}

// One step of driving towards a junction, used by test 7 and test 8.
// Returns NO_JUNCTION_YET while the robot is still following the line.
// At a junction or dead end it rolls onto it, STOPS, and returns a code:
//   left branch = 1, straight on = 2, right branch = 4, added together.
//   Examples: T = 1 + 4 = 5, CROSS = 1 + 2 + 4 = 7, dead end = 0.
const int NO_JUNCTION_YET = -1;
unsigned long junctionBlackMs = 0;         // how long all 5 sensors were black at the last junction
int junctionPattern = 0;                   // which sensors were black when it was found (S1 = 1, S2 = 2, S3 = 4 ...)
int junctionError = 0;                     // the PID error just before it was found

int junctionCode(bool left, bool straight, bool right) {
  int code = 0;
  if (left)     code = code + 1;
  if (straight) code = code + 2;
  if (right)    code = code + 4;
  return code;
}

int junctionStep() {
  readSensors();

  // Only trust a junction while the robot drives fairly straight. When it
  // swings back hard to the line, the line crosses the sensors at a slant
  // and can cover S3 and an edge sensor at once: that is not a junction.
  bool drivingStraight = abs(lastError) < STRAIGHT_ERROR_LIMIT;
  // But ALL five sensors black is always a junction (a T or a cross): a slanted
  // line can't cover all five unless the robot is more than ~60 degrees off.
  bool junctionHere = (drivingStraight && isAtJunction()) || allSensorsBlack();

  // Remember what the robot saw right now, for the test 9 log.
  junctionPattern = sensorPattern();
  junctionError = lastError;

  if (junctionHere) {
    bool leftSeen  = sensorValues[LEFT_SENSOR] > BLACK_THRESHOLD;    // S5
    bool rightSeen = sensorValues[RIGHT_SENSOR] > BLACK_THRESHOLD;   // S1

    // Roll forward so the wheels sit on the junction. For the first part of
    // the roll keep watching both sides: if the robot met the junction a bit
    // crooked, the second branch shows up a moment later.
    // Also time how long ALL five sensors stay black: a normal crossing line
    // passes quickly, the thick FINISH bar takes about twice as long.
    setMotors(BASE_SPEED, BASE_SPEED);
    unsigned long startTime = millis();
    unsigned long lastCheck = startTime;
    junctionBlackMs = 0;
    while (millis() - startTime < DRIVE_TO_AXLE_MS) {
      readSensors();
      unsigned long now = millis();
      if (allSensorsBlack()) junctionBlackMs += now - lastCheck;
      lastCheck = now;
      if (now - startTime < BRANCH_LOOK_MS) {
        if (sensorValues[LEFT_SENSOR] > BLACK_THRESHOLD) leftSeen = true;
        if (sensorValues[RIGHT_SENSOR] > BLACK_THRESHOLD) rightSeen = true;
      }
    }
    stopQuickly(BASE_SPEED, BASE_SPEED);   // no coasting past the junction

    // The sensors are now ~10 cm past the junction: line there = a straight way on.
    readSensors();
    return junctionCode(leftSeen, middleSeesLine(), rightSeen);
  }

  if (!lineIsVisible() && drivingStraight) {
    stopMotors();                          // line ended while we drove straight = dead end
    junctionBlackMs = 0;
    return junctionCode(false, false, false);
  }

  followLineStep();                        // (line lost in a swing: the PID steers back to it)
  return NO_JUNCTION_YET;
}

// The 5 sensors as one number: S1 black adds 1, S2 adds 2, S3 adds 4, S4 adds 8, S5 adds 16.
int sensorPattern() {
  int pattern = 0;
  for (int i = 0; i < SENSOR_COUNT; i++) {
    if (sensorValues[i] > BLACK_THRESHOLD) pattern = pattern + (1 << i);
  }
  return pattern;
}

bool allSensorsBlack() {
  for (int i = 0; i < SENSOR_COUNT; i++) {
    if (sensorValues[i] < BLACK_THRESHOLD) return false;
  }
  return true;
}

void junctionTestStep() {
  handleTunerCommand();
  if (!tunerRunning) return;

  int found = junctionStep();
  if (found != NO_JUNCTION_YET) {
    reportJunction(found & 1, found & 2, found & 4);   // "& 1" = is the "1" part in the code?
  } else if (millis() - tunerStartTime > TUNER_MAX_RUN_MS) {
    endTunerRun("time");
  }
}


// ---- Test 8: junction check WITHOUT the USB cable, saved in EEPROM ----
// The Uno has 1024 bytes of EEPROM: memory that survives switching off.
// Every power-on (or RESET button press) is one run:
//   wait 3 s -> calibrate (spin) -> follow the line -> stop at the first
//   junction -> save the junction and the PID error of the run -> LED on.
// Later, plug in USB and press "Read robot memory" in tools/junction_gui.py.
//
// What is in the EEPROM:
//   address 0      LOG_MARK (says "this is our log", a new board has 255 here)
//   address 1, 2   how many bytes of runs are stored (an int)
//   address 3 ...  the runs, one after another. Each run is:
//                  [junction code] [number of samples] [samples ...]
//   A sample is the PID error / 16, so it fits in one byte (-125 ... 125).
//   127 means "line lost" at that moment. Junction code 8 = no junction in 10 s.

const byte LOG_MARK = 0xA8;
const int  LOG_START = 3;                  // first address used for runs
const int  LOG_SAMPLE_MS = 20;             // save the error every 20 ms
const int  LOG_MAX_SAMPLES = 250;          // 250 x 20 ms = the first 5 s of a run
const int  LINE_LOST_SAMPLE = 127;
const int  NO_JUNCTION_CODE = 8;
const int  LED_PIN = 13;                   // the small "L" LED on the Uno

signed char logSamples[LOG_MAX_SAMPLES];   // this run's samples, kept in RAM until the end
int  logSampleCount = 0;
unsigned long lastLogTime = 0;
unsigned long runStartTime = 0;
bool runFinished = false;
bool talkingToPc = false;                  // true when the PC asked for the log

// Test 8 and test 9 store different things, so each has its own mark.
byte logMark() {
  if (TEST_MODE >= 9) return LOG_MARK + 1;     // test 9 and 10 share one log format
  return LOG_MARK;
}

int logBytesUsed() {
  if (EEPROM.read(0) != logMark()) return 0;  // nothing saved yet (or another test's log)
  int used;
  EEPROM.get(1, used);
  return used;
}

void clearLog() {
  EEPROM.update(0, logMark());
  EEPROM.put(1, 0);
}

// Save the error now and then while driving (in RAM; EEPROM is slow to write).
void recordSample() {
  if (millis() - lastLogTime < LOG_SAMPLE_MS) return;
  if (logSampleCount >= LOG_MAX_SAMPLES) return;     // RAM buffer full: keep the first 5 s
  lastLogTime = millis();
  int sample = LINE_LOST_SAMPLE;
  if (lineIsVisible()) sample = constrain(lastError / 16, -125, 125);
  logSamples[logSampleCount] = sample;
  logSampleCount++;
}

// Copy this run into EEPROM. Returns false if the memory is full.
bool saveRun(int code) {
  int used = logBytesUsed();
  int space = EEPROM.length() - LOG_START - used;
  if (space < 2) return false;                        // not even room for the junction
  int count = min(logSampleCount, space - 2);         // cut the samples if needed
  int address = LOG_START + used;
  EEPROM.update(address, code);
  EEPROM.update(address + 1, count);
  for (int i = 0; i < count; i++) {
    EEPROM.update(address + 2 + i, (byte)logSamples[i]);
  }
  EEPROM.update(0, logMark());                        // mark the log as ours (first run)
  EEPROM.put(1, used + 2 + count);                    // write the size LAST, so a half-saved
  return true;                                        // run is never counted
}

// Send the whole log to the PC, one run per two lines.
void dumpLog() {
  int used = logBytesUsed();
  Serial.print("LOG BEGIN used=");
  Serial.print(used);
  Serial.print(" of ");
  Serial.println(EEPROM.length() - LOG_START);
  int address = LOG_START;
  int run = 1;
  while (address < LOG_START + used) {
    int code = EEPROM.read(address);
    int count = EEPROM.read(address + 1);
    Serial.print("RUN ");
    Serial.print(run);
    Serial.print(" left=");
    Serial.print(code & 1 ? 1 : 0);
    Serial.print(" straight=");
    Serial.print(code & 2 ? 1 : 0);
    Serial.print(" right=");
    Serial.print(code & 4 ? 1 : 0);
    Serial.print(" type=");
    if (code == NO_JUNCTION_CODE) Serial.print("NO_JUNCTION");
    else Serial.print(junctionName(code & 1, code & 2, code & 4));
    Serial.print(" samples=");
    Serial.println(count);
    Serial.print("E");
    for (int i = 0; i < count; i++) {
      Serial.print(" ");
      Serial.print((signed char)EEPROM.read(address + 2 + i));
    }
    Serial.println();
    address = address + 2 + count;
    run++;
  }
  Serial.println("LOG END");
}

// Commands from the PC: "dump" sends the log, "clear" empties it.
// Returns true if a command came in.
bool handleLogCommand() {
  if (!Serial.available()) return false;
  String command = Serial.readStringUntil('\n');
  command.trim();
  if (command == "dump") {
    if (TEST_MODE >= 9) dumpMazeLog();
    else dumpLog();
  } else if (command == "clear") {
    clearLog();
    Serial.println("LOG CLEARED");
  }
  return true;
}

// Wait up to ms milliseconds for the PC. True = the PC is there.
bool waitForPc(unsigned long ms) {
  unsigned long startTime = millis();
  while (millis() - startTime < ms) {
    if (handleLogCommand()) return true;
  }
  return false;
}

void blinkLed(int times, int ms) {
  for (int i = 0; i < times; i++) {
    digitalWrite(LED_PIN, HIGH);
    delay(ms);
    digitalWrite(LED_PIN, LOW);
    delay(ms);
  }
}

void finishLoggedRun(int code) {
  stopMotors();
  runFinished = true;
  if (saveRun(code)) {
    digitalWrite(LED_PIN, HIGH);           // LED stays ON = saved
  } else {
    while (true) blinkLed(1, 100);         // fast blinking forever = memory full
  }
}

void loggedRunStep() {
  if (talkingToPc) {
    handleLogCommand();                    // USB mode: just answer the PC
    return;
  }
  if (runFinished) return;                 // wait for RESET / power off

  int found = junctionStep();
  if (found != NO_JUNCTION_YET) {
    finishLoggedRun(found);
  } else {
    recordSample();
    if (millis() - runStartTime > TUNER_MAX_RUN_MS) finishLoggedRun(NO_JUNCTION_CODE);
  }
}


// ---- Test 9: the full maze, no cable ----
// Power on (or RESET) = DRY RUN: calibrate, explore with LSRB, record every
// turn, and shorten the path whenever a dead end shows up in it.
// FINISH: a thick black bar, OR just pick the robot up where the finish is
// (lifted, all sensors read dark for a long time = the same as the bar).
// It stops with the LED on. Pick it up, put it back on
// START, and after 2 s it does the FAST RUN on the short path. When the
// path is used up, the next line end or junction is the finish. Do this as
// often as you like. RESET starts a new dry run.
// Everything is saved in EEPROM; read it with tools/maze_log.py.

const bool DEMO_FOREVER = (TEST_MODE == 10);  // test 10: never finish, just keep exploring
const int MAZE_MAX_PATH = 100;
char path[MAZE_MAX_PATH];                  // the turns: 'L', 'S', 'R' or 'B' (back)
int  pathLength = 0;
bool fastRun = false;                      // false = dry run (exploring), true = fast run
int  fastStep = 0;                         // fast run: which turn of the path is next
unsigned long mazeStartTime = 0;
bool mazeDriving = false;                  // false = standing still (finished or waiting)
bool pathReady = false;                    // true once a dry run reached the FINISH
bool wasLifted = false;                    // waiting: has the robot been picked up yet?
unsigned long liftedSince = 0;
unsigned long onLineSince = 0;

// Save one byte at the end of the EEPROM log (if there is room).
void logByte(int value) {
  int used = logBytesUsed();
  if (LOG_START + used >= (int)EEPROM.length()) return;   // full: stop logging, keep driving
  EEPROM.update(0, logMark());
  EEPROM.update(LOG_START + used, value);
  EEPROM.put(1, used + 1);
}

// LSRB = left-hand rule: Left if you can, else Straight, else Right, else Back.
char chooseTurn(int code) {
  if (code & 1) return 'L';
  if (code & 2) return 'S';
  if (code & 4) return 'R';
  return 'B';
}

void doTurn(char turn) {
  if (turn == 'L') turnLeft();
  if (turn == 'R') turnRight();
  if (turn == 'B') turnAround();
  // 'S': nothing to do, just keep following the line
}

// Each turn as an angle (turning right = +90), to shorten the path.
int turnAngle(char turn) {
  if (turn == 'R') return 90;
  if (turn == 'B') return 180;
  if (turn == 'L') return 270;
  return 0;                                // 'S'
}

char angleToTurn(int angle) {
  if (angle == 90)  return 'R';
  if (angle == 180) return 'B';
  if (angle == 270) return 'L';
  return 'S';
}

// A "B" in the middle of the last three turns means we went into a dead end
// and came back out. Those three turns together = one turn: add up their
// angles. Example: L B R = 270 + 180 + 90 = 540 -> 180 = B. S B L -> R.
void shortenPath() {
  if (pathLength < 3) return;
  if (path[pathLength - 2] != 'B') return;
  int total = turnAngle(path[pathLength - 3]) + turnAngle(path[pathLength - 2]) +
              turnAngle(path[pathLength - 1]);
  path[pathLength - 3] = angleToTurn(total % 360);
  pathLength = pathLength - 2;
}

// Save how calibration went: steps done, where the line was, final error,
// and each sensor's contrast (max - min, divided by 4 to fit in a byte).
void logCalibration() {
  logByte('C');
  logByte(calibrationStepsDone);
  logByte(calibrationDarkest);
  readSensors();
  if (lineIsVisible()) logByte(constrain((readLinePosition() - 2000) / 16, -125, 125));
  else logByte(LINE_LOST_SAMPLE);
  for (int i = 0; i < SENSOR_COUNT; i++) {
    logByte(min((sensorMax[i] - sensorMin[i]) / 4, 255));
  }
}

void startMazeRun(bool fast) {
  fastRun = fast;
  fastStep = 0;
  if (!fast) pathLength = 0;
  logByte(fast ? 'F' : 'D');
  digitalWrite(LED_PIN, LOW);
  lineLostSince = millis();
  mazeStartTime = millis();
  mazeDriving = true;
}

void stopMazeRun(char reason) {
  stopMotors();
  mazeDriving = false;
  logByte(reason);                         // 'X' finish, 'T' too slow, 'Q' lost, 'E' path ended
  if (reason == 'X') logByte(min(junctionBlackMs / 4, 255));
  if (reason == 'X' && !fastRun && !DEMO_FOREVER) {   // save the short path for the fast run
    pathReady = true;
    logByte('P');
    logByte(pathLength);
    for (int i = 0; i < pathLength; i++) logByte(path[i]);
  }
  digitalWrite(LED_PIN, HIGH);             // LED on = standing still, waiting
  wasLifted = false;
}

// Standing still after a run: wait until the robot is picked up (all sensors
// dark) and then put down on a line (S3 black, S1 and S5 white) for 2 s.
void waitForStartStep() {
  if (!pathReady && !DEMO_FOREVER) return; // no fast run until a dry run reached the FINISH
  readSensors();
  if (allSensorsBlack()) {
    if (liftedSince == 0) liftedSince = millis();
    if (millis() - liftedSince > 300) wasLifted = true;
  } else {
    liftedSince = 0;
  }
  bool onStartLine = sensorValues[MIDDLE_SENSOR] > BLACK_THRESHOLD &&
                     sensorValues[LEFT_SENSOR] < BLACK_THRESHOLD &&
                     sensorValues[RIGHT_SENSOR] < BLACK_THRESHOLD;
  if (!wasLifted || !onStartLine) {
    onLineSince = 0;
    return;
  }
  if (onLineSince == 0) onLineSince = millis();
  if (millis() - onLineSince > 2000) {     // stood on a line for 2 s: go!
    onLineSince = 0;
    blinkLed(3, 150);
    lastPosition = 2000;
    lastError = readLinePosition() - 2000;
    startMazeRun(!DEMO_FOREVER);           // demo: go on exploring; test 9: the fast run
  }
}

void mazeStep() {
  if (talkingToPc) {
    handleLogCommand();                    // USB mode: just answer the PC
    return;
  }
  if (!mazeDriving) {
    waitForStartStep();
    return;
  }

  int found = junctionStep();
  if (found == NO_JUNCTION_YET) {
    if (lineIsVisible()) lineLostSince = millis();
    if (millis() - lineLostSince > MAZE_LOST_MS) stopMazeRun('Q');
    if (!DEMO_FOREVER && millis() - mazeStartTime > MAZE_MAX_MS) stopMazeRun('T');
    return;
  }
  if (found == 2) return;                  // only "straight on" = not a real junction

  if (junctionBlackMs > FINISH_BLACK_MS) { // the thick bar: we made it!
    stopMazeRun('X');
    return;
  }

  char turn;
  if (fastRun) {
    if (fastStep >= pathLength) {          // every turn of the path is done:
      junctionBlackMs = 0;                 // this line end / junction is the finish
      stopMazeRun('X');
      return;
    }
    turn = path[fastStep];
    fastStep++;
  } else {
    turn = chooseTurn(found);
    if (!DEMO_FOREVER && pathLength < MAZE_MAX_PATH) {
      path[pathLength] = turn;
      pathLength++;
      shortenPath();
    }
  }
  logByte('J');                            // what the robot saw and did here
  logByte(found);
  logByte(min(junctionBlackMs / 4, 255));
  logByte(junctionPattern);
  logByte(constrain(junctionError / 16, -125, 125));
  logByte(turn);
  doTurn(turn);
}

// Send the maze log to the PC as readable lines.
void dumpMazeLog() {
  int used = logBytesUsed();
  Serial.print("MAZE LOG BEGIN used=");
  Serial.println(used);
  int address = LOG_START;
  int junction = 0;
  while (address < LOG_START + used) {
    char event = EEPROM.read(address);
    address++;
    if (event == 'D' || event == 'F') {
      if (event == 'F') Serial.println("FAST RUN");
      else Serial.println(DEMO_FOREVER ? "DEMO START" : "DRY RUN");
      junction = 0;
    } else if (event == 'J') {
      int code = EEPROM.read(address);
      junction++;
      Serial.print("JUNCTION ");
      Serial.print(junction);
      Serial.print(" type=");
      Serial.print(junctionName(code & 1, code & 2, code & 4));
      Serial.print(" black_ms=");
      Serial.print(EEPROM.read(address + 1) * 4);
      Serial.print(" seen=");                // S5 S4 S3 S2 S1, as seen from behind the robot
      int pattern = EEPROM.read(address + 2);
      for (int i = SENSOR_COUNT - 1; i >= 0; i--) Serial.print((pattern >> i) & 1);
      Serial.print(" err=");
      Serial.print((signed char)EEPROM.read(address + 3) * 16);
      Serial.print(" turn=");
      Serial.println((char)EEPROM.read(address + 4));
      address = address + 5;
    } else if (event == 'X') {
      Serial.print(DEMO_FOREVER ? "PAUSED (picked up) black_ms=" : "FINISH black_ms=");
      Serial.println(EEPROM.read(address) * 4);
      address++;
    } else if (event == 'P') {
      int length = EEPROM.read(address);
      Serial.print("SHORT PATH ");
      for (int i = 0; i < length; i++) Serial.print((char)EEPROM.read(address + 1 + i));
      Serial.println();
      address = address + 1 + length;
    } else if (event == 'C') {
      int steps = EEPROM.read(address);
      Serial.print("CALIBRATION ");
      Serial.print(steps == 3 ? "OK" : "FAILED");
      Serial.print(" steps_done=");
      Serial.print(steps);
      Serial.print("/3 line_at_start=S");
      Serial.print(EEPROM.read(address + 1) + 1);
      Serial.print(" err_after=");
      int errorByte = (signed char)EEPROM.read(address + 2);
      if (errorByte == LINE_LOST_SAMPLE) Serial.print("no_line");
      else Serial.print(errorByte * 16);
      Serial.print(" contrast S1..S5=");
      for (int i = 0; i < SENSOR_COUNT; i++) {
        Serial.print(EEPROM.read(address + 3 + i) * 4);
        Serial.print(i < SENSOR_COUNT - 1 ? "," : "\n");
      }
      address = address + 3 + SENSOR_COUNT;
    } else if (event == 'T') {
      Serial.println("STOPPED: took longer than 3 minutes");
    } else if (event == 'Q') {
      Serial.println("STOPPED: lost the line");
    } else if (event == 'E') {
      Serial.println("STOPPED: more junctions than the short path has");
    }
  }
  Serial.println("MAZE LOG END");
}


// ======================= SETUP AND LOOP ==============================

void setup() {
  Serial.begin(115200);
  pinMode(ENA, OUTPUT);
  pinMode(IN1, OUTPUT);
  pinMode(IN2, OUTPUT);
  pinMode(IN3, OUTPUT);
  pinMode(IN4, OUTPUT);
  pinMode(ENB, OUTPUT);
  stopMotors();

  Serial.print("RAI CAMP prototype test, TEST_MODE = ");
  Serial.println(TEST_MODE);
  if (TEST_MODE == 1) {
    Serial.println("Hold each sensor over white, then black.");
    Serial.println("PASS if every number jumps clearly. Note: is black LOWER or HIGHER?");
    Serial.println("-> set BLACK_GIVES_LOW_NUMBER at the top to match.");
    return;                                // no motors, no delay needed
  }

  if (TEST_MODE == 6 || TEST_MODE == 7) {
    Serial.println(TEST_MODE == 6 ? "TUNER READY" : "JUNCTION TEST READY");  // the PC tools wait for this
    printTunerValues();
    return;                                // the PC sends commands from here on
  }

  if (TEST_MODE == 9 || TEST_MODE == 10) {
    pinMode(LED_PIN, OUTPUT);
    Serial.println("MAZE READY");          // tools/maze_log.py answers with "dump"
    if (waitForPc(START_DELAY_MS)) {       // the PC answered: stay still, no driving
      talkingToPc = true;
      return;
    }
    blinkLed(3, 150);
    bool calibrated = calibrateSensors();  // ends centred, with lastError = the real error
    delay(1000);
    if (!DEMO_FOREVER) clearLog();         // test 9: a new dry run = a new log
                                           // test 10: keep adding; maze_log.py clears after reading
    logCalibration();
    if (!calibrated) {
      while (true) blinkLed(1, 500);       // SLOW blinking = calibration failed: press RESET
    }
    startMazeRun(false);
    return;
  }

  if (TEST_MODE == 8) {
    pinMode(LED_PIN, OUTPUT);
    Serial.println("LOGGER READY");        // tools/junction_gui.py answers with "dump"
    if (waitForPc(START_DELAY_MS)) {       // the PC answered: stay still, no driving
      talkingToPc = true;
      return;
    }
    blinkLed(3, 150);                      // 3 blinks = "starting a run"
    calibrateSensors();                    // ends centred, with lastError = the real error
    delay(1000);
    lineLostSince = millis();
    runStartTime = millis();
    return;
  }

  Serial.println("Put the robot on the line now...");
  delay(START_DELAY_MS);

  if (TEST_MODE == 2) {
    calibrateSensors();
    printCalibrationReport();
    Serial.println("Now slide the robot slowly sideways across the line.");
    Serial.println("PASS if pos runs smoothly 0 -> 4000 with no jumps.");
    delay(3000);
  } else if (TEST_MODE == 3) {
    runMotorTest();
  } else if (TEST_MODE == 4 || TEST_MODE == 5) {
    calibrateSensors();
    delay(1000);                           // short pause before driving off
    lineLostSince = millis();
  }
}

void loop() {
  if (TEST_MODE == 1)      showRawSensors();
  else if (TEST_MODE == 2) showLinePosition();
  else if (TEST_MODE == 4) lineFollowTestStep();
  else if (TEST_MODE == 5) turnTestStep();
  else if (TEST_MODE == 6) tunerTestStep();
  else if (TEST_MODE == 7) junctionTestStep();
  else if (TEST_MODE == 8) loggedRunStep();
  else if (TEST_MODE == 9 || TEST_MODE == 10) mazeStep();
  // TEST_MODE 3 runs once in setup(), nothing to repeat.
}
