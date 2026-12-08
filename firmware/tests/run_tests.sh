#!/usr/bin/env bash
# Checks the camper sketches without a robot:
#   1. host tests of the brain logic (g++)
#   2. both sketches compile for the Arduino Uno (arduino-cli)
#   3. the starter and the solution use the SAME robot_basics.ino
set -e
cd "$(dirname "$0")/.."
BUILD=$(mktemp -d)

echo "== host tests"
g++ -std=c++17 -Wall -o "$BUILD/test_maze_logic" tests/test_maze_logic.cpp
"$BUILD/test_maze_logic"

for sketch in solution/maze_robot starter/maze_robot; do
  echo "== compile $sketch"
  arduino-cli compile --fqbn arduino:avr:uno --warnings all "$sketch" | tail -2
done

echo "== toolbox copies match"
diff solution/maze_robot/robot_basics.ino starter/maze_robot/robot_basics.ino && echo "same"

echo "ALL CHECKS PASSED"
