# RAI CAMP 2026 — Mobile Workshop (Line-Maze Robot)

Workspace for planning and building the **mobile workshop** at RAI CAMP 2026 (camp: **18–20 Dec 2026**; all prep done before then). The user runs the workshop. Campers build a line-tracking robot that solves a line maze with the **LSRB** (left-hand-rule) algorithm.

## People

- **Head (the user)**: owns the plan, assigns tasks.
- **2nd-years (managers, ~3–5)**: lead sessions, own a work area each.
- **1st-years (workers, ~8–12)**: do prep tasks assigned by the head/managers. A task for a 1st-year is concrete and has an owner, a deadline and a done-check.
- **Campers**: ~150 students with **zero** coding or electronics background, in teams of 3–4 (~40–50 teams in total).
- On Day 2, every camp staff member helps out, not only the mobile team.

## Workshop structure

**Day 1: build + theory.** Repeats for **5 rotations of ~30 students** (~8–10 teams each). The slot is 1.5 h, but plan for **~1 h** of real time once walking and delays are taken out.
- Teams assemble the robot from loose parts. Any step too hard for a beginner in that time gets pre-built by staff.
- Theory: reading the IR sensors, driving the motors, and PID at an intuition-only level (the PID code is provided, not derived).
- Teams keep their own robot for Day 2.

**Day 2: logic + competition.** ~3 h, **all 150 students in one session**.
- Step-by-step guided coding: junction detection (how the robot knows it is at a crossroads, T, corner or dead end), LSRB decisions, and path simplification.
- Competition on **2–4 copies** of the maze. Each team gets a **dry run** (explore with LSRB and record the path), then the path is simplified, then a **timed fast run** on the shortest path.

## Hardware

Final bill of materials: the `new_version_components` tab of the budget sheet (Google Sheet `1vqlLZcWivc-6dwiyFq5QRTT5seQB0CuGISK4M3yjIGE`). The other tabs are older drafts. No HC-05, no IMU.

- Arduino **Uno** + **Sensor Shield V5**, **L298N** driver, 2 TT gear motors (differential drive), 5 single Artron line sensors (3-wire: black G, red V, yellow S).
- **LiPo 2S 550 mAh**, with a second one per robot as a charging spare. The KCD1 switch is spliced into the battery lead.
- Chassis is two printed plates. The mint bottom plate holds the motor holder + motors, the L298N on its holder, 5 sensors bolted under the front edge with a 2 mm printed **spacing stick** between plate and sensors (`build_guide/spacing_stick.3mf`; added to the viewer meshes by `build_guide/tools/add_3mf_part.py`, re-run it after re-exporting the CAD), dome-nut skids on spacers and the battery cradle. The grey top plate sits on 4 towers (~27.5 mm in CAD) and holds the Uno, with USB facing the rear.
- Hardware per robot, from the CAD's M3 holes: 4 × M3 30 (motors), 4 × M3 15 (skids), 27 × M3 12, 23 nuts, 4 dome nuts. The budget sheet's 25 × M3 12 is 2 short. The prototype photos show sensors on set screws in a slot; the CAD bolts them through holes, and the guide follows the CAD.
- The Sensor Shield's POWER and ANALOG IN headers are bare pads with no pins on top, so power goes into its blue **VCC/GND screw terminal**, and the **SEL** jumper must stay on.
- Staff pre-do: soldering the motor wires and splicing the switch. Campers do everything else.

**Pin map (final firmware, 2026-12-15)** (single source; the final firmware in `firmware/final_version/` uses it):
- Sensors S1 (**right**) to S5 (**left**) → `A0`–`A4`. Seen from behind the robot the order is S5 S4 S3 S2 S1. Changed on 2026-11-29 to match how the prototype was wired. In the final firmware the array is `{A4, A3, A2, A1, A0}`, so index 0 = S5 (left) and line position 0 = under S5 (left), 4000 = under S1 (right).
- L298N `ENA IN1 IN2 IN3 IN4 ENB` → `D5 D2 D3 D4 D7 D6`. ENA and ENB are PWM; their jumper caps get removed. The jumper order does not match the header order, so the wires cross.
- Left motor → OUT1/OUT2, right motor → OUT3/OUT4. "Forward" = IN1 HIGH/IN2 LOW (left) and IN3 HIGH/IN4 LOW (right). A wheel that runs backward gets its wires swapped; the code never changes.
- Power: LiPo + → switch → L298N `12V`, LiPo − → L298N `GND`. L298N `5V` (5V jumper on) → shield `VCC` screw terminal, and L298N `GND` → shield `GND` screw terminal. SEL jumper stays on.

Maze: **black line on a white board** (`maze_arena.png`). It holds 2 courses, each with a START and a FINISH: a grid maze with loops and dead ends, and a straight practice line with side branches.

## Code conventions

- Arduino C++ (Arduino IDE). Write code for beginners to read: plain names, short functions, a comment on every non-obvious line, no clever tricks.
- **Provided layer** (given to campers, already working): sensor reading/calibration, motor driving, PID line following.
- **Camper layer** (written step by step on Day 2): junction detection, LSRB turn choice, path recording + simplification, fast-run replay.
- Keep two versions of the camper layer: a **starter** skeleton with `TODO` steps and a full **solution** that staff use for debugging.
- Pin numbers and tuning constants live in one place at the top of the sketch, so staff can fix a robot quickly.

## Writing student material

- In **English**, written for complete beginners. Use pictures and analogies before formulas.
- Every activity fits its time slot and keeps the 1 h real Day-1 budget in mind. When a choice comes down to depth vs. time, cut depth.
- Plans and task lists carry dates counted back from 18 Dec 2026.

## Files

- `robot_design/Line_Maze_v2.*`: the **robot** CAD assembly, despite its name (~20–35 MB binaries). Its part names are generic (`Component8`…), so `robot_design/IMG_389*.jpg` (photos of the built prototype) is the better reference. Read the `.step` only with targeted `grep`, never in full.
- `maze_arena.png`: the competition maze. `IMG_20261129_191227.jpg` is the RG-2 practice board (looped, no finish bar).
- `firmware/prototype_test/prototype_test.ino`: the prototype test sketch, with `TEST_MODE` 1–10 (see `TEST_SHEET.md`). Its sensor, motor and PID code is the camper provided layer. `firmware/tools/*.py` are the PC tools; `robot_test.upload(mode, port)` compiles a temporary copy with that TEST_MODE. Results go in `firmware/test_logs/<robot>/`.
- `firmware/solution/maze_robot/` and `firmware/starter/maze_robot/`: the Day-2 camper sketch. `maze_robot.ino` (camper's brain: tuning constants + the 6 steps) + `robot_basics.ino` (toolbox from the prototype; identical in both folders). The camper tab can call toolbox functions but not read toolbox variables (the IDE generates declarations for functions only, and puts the main tab first). Check with `firmware/tests/run_tests.sh`. Design: `docs/superpowers/specs/2026-12-05-camper-software-design.md`; cheat sheets: `docs/cheatsheets/`.
- GitHub: public repo `Askreal/raicamp-2026-mobile` (made public 2026-12-08) (everything except `robot_design/`).
- `build_guide/index.html`: Day-1 camper page (kit, 3D build steps, wiring diagram, wiring test sketch), published at https://claude.ai/artifact/WvW6Tn5RyKZnNEKfEtLxJ6. Republish from this path to keep the URL. Its supporting files:
  - `viewer.js`: the three.js step player. The `STEPS` array maps each build step to CAD part-name prefixes, and holds where each part flies in from and the camera angle. `BOLTS` places bolts and nuts on the real holes, with orange guide lines.
  - `wiring.js`: the 3D wiring view. Its header comment lists every pin coordinate taken from the CAD. Table rows select wires through `window.selectWire`, and `#wire-<id>` / `#step-<n>` links open one wire or step.
  - `tools/find_bolt_holes.py` and `tools/find_pin_tips.py`: CAD analysis scripts that produced those coordinates.
  - `kit/*.png`: the kit-card pictures, rendered by `tools/render_icons.py` + `tools/render_icon.html` (serve `build_guide/` on port 8767). The battery, jumper wires, screws and nuts aren't in the CAD, so they are simple shapes built in `render_icon.html`.
  - The "map of all connections" SVG is generated: `python3 tools/make_schematic.py` rewrites it inside `index.html`. It draws wires on `schem/*.png`, which are top-view CAD renders (robot front to the right, robot left up) made by `tools/render_views.py` + `tools/render.html`. If the pictures are re-rendered, the `VIEWS` settings in both scripts must match.
  - `robot.json` + `robot.b64.txt`: the meshes. The mesh is base64 because artifacts don't serve binary files.
  - To regenerate after a CAD change, run `tools/export_step.py <step> <outdir>`. It needs `pip install cadquery-ocp numpy` in a venv. Then base64 its `robot.bin` into `robot.b64.txt`.
- CAD frame: Y up, floor at y = 41.1 mm, +Z = robot front, +X = robot **left**. The CAD's `RIGHT_MOTOR` is on the robot's left as seen from behind; the CAD part `Sensor:1` (+X, robot left) is S5, and the sensor at −X (robot right) is S1.
