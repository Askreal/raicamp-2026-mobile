/* 3D build-step player for the maze robot.
* Loads robot.json (part manifest) + robot.b64.txt (base64 of: int16 positions in 0.01 mm, uint16/uint32 indices)
 * exported from Line_maze_final_v2.step (2026-12-14 CAD) by tools/export_step.py (names mapped to the ones used below).
 * CAD frame: Y up, +Z = robot front, +X = robot LEFT (seen from behind). Floor at y = 41.1 mm.
 */
(function () {
  'use strict';

  // ---------- Build steps: which CAD parts appear, where they fly in from, camera ----------
  // add:  parts introduced (highlighted) in this step, with the offset they fly in from (mm)
  // base: parts introduced without highlight
  // pose: offsets parts hold during this step (e.g. top plate held above the robot)
  var LIFT = [0, 70, 0];
  var STEPS = [
    { cam: 'iso' },                                                            // 0 overview
    { base: ['Component8'], add: [['Component11', [0, 50, 0]], ['LEFT_MOTOR', [-40, 40, 0]], ['RIGHT_MOTOR', [40, 40, 0]]], cam: 'iso' },
    { add: [['Component13', [0, -35, 0]], ['M3 Dome Nut', [0, -55, 0]]], cam: 'below' },
    { add: [['Spacing stick', [0, -30, 0]]], cam: 'below' },                   // 3 spacing stick under the front edge, held by the sensor bolts
    { add: [['Sensor:', [0, -30, 25]]], cam: 'sensors', labels: true },
    { add: [['Component12', [0, 50, 0]], ['L298N Driver', [0, 80, 0]]], cam: 'front' },
    { add: [['Component14', [0, 60, 0]]], cam: 'iso' },
    { add: [['Component9', [0, 0, -60]], ['BATTERY', [0, 0, -90]], ['POWER SWITCH', [0, 0, -90]]], cam: 'rear' },
    { add: [['Component10', [0, 130, 0]], ['arduino uno', [0, 160, 0]]], pose: { 'Component10': LIFT, 'arduino uno': LIFT, 'BOLT-uno': LIFT, 'NUT-uno': LIFT }, cam: 'above' },
    { add: [['Sensor Shield', [0, 120, 0]]], pose: { 'Component10': LIFT, 'arduino uno': LIFT, 'Sensor Shield': LIFT, 'BOLT-uno': LIFT, 'NUT-uno': LIFT }, cam: 'above' },
    { add: [['Button Module', [0, 60, 0]], ['Lock_button', [0, 60, 0]]], pose: { 'Component10': LIFT, 'arduino uno': LIFT, 'Sensor Shield': LIFT, 'Button Module': LIFT, 'Lock_button': LIFT, 'BOLT-uno': LIFT, 'NUT-uno': LIFT }, hl: ['Button Module', 'Lock_button'], cam: 'above' },
    { hl: ['Component10', 'arduino uno', 'Sensor Shield'], cam: 'top' },
    { add: [['LEFT_WHEEL', [-60, 0, 0]], ['RIGHT_WHEEL', [60, 0, 0]]], cam: 'side' }
  ];
  // Camera presets in robot-centred coordinates (origin = floor under the robot's middle)
  var CAMS = {
    iso:   { pos: [175, 150, -205], target: [0, 32, 5] },
    below: { pos: [160, -150, -150], target: [0, 10, 5] },
    front: { pos: [110, 70, 230], target: [0, 25, 45] },
    sensors: { pos: [30, 250, -95], target: [0, 4, 78] },   // from behind + above, so S5 shows on the left, S1 on the right
    rear:  { pos: [-90, 120, -235], target: [0, 30, -40] },
    above: { pos: [150, 260, -170], target: [0, 70, 0] },
    side:  { pos: [270, 85, -60], target: [0, 30, 0] },
    top:   { pos: [150, 210, -190], target: [0, 45, 0] }
  };
  // Display colours (sRGB) chosen to match the real printed robot; null = keep the CAD colour
  var COLORS = [
    ['Component8', '#4F9580'], ['Component11', '#4F9580'], ['Component9', '#4F9580'], ['Component14', '#3F8370'],
    ['Component10', '#6C757B'], ['Component12', '#6C757B'], ['Component13', '#575E63'], ['Spacing stick', '#6C757B'],
    ['M3 Dome Nut', '#8E959C'], ['Sensor Shield', '#173A86'], ['BATTERY', '#2F383F'],
    ['LEFT_MOTOR', '#C28A00'], ['RIGHT_MOTOR', '#C28A00'], ['LEFT_WHEEL_HUB', '#B88200'], ['RIGHT_WHEEL_HUB', '#B88200'],
    ['BOLT', '#3E4449'], ['NUT', '#5A6066']
  ];

  // ---------- Bolts and nuts (not in the CAD; placed on the real M3 holes found in it) ----------
  // a: axis, at: the other two coordinates [for x: y,z | y: x,z | z: x,y], head: axis coord of the head's
  // underside, dir: direction the shaft points from the head (+1/-1), len: bolt length, nut: axis coord of the nut face
  var BOLTS = [
    { g: 'motor',  step: 1, a: 'x', at: [[64.92, 1.77], [82.42, 1.77]], head: -37.4, dir: 1, len: 30, nut: -12.6 },
    { g: 'motor',  step: 1, a: 'x', at: [[64.92, 1.77], [82.42, 1.77]], head: 60.0, dir: -1, len: 30, nut: 35.2 },
    { g: 'holder', step: 1, a: 'y', at: [[-7.58, -10.23], [30.2, -10.23], [-7.58, 13.77], [30.2, 13.77]], head: 54.42, dir: 1, len: 15, nut: 62.42 },
    { g: 'skid',   step: 2, a: 'y', at: [[-30, -48.83], [52.62, -48.83], [-42.38, 81.17], [65, 81.17]], head: 57.42, dir: -1, len: 12, nut: null },
    { g: 'sensor', step: 3, nutStep: 4, a: 'y', at: [[31.31, 71.6], [21.31, 71.6], [11.31, 71.6], [1.31, 71.6], [-8.69, 71.6]], head: 57.42, dir: -1, len: 12, nut: 50.42 },
    { g: 'drvbase', step: 5, a: 'y', at: [[-5.73, 30.89], [30.97, 30.89]], head: 54.42, dir: 1, len: 12, nut: 60.42 },
    { g: 'drv',    step: 5, a: 'z', at: [[-5.73, 65.82], [30.97, 65.82]], head: 40.57, dir: -1, len: 12, nut: 36.37 },
    { g: 'tower',  step: 6, a: 'y', at: [[-31.88, -41.06], [54.5, -41.06], [-31.88, 42.61], [54.5, 42.61]], head: 54.42, dir: 1, len: 12, nut: null },
    { g: 'cradle', step: 7, a: 'y', at: [[-10.69, -44.83], [33.31, -44.83]], head: 54.42, dir: 1, len: 12, nut: 58.92 },
    { g: 'uno',    step: 8, a: 'y', at: [[-12.84, -19.86], [20.18, 32.21], [35.42, -18.59], [-7.76, 32.21]], head: 89.62, dir: -1, len: 12, nut: 84.92 },
    { g: 'top',    step: 11, a: 'y', at: [[-31.88, -41.06], [-31.88, 42.61], [54.5, 42.61]], head: 87.92, dir: -1, len: 12, nut: null },
    // rear-left tower: this screw also holds the logic switch bracket ('Lock_button', 5.6 mm thick), so its head sits on the bracket top
    { g: 'topsw',  step: 11, a: 'y', at: [[54.5, -41.06]], head: 93.52, dir: -1, len: 12, nut: null }
  ];

  var root = document.getElementById('viewer');
  if (!root) return;
  var canvasBox = root.querySelector('.v-canvas');
  var status = root.querySelector('.v-status');

  function setStatus(msg) { status.textContent = msg; status.hidden = !msg; }

  if (!window.THREE) { setStatus('The 3D viewer could not load. Check your internet connection and reload the page.'); return; }
  var T = window.THREE;

  // ---------- Scene ----------
  var renderer;
  try {
    renderer = new T.WebGLRenderer({ antialias: true, alpha: true });
  } catch (e) {
    setStatus('This device cannot show 3D. Use a laptop or ask a staff member to show you.');
    return;
  }
  renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
  renderer.outputEncoding = T.sRGBEncoding;
  canvasBox.appendChild(renderer.domElement);

  var scene = new T.Scene();
  var camera = new T.PerspectiveCamera(30, 1, 5, 3000);
  var controls = new T.OrbitControls(camera, renderer.domElement);
  controls.enableDamping = true;
  controls.dampingFactor = 0.12;
  controls.enablePan = false;
  controls.minDistance = 120;
  controls.maxDistance = 700;

  scene.add(new T.HemisphereLight(0xffffff, 0x8899aa, 0.75));
  var sun = new T.DirectionalLight(0xffffff, 0.75); sun.position.set(120, 260, -160); scene.add(sun);
  var fill = new T.DirectionalLight(0xffffff, 0.35); fill.position.set(-150, 80, 200); scene.add(fill);

  var floorMat = new T.MeshBasicMaterial({ color: 0xffffff, transparent: true, opacity: 0.55 });
  var floor = new T.Mesh(new T.CircleGeometry(170, 64), floorMat);
  floor.rotation.x = -Math.PI / 2; floor.position.y = -0.3;
  scene.add(floor);

  var robot = new T.Group();
  robot.position.set(-11.3, -41.1, -22);    // centre the CAD model on the origin
  scene.add(robot);

  function cssVar(name) { return getComputedStyle(document.documentElement).getPropertyValue(name).trim(); }
  var accent = new T.Color();
  function readTheme() {
    floorMat.color.set(cssVar('--floor') || '#ffffff');
    accent.set(cssVar('--hl') || '#1F6FEB');
    parts.forEach(function (p) { if (p.hl) setHighlight(p, true); });
    labelSprites.concat([frontSprite, switchSprite]).forEach(function (s) { if (s) s.material.map = makeLabelTexture(s.userData.text); });
  }

  // ---------- Labels (sprites) ----------
  var LABEL_FONT = '600 56px "IBM Plex Mono", monospace';
  function labelWidth(text) {
    // canvas width for a tag: 256 px for short tags (S1, FRONT), wider for long ones (LOGIC SWITCH)
    var g = document.createElement('canvas').getContext('2d'); g.font = LABEL_FONT;
    return Math.max(256, Math.ceil(g.measureText(text).width) + 72);
  }
  function makeLabelTexture(text) {
    var W = labelWidth(text);
    var c = document.createElement('canvas'); c.width = W; c.height = 112;
    var g = c.getContext('2d');
    g.fillStyle = cssVar('--surface') || '#fff';
    g.strokeStyle = cssVar('--hl') || '#1F6FEB'; g.lineWidth = 8;
    var r = 26, R = W - 6; g.beginPath();
    g.moveTo(r, 6); g.arcTo(R, 6, R, 106, r); g.arcTo(R, 106, 6, 106, r); g.arcTo(6, 106, 6, 6, r); g.arcTo(6, 6, R, 6, r);
    g.closePath(); g.fill(); g.stroke();
    g.fillStyle = cssVar('--ink') || '#111';
    g.font = LABEL_FONT; g.textAlign = 'center'; g.textBaseline = 'middle';
    g.fillText(text, W / 2, 60);
    var tex = new T.CanvasTexture(c); tex.encoding = T.sRGBEncoding; return tex;
  }
  function makeLabel(text, pos, scale) {
    var s = new T.Sprite(new T.SpriteMaterial({ map: makeLabelTexture(text), depthTest: false, transparent: true, sizeAttenuation: false }));
    s.userData.text = text; s.position.set(pos[0], pos[1], pos[2]); s.scale.set(scale * 2.3 * labelWidth(text) / 256, scale, 1); s.renderOrder = 10;
    scene.add(s); return s;
  }
  var frontSprite = makeLabel('FRONT', [0, 4, 118], 0.06);
  // Sensor centres (world x 29.3 ... -6.7) -> robot coords; +X = robot left = S5, so tag i is S(5 - i)
  var leaders = [];
  var labelSprites = [0, 1, 2, 3, 4].map(function (i) {
    var at = [48 - 24 * i, 0, i % 2 ? 140 : 116];
    var s = makeLabel('S' + (5 - i), at, 0.042);
    s.visible = false;
    // thin leader line from the tag down to its sensor (sensor centres at x = 20 - 10i, 10 mm pitch)
    var g = new T.BufferGeometry().setFromPoints([new T.Vector3(20 - 10 * i, 4, 74.4), new T.Vector3(at[0], 0, at[2] - 6)]);
    var l = new T.Line(g, new T.LineBasicMaterial({ color: 0x1F6FEB, depthTest: false, transparent: true }));
    l.renderOrder = 9; l.visible = false; scene.add(l); leaders.push(l);
    return s;
  });
  // Logic (start) switch tag. The CAD 'Button Module' top centre is at CAD (49.3, 99.4, -26.5) = scene (38, 58.3, -48.5).
  // The tag sits out to the robot's left (+X) and rear (-Z); both follow the module when it is lifted with the top plate.
  var SWITCH_TOP = [38, 58.3, -48.5], SWITCH_TAG = [66, 70, -66];
  var switchSprite = makeLabel('LOGIC SWITCH', SWITCH_TAG, 0.045);
  switchSprite.visible = false;
  var switchLeader = new T.Line(new T.BufferGeometry().setFromPoints([new T.Vector3().fromArray(SWITCH_TOP), new T.Vector3(SWITCH_TAG[0], SWITCH_TAG[1] - 4, SWITCH_TAG[2])]),
    new T.LineBasicMaterial({ color: 0x1F6FEB, depthTest: false, transparent: true }));
  switchLeader.renderOrder = 9; switchLeader.visible = false; scene.add(switchLeader);

  // ---------- Parts ----------
  var parts = [];   // {name, group, mats:[], step, from, offset(Vector3), visible}
  function matchKey(name, key) { return name.indexOf(key) === 0; }
  function colorFor(name) {
    for (var i = 0; i < COLORS.length; i++) if (matchKey(name, COLORS[i][0])) return COLORS[i][1];
    return null;
  }
  function makeMaterial(name, cadColor) {
    var c = colorFor(name), col = new T.Color();
    if (c) col.set(c).convertSRGBToLinear();
    else if (cadColor) col.setRGB(cadColor[0], cadColor[1], cadColor[2]);   // STEP colours are linear
    else col.set('#8a8f94').convertSRGBToLinear();
    var metal = matchKey(name, 'M3 Dome Nut') ? 0.6 : 0.05;
    return new T.MeshStandardMaterial({ color: col, roughness: 0.55, metalness: metal, emissive: 0x000000 });
  }
  function addPart(name, meshes, preset) {
    var g = new T.Group(); g.visible = false;
    meshes.forEach(function (m) { g.add(m); });
    robot.add(g);
    var mats = [];
    g.traverse(function (o) { if (o.material && mats.indexOf(o.material) < 0) mats.push(o.material); });
    parts.push({ name: name, group: g, mats: mats, offset: new T.Vector3(), hl: false, preset: preset || null });
  }
  function batteryMesh() {
    // Not in the CAD: a 2S 550 mAh LiPo standing on edge in the rear cradle
    var geo = new T.BoxGeometry(48, 23, 13);
    var m = new T.Mesh(geo, makeMaterial('BATTERY'));
    m.position.set(11.5, 73.2, -44.5);
    return m;
  }
  function switchMeshes() {
    // Not in the CAD: a simple SPST rocker switch spliced into the battery + lead, behind the battery
    var body = new T.Mesh(new T.BoxGeometry(12, 5, 8), new T.MeshStandardMaterial({ color: 0x2A2D31, roughness: 0.6 }));
    body.position.set(46, 59.9, -44.5);   // lies flat on the base plate (top at y 57.4)
    var rocker = new T.Mesh(new T.BoxGeometry(8, 1.5, 5), new T.MeshStandardMaterial({ color: 0xC62828, roughness: 0.4 }));
    rocker.position.set(46, 62.6, -44.5); rocker.rotation.z = 0.2;   // rocker lying on top, tipped slightly: switch ON
    var metal = new T.MeshStandardMaterial({ color: 0xB8BEC4, metalness: 0.6, roughness: 0.3 });
    var t1 = new T.Mesh(new T.BoxGeometry(3, 3, 3), metal); t1.position.set(39.5, 59.9, -44.5);   // + lead side
    var t2 = new T.Mesh(new T.BoxGeometry(3, 3, 3), metal); t2.position.set(52.5, 59.9, -44.5);   // to 12V side
    return [body, rocker, t1, t2];
  }
  var AX = { x: new T.Vector3(1, 0, 0), y: new T.Vector3(0, 1, 0), z: new T.Vector3(0, 0, 1) };
  function axisPoint(b, at, t) {
    var v = new T.Vector3();
    if (b.a === 'x') v.set(t, at[0], at[1]); else if (b.a === 'y') v.set(at[0], t, at[1]); else v.set(at[0], at[1], t);
    return v;
  }
  var boltGeo = (function () {
    // M3 pan-head bolt along +Y: head from -2 to 0, shaft from 0 to 1 (scaled to length per bolt)
    var head = new T.CylinderGeometry(2.75, 2.75, 2, 20); head.translate(0, -1, 0);
    return head;
  })();
  var nutGeo = new T.CylinderGeometry(3.2, 3.2, 2.4, 6); nutGeo.translate(0, 1.2, 0);
  var guideLines = [];   // {step, line}
  function buildBolts() {
    var mBolt = function () { return makeMaterial('BOLT'); }, mNut = function () { return makeMaterial('NUT'); };
    BOLTS.forEach(function (b) {
      var dirV = AX[b.a].clone().multiplyScalar(b.dir);
      var q = new T.Quaternion().setFromUnitVectors(new T.Vector3(0, 1, 0), dirV);
      b.at.forEach(function (at, i) {
        var headPt = axisPoint(b, at, b.head);
        var bolt = new T.Group();
        var head = new T.Mesh(boltGeo, mBolt());
        var shaftGeo = new T.CylinderGeometry(1.45, 1.45, b.len, 12); shaftGeo.translate(0, b.len / 2, 0);
        var shaft = new T.Mesh(shaftGeo, head.material);
        bolt.add(head); bolt.add(shaft);
        bolt.quaternion.copy(q); bolt.position.copy(headPt);
        addPart('BOLT-' + b.g + '-' + i, [bolt], { step: b.step, from: dirV.clone().multiplyScalar(-38).toArray(), delay: 600 });
        if (b.nut !== null) {
          var nut = new T.Mesh(nutGeo, mNut());
          nut.quaternion.copy(q); nut.position.copy(axisPoint(b, at, b.nut));
          addPart('NUT-' + b.g + '-' + i, [nut], { step: b.nutStep || b.step, from: dirV.clone().multiplyScalar(30).toArray(), delay: 900 });
        }
        // dashed guide line: from where the bolt starts, through the hole, to where the nut comes from
        var start = headPt.clone().addScaledVector(dirV, -44);
        var end = headPt.clone().addScaledVector(dirV, b.len + (b.nut !== null ? 34 : 6));
        var g = new T.BufferGeometry().setFromPoints([start, end]);
        var line = new T.Line(g, new T.LineDashedMaterial({ color: 0xff8a00, dashSize: 2.2, gapSize: 1.6, depthTest: false, transparent: true, opacity: 0.95 }));
        line.computeLineDistances(); line.renderOrder = 8; line.visible = false;
        robot.add(line);
        guideLines.push({ step: b.step, step2: b.nutStep || b.step, g: b.g, line: line });
      });
    });
  }


  // The CAD gives the Sensor Shield one colour. Paint it by height so headers read like the real board:
  // gold pin tips, black plastic housings, blue screw terminal, blue PCB.
  function shieldColors(pos) {
    var n = pos.length / 3, col = new Float32Array(pos.length);
    var gold = new T.Color('#D9B44A').convertSRGBToLinear(), black = new T.Color('#1E2124').convertSRGBToLinear(),
        term = new T.Color('#2F6BE0').convertSRGBToLinear(), pcb = new T.Color('#173A86').convertSRGBToLinear(), silver = new T.Color('#C8CDD2').convertSRGBToLinear();
    for (var i = 0; i < n; i++) {
      var x = pos[i * 3], y = pos[i * 3 + 1], z = pos[i * 3 + 2], c = pcb;
      var inTerminal = x < -8 && x > -17.5 && z < -12.5 && z > -18.6;
      if (inTerminal) c = y > 108.2 ? silver : (y > 102.6 ? term : pcb);
      else if (y >= 109 && y <= 109.85) c = gold;     // pin tips
      else if (y > 102.6) c = black;                  // housings (top 103.7) and box headers (110.3+)
      col[i * 3] = c.r; col[i * 3 + 1] = c.g; col[i * 3 + 2] = c.b;
    }
    return col;
  }

  function setHighlight(p, on) {
    p.hl = on;
    p.mats.forEach(function (m) {
      m.emissive.copy(on ? accent : new T.Color(0x000000));
      m.emissiveIntensity = on ? 0.3 : 1;
    });
  }

  // ---------- Step logic ----------
  function stepOf(name) {
    for (var s = 1; s < STEPS.length; s++) {
      var st = STEPS[s];
      var keys = (st.base || []).map(function (k) { return [k, null]; }).concat(st.add || []);
      for (var i = 0; i < keys.length; i++) if (matchKey(name, keys[i][0])) return { step: s, from: keys[i][1] };
    }
    return { step: 1, from: null };
  }
  function poseFor(st, name) {
    if (!st.pose) return [0, 0, 0];
    for (var k in st.pose) if (matchKey(name, k)) return st.pose[k];
    return [0, 0, 0];
  }

  var current = -1, anim = null, camAnim = null;
  function goTo(s, instant) {
    var st = STEPS[s];
    var prev = current; current = s;
    var hlKeys = (st.hl || []).concat((st.add || []).map(function (a) { return a[0]; }));
    var tweens = [];
    parts.forEach(function (p) {
      var visible = s === 0 || p.step <= s;
      var target = new T.Vector3().fromArray(s === 0 ? [0, 0, 0] : poseFor(st, p.name));
      var start;
      if (!visible) { p.group.visible = false; p.offset.copy(target); }
      else {
        var appearing = !p.group.visible;
        if (appearing && p.step === s && p.from && !instant) start = target.clone().add(new T.Vector3().fromArray(p.from));
        else start = p.offset.clone();
        p.group.visible = true;
        tweens.push({ p: p, a: start, b: target, delay: (appearing && p.step === s && !instant) ? (p.delay || 0) : 0 });
      }
      setHighlight(p, s > 0 && (hlKeys.some(function (k) { return matchKey(p.name, k); }) || (p.preset && p.step === s)));
    });
    labelSprites.concat(leaders).forEach(function (l) { l.visible = !!st.labels; });
    guideLines.forEach(function (gl) {
      gl.line.visible = s > 0 && (gl.step === s || gl.step2 === s);
      var lifted = poseFor(st, 'BOLT-' + gl.g);
      gl.line.position.fromArray(lifted);
    });
    frontSprite.visible = !st.labels;
    leaders.forEach(function (l) { l.material.color.copy(accent); });
    // logic switch tag: in the step that fits the switch and the next one (closing the robot); lifted with the module
    var swStep = stepOf('Button Module').step, swShow = s === swStep || s === swStep + 1;
    var swLift = new T.Vector3().fromArray(poseFor(st, 'Button Module'));
    switchSprite.visible = switchLeader.visible = swShow;
    switchSprite.position.fromArray(SWITCH_TAG).add(swLift); switchLeader.position.copy(swLift);
    switchLeader.material.color.copy(accent);
    anim = { t0: performance.now(), dur: instant ? 0 : 900, tweens: tweens };
    var c = CAMS[st.cam];
    if (prev !== s && c) {
      camAnim = {
        t0: performance.now(), dur: instant ? 0 : 1000,
        p0: camera.position.clone(), p1: new T.Vector3().fromArray(c.pos),
        q0: controls.target.clone(), q1: new T.Vector3().fromArray(c.target)
      };
    }
    autoSpin = s === 0;
    wake();
  }
  function ease(t) { return 1 - Math.pow(1 - t, 3); }

  // ---------- Render loop (sleeps when idle or off-screen) ----------
  var running = false, onScreen = true, autoSpin = true, lastInteract = 0;
  function wake() { if (!running && onScreen) { running = true; requestAnimationFrame(frame); } }
  function frame(now) {
    var busy = false;
    if (anim) {
      var allDone = true;
      anim.tweens.forEach(function (tw) {
        var t = anim.dur ? Math.max(0, Math.min(1, (now - anim.t0 - tw.delay) / anim.dur)) : 1;
        if (t < 1) allDone = false;
        tw.p.offset.lerpVectors(tw.a, tw.b, ease(t)); tw.p.group.position.copy(tw.p.offset);
      });
      if (allDone) anim = null; else busy = true;
    }
    if (camAnim) {
      var u = camAnim.dur ? Math.min(1, (now - camAnim.t0) / camAnim.dur) : 1, f = ease(u);
      camera.position.lerpVectors(camAnim.p0, camAnim.p1, f);
      controls.target.lerpVectors(camAnim.q0, camAnim.q1, f);
      if (u >= 1) camAnim = null; else busy = true;
    }
    if (autoSpin && !camAnim && !reduceMotion && now - lastInteract > 2500) {
      var off = camera.position.clone().sub(controls.target);
      off.applyAxisAngle(new T.Vector3(0, 1, 0), 0.0035);
      camera.position.copy(controls.target).add(off);
      busy = true;
    }
    if (controls.update()) busy = true;
    renderer.render(scene, camera);
    if ((busy || dragging) && onScreen) requestAnimationFrame(frame); else running = false;
  }
  var reduceMotion = window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  var dragging = false;
  controls.addEventListener('start', function () { dragging = true; lastInteract = performance.now(); autoSpin = false; wake(); });
  controls.addEventListener('end', function () { dragging = false; lastInteract = performance.now(); wake(); });
  controls.addEventListener('change', wake);

  function resize() {
    var w = canvasBox.clientWidth, h = canvasBox.clientHeight;
    if (!w || !h) return;
    renderer.setSize(w, h, false);
    camera.aspect = w / h;
    camera.fov = w / h < 1 ? 42 : 30;
    camera.updateProjectionMatrix();
    wake();
  }
  if (window.ResizeObserver) new ResizeObserver(resize).observe(canvasBox); else window.addEventListener('resize', resize);
  if (window.IntersectionObserver) new IntersectionObserver(function (es) { onScreen = es[0].isIntersecting; wake(); }).observe(canvasBox);
  if (window.matchMedia) {
    var mq = window.matchMedia('(prefers-color-scheme: dark)');
    if (mq.addEventListener) mq.addEventListener('change', function () { readTheme(); wake(); });
  }
  new MutationObserver(function () { readTheme(); wake(); }).observe(document.documentElement, { attributes: true, attributeFilter: ['data-theme'] });

  // ---------- Load model ----------
  setStatus('Loading 3D model...');
  Promise.all([
    fetch('robot.json').then(function (r) { if (!r.ok) throw new Error('manifest'); return r.json(); }),
    fetch('robot.b64.txt').then(function (r) { if (!r.ok) throw new Error('mesh'); return r.text(); }).then(function (txt) {
      // the mesh ships as base64 text because artifact hosting serves no raw binary files
      var bin = atob(txt.trim()), out = new Uint8Array(bin.length);
      for (var i = 0; i < bin.length; i++) out[i] = bin.charCodeAt(i);
      return out.buffer;
    })
  ]).then(function (res) {
    var man = res[0], buf = res[1];
    man.parts.forEach(function (pd) {
      var meshes = pd.prims.map(function (pr) {
        var q = new Int16Array(buf, pr.vOff, pr.vCount * 3), pos = new Float32Array(q.length);
        for (var i = 0; i < q.length; i++) pos[i] = q[i] * 0.01;
        var idx = pr.i32 ? new Uint32Array(buf, pr.iOff, pr.iCount) : new Uint16Array(buf, pr.iOff, pr.iCount);
        var geo = new T.BufferGeometry();
        geo.setAttribute('position', new T.BufferAttribute(pos, 3));
        geo.setIndex(new T.BufferAttribute(idx.slice(), 1));
        geo.computeVertexNormals();
        var mat = makeMaterial(pd.name, pr.color);
        if (pd.name.indexOf('Sensor Shield') === 0) {
          geo.setAttribute('color', new T.BufferAttribute(shieldColors(pos), 3));
          mat.vertexColors = true; mat.color.set(0xffffff);
        }
        return new T.Mesh(geo, mat);
      });
      addPart(pd.name, meshes);
    });
    addPart('BATTERY', [batteryMesh()]);
    addPart('POWER SWITCH', switchMeshes());
    // share the CAD parts (no bolts) with the wiring viewer before anything moves
    window.robotModel = parts.map(function (p) { return { name: p.name, group: p.group }; });
    window.dispatchEvent(new Event('robotmodel'));
    buildBolts();
    parts.forEach(function (p) {
      if (p.preset) { p.step = p.preset.step; p.from = p.preset.from; p.delay = p.preset.delay; return; }
      var s = stepOf(p.name); p.step = s.step; p.from = s.from; p.delay = 0;
    });
    setStatus('');
    readTheme();
    resize();
    goTo(window.__viewerStep || 0, true);
    var c = CAMS.iso; camera.position.fromArray(c.pos); controls.target.fromArray(c.target);
    wake();
  }).catch(function () {
    setStatus('The 3D model did not load. Reload the page, or use the written steps below.');
  });

  // Public hook for the step player UI
  window.robotViewer = {
    goTo: function (s) { window.__viewerStep = s; if (parts.length) goTo(s, false); },
    resetView: function () {
      var c = CAMS[STEPS[current] ? STEPS[current].cam : 'iso'];
      camAnim = { t0: performance.now(), dur: 700, p0: camera.position.clone(), p1: new T.Vector3().fromArray(c.pos), q0: controls.target.clone(), q1: new T.Vector3().fromArray(c.target) };
      wake();
    }
  };
})();
