// Fake Arduino + fake robot_basics, so maze_robot.ino (the camper brain)
// can be compiled and tested on the PC with g++. Only the pure logic
// (chooseTurn, addToPath, shortenPath ...) is tested; driving is not.
#pragma once
#include <cstdio>
#include <cstdlib>

// ---- Arduino bits the brain uses ----
struct FakeSerial {
  void begin(long) {}
  void print(const char* s) { std::printf("%s", s); }
  void print(char c) { std::printf("%c", c); }
  void print(int n) { std::printf("%d", n); }
  void println(const char* s = "") { std::printf("%s\n", s); }
  void println(char c) { std::printf("%c\n", c); }
  void println(int n) { std::printf("%d\n", n); }
};
static FakeSerial Serial;

// ---- robot_basics functions (do nothing, or return what a test sets) ----
static bool fakeLeft = false, fakeRight = false, fakeMiddle = false;
static bool fakeLineVisible = true, fakeStraight = true, fakeFinish = false, fakeLost = false;
static char lastTurnDone = '?';

inline void setupRobot() {}
inline void calibrateSensors() {}
inline void readSensors() {}
inline bool middleSensorSeesBlack() { return fakeMiddle; }
inline bool leftBranchSeen() { return fakeLeft; }
inline bool rightBranchSeen() { return fakeRight; }
inline void waitForReset() {}
inline bool leftSensorSeesBlack() { return fakeLeft; }
inline bool rightSensorSeesBlack() { return fakeRight; }
inline bool middleSeesLine() { return fakeMiddle; }
inline bool allSensorsBlack() { return fakeLeft && fakeMiddle && fakeRight; }
inline bool lineIsVisible() { return fakeLineVisible; }
inline bool drivingStraight() { return fakeStraight; }
inline void setMotors(int, int) {}
inline void stopMotors() {}
inline void followLineStep() {}
inline void driveToAxle() {}
inline bool sawFinishBar() { return fakeFinish; }
inline void doTurn(char turn) { lastTurnDone = turn; }
inline void waitForStart() {}
inline bool robotIsLost() { return fakeLost; }
inline void saveToMemory(char, char[], int) {}
inline void printMemory() {}

// ---- The brain's own functions ----
// The Arduino IDE writes these declarations automatically; g++ needs them by hand.
bool isAtJunction();
bool isAtDeadEnd();
void lookAtJunction();
void printJunction();
char chooseTurn();
void addToPath(char turn);
void shortenPath();
int turnAngle(char turn);
char angleToTurn(int angle);
void endRun(char reason);
