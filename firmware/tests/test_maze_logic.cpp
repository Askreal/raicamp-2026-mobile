// Host tests for the camper brain (maze_robot.ino). Run with run_tests.sh.
#include <cstring>
#include "arduino_stub.h"
#include "../solution/maze_robot/maze_robot.ino"

static int failures = 0;

static void check(bool ok, const char* what) {
  if (!ok) {
    std::printf("FAIL: %s\n", what);
    failures++;
  }
}

// Clear the path, add the turns in `turns` one by one, return the result as text.
static const char* pathAfter(const char* turns) {
  static char text[128];
  pathLength = 0;
  for (int i = 0; turns[i] != '\0'; i++) addToPath(turns[i]);
  for (int i = 0; i < pathLength; i++) text[i] = path[i];
  text[pathLength] = '\0';
  return text;
}

static char choiceFor(bool left, bool straight, bool right) {
  canGoLeft = left;
  canGoStraight = straight;
  canGoRight = right;
  return chooseTurn();
}

int main() {
  // Left-hand rule: all 8 combinations of left / straight / right.
  check(choiceFor(false, false, false) == 'B', "dead end -> B");
  check(choiceFor(false, false, true)  == 'R', "right only -> R");
  check(choiceFor(false, true,  false) == 'S', "straight only -> S");
  check(choiceFor(false, true,  true)  == 'S', "straight + right -> S");
  check(choiceFor(true,  false, false) == 'L', "left only -> L");
  check(choiceFor(true,  false, true)  == 'L', "T -> L");
  check(choiceFor(true,  true,  false) == 'L', "left + straight -> L");
  check(choiceFor(true,  true,  true)  == 'L', "cross -> L");

  // Angles go there and back.
  const char all[] = "LSRB";
  for (int i = 0; i < 4; i++) {
    check(angleToTurn(turnAngle(all[i])) == all[i], "turnAngle / angleToTurn round trip");
  }

  // Shortening.
  check(std::strcmp(pathAfter("LBR"), "B") == 0, "L B R -> B");
  check(std::strcmp(pathAfter("SBL"), "R") == 0, "S B L -> R");
  check(std::strcmp(pathAfter("LBL"), "S") == 0, "L B L -> S");
  check(std::strcmp(pathAfter("RBL"), "B") == 0, "R B L -> B");
  check(std::strcmp(pathAfter("LBS"), "R") == 0, "L B S -> R");
  // Chain: L B L -> S, then S B L -> R
  check(std::strcmp(pathAfter("LBLBL"), "R") == 0, "L B L B L -> R (chain)");
  // Shortening only touches the end: S L B R -> S + (L B R = B) -> S B
  check(std::strcmp(pathAfter("SLBR"), "SB") == 0, "S L B R -> S B");
  check(std::strcmp(pathAfter("LSR"), "LSR") == 0, "no B: nothing changes");

  // A full path array never overflows.
  pathLength = 0;
  for (int i = 0; i < 150; i++) addToPath('L');
  check(pathLength <= MAX_PATH, "path never grows past MAX_PATH");

  if (failures == 0) std::printf("host tests: all passed\n");
  return failures == 0 ? 0 : 1;
}
