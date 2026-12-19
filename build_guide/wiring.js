/* 3D wiring view: the assembled robot with see-through plates, every wire drawn between the real pins
 * of the Sensor Shield V5 and the L298N from the CAD model. Reuses the meshes viewer.js loaded.
 * CAD frame: Y up, +Z = robot front, +X = robot LEFT. All pin coordinates below are CAD world mm.
 *
 * Pin positions come from the STEP file:
 *  - Shield digital G-V-S block: columns G x=20.71, V 17.96, S 15.21; rows (z) D0 27.9, D1 25.4, D2 23.0, D3 20.5, D4 15.6, D5 13.1, D6 10.6, D7 8.2, D8 3.2, D9 0.8, D10 -1.7, D11 -4.2
 *    (the CAD header has an empty spacer row every 5th position, at z 18.1 and 5.75: no pins there, so they are skipped)
 *  - Shield analog G-V-S block: columns G x=6.71, V 3.96, S 1.21; rows (z) A0 -5.9, A1 -3.4, A2 -1.0, A3 1.5, A4 4.0
 *  - Shield VCC/GND screw terminal: openings face the rear at z -18.6; VCC x -15.4, GND x -10.2; SEL jumper at x -5.8
 *  - L298N control row (pins face the front): ENA x 11.1, IN1 8.55, IN2 6.05, IN3 3.5, IN4 0.95, ENB -1.55
 *  - L298N power terminal (openings face up): 5V x 15, GND x 20, 12V x 25; OUT1/OUT2 at x 34.8, OUT3/OUT4 at x -9.5
 */
(function () {
  'use strict';
  var box = document.getElementById('wiring-viewer');
  if (!box) return;
  var canvasBox = box.querySelector('.v-canvas');
  var status = box.querySelector('.v-status');
  function setStatus(m) { status.textContent = m; status.hidden = !m; }
  if (!window.THREE) { setStatus('The 3D viewer could not load. Use the map below.'); return; }
  var T = window.THREE;

  var PIN_Y = 109.6, TIP_L = 48.6;
  var A_Z = [-5.9, -3.4, -1.0, 1.5, 4.0];
  var SENS_A = [4, 3, 2, 1, 0];   // sensor S1..S5 -> analog pin A4..A0 (S5 on A0, S1 on A4): firmware pins {A0..A4}, index 0 = left; same as make_schematic.py
  var D_Z = { 2: 23.0, 3: 20.5, 4: 15.6, 5: 13.1, 6: 10.6, 7: 8.2, 11: -4.2 };   // final firmware pins; counted on real pin rows from D0 at the front
  var L_X = { ENA: 11.1, IN1: 8.55, IN2: 6.05, IN3: 3.5, IN4: 0.95, ENB: -1.55 };
  var SENSOR_X = [-8.69, 1.31, 11.31, 21.31, 31.31];   // S1 (robot RIGHT, -X) ... S5 (robot LEFT, +X); 10 mm pitch in the 2026-12-14 CAD
  var C = { gnd: '--w-gnd', vcc: '--w-vcc', sig: '--w-sig', ctl: '--w-ctl', mot: '--w-mot' };

  function v(a) { return new T.Vector3(a[0], a[1], a[2]); }

  // ---------- Wire definitions (ids match the table rows' data-w) ----------
  var WIRES = [];
  SENSOR_X.forEach(function (sx, i) {
    var z = A_Z[SENS_A[i]], mx = (sx + 4) / 2;   // S1..S5 -> A4..A0
    var strands = [['gnd', 6.71, 1.3], ['vcc', 3.96, 0], ['sig', 1.21, -1.3]].map(function (s) {
      return { color: s[0], pts: [[sx + s[2] * 1.5, 50, 68.1], [sx + s[2] * 1.5, 51, 60.4], [sx + s[2], 60, 58.4], [sx + s[2], 98, 58.4], [mx + s[2], 124, 50], [s[1], 120, z], [s[1], PIN_Y, z]] };
    });
    WIRES.push({ id: 's' + (i + 1), strands: strands, cam: 'sensors',
      labels: [['S' + (i + 1), [sx, 44, 82]], ['A' + SENS_A[i], [3.96, 126, z]]] });
  });
  [['ena', 5, 'ENA'], ['in1', 2, 'IN1'], ['in2', 3, 'IN2'], ['in3', 4, 'IN3'], ['in4', 7, 'IN4'], ['enb', 6, 'ENB']].forEach(function (c, i) {
    var z = D_Z[c[1]], lx = L_X[c[2]];
    WIRES.push({ id: c[0], cam: 'control',
      strands: [{ color: 'ctl', pts: [[15.21, PIN_Y, z], [15.21, 117 + i, z + 4], [(15.21 + lx) / 2, 119 + i, 38], [lx, 110, 56], [lx, 102, 52], [lx, 102, TIP_L]] }],
      labels: [['D' + c[1], [22, 121, z]], [c[2], [lx, 94, 55]]] });
  });
  WIRES.push({ id: 'motL', cam: 'motorL', labels: [['OUT1 + OUT2', [40, 98, 46]], ['left motor', [52, 66, 40]]],
    strands: [{ color: 'mot', pts: [[50.6, 74.5, 34.5], [46, 82, 42], [40, 92, 43], [34.8, 91.2, 42]] },
              { color: 'mot', pts: [[50.6, 72.5, 34.5], [45, 80, 40], [39, 86.2, 42], [34.8, 86.2, 42]] }] });
  WIRES.push({ id: 'motR', cam: 'motorR', labels: [['OUT3 + OUT4', [-16, 98, 46]], ['right motor', [-28, 66, 40]]],
    strands: [{ color: 'mot', pts: [[-28, 74.5, 34.5], [-22, 82, 42], [-15, 92, 43], [-9.5, 91.2, 42]] },
              { color: 'mot', pts: [[-28, 72.5, 34.5], [-21, 80, 40], [-14, 86.2, 42], [-9.5, 86.2, 42]] }] });
  WIRES.push({ id: 'v5', cam: 'power', labels: [['L298N 5V', [15, 112, 46]], ['VCC', [-15.4, 112, -24]], ['keep SEL jumper ON', [-5.8, 120, -8]]],
    strands: [{ color: 'vcc', pts: [[15, 104.2, 41.5], [15, 114, 41], [0, 126, 10], [-15.4, 118, -26], [-15.4, 105, -24], [-15.4, 104.5, -18.6]] }] });
  WIRES.push({ id: 'gnd', cam: 'power', labels: [['L298N GND', [22, 116, 50]], ['GND', [-10.2, 112, -24]]],
    strands: [{ color: 'gnd', pts: [[20, 104.2, 41.5], [20, 116, 41], [5, 129, 10], [-10.2, 120, -27], [-10.2, 105, -24], [-10.2, 104.5, -18.6]] }] });
  // START (logic) switch: 3-pin module (S signal, + 5V, - GND) plugged into the shield's D11 row (S, V = 5V, G pins).
  // The firmware sets SW = 11 with INPUT_PULLUP. Ends sit on the real CAD module 'Button Module v1' (x 43..56, y 88..99, z -38..-15), pins at y 92.
  WIRES.push({ id: 'start', cam: 'control', labels: [['D11 start', [22, 124, -4.2]], ['START switch', [49, 104, -26]]],
    strands: [{ color: 'sig', pts: [[15.21, PIN_Y, -4.2], [15.21, 120, -4.2], [28, 124, -10], [38, 116, -18], [45, 104, -22], [45, 92, -26]] },
              { color: 'vcc', pts: [[17.96, PIN_Y, -4.2], [17.96, 122, -4.2], [30, 126, -8], [42, 116, -16], [49, 104, -22], [49, 92, -26]] },
              { color: 'gnd', pts: [[20.71, PIN_Y, -4.2], [20.71, 116, -4.2], [34, 120, -6], [46, 112, -14], [53, 104, -20], [53, 92, -26]] }] });
  WIRES.push({ id: 'bat', cam: 'battery', labels: [['battery +', [40, 92, -56]], ['switch', [62, 66, -40]], ['12V', [25, 112, 46]]],
    strands: [{ color: 'vcc', pts: [[35.5, 78, -44.5], [38, 70, -44.5], [40, 59.9, -44.5], [52, 59.9, -44.5], [60, 92, -10], [38, 114, 32], [25, 110, 41.5], [25, 104.2, 41.5]] }] });
  WIRES.push({ id: 'batg', cam: 'battery', labels: [['battery -', [40, 60, -56]], ['GND', [20, 96, 52]]],
    strands: [{ color: 'gnd', pts: [[35.5, 70, -44.5], [48, 70, -40], [63, 88, -10], [36, 112, 34], [20.6, 110, 41.5], [20.6, 104.2, 41.5]] }] });

  var CAMS = {
    all:     { pos: [190, 260, 210], target: [11, 95, 10] },
    sensors: { pos: [150, 230, 250], target: [12, 90, 50] },
    control: { pos: [110, 200, 190], target: [8, 104, 26] },
    power:   { pos: [-150, 210, -120], target: [0, 104, 10] },
    motorL:  { pos: [190, 150, 150], target: [36, 84, 36] },
    motorR:  { pos: [-150, 150, 160], target: [-12, 84, 36] },
    battery: { pos: [230, 170, -150], target: [30, 88, 0] }
  };

  // ---------- Scene ----------
  var renderer;
  try { renderer = new T.WebGLRenderer({ antialias: true, alpha: true }); }
  catch (e) { setStatus('This device cannot show 3D. Use the map below.'); return; }
  renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
  renderer.outputEncoding = T.sRGBEncoding;
  canvasBox.appendChild(renderer.domElement);
  var scene = new T.Scene();
  var camera = new T.PerspectiveCamera(30, 1, 5, 3000);
  var controls = new T.OrbitControls(camera, renderer.domElement);
  controls.enableDamping = true; controls.dampingFactor = 0.12; controls.minDistance = 70; controls.maxDistance = 700;
  scene.add(new T.HemisphereLight(0xffffff, 0x8899aa, 0.75));
  var sun = new T.DirectionalLight(0xffffff, 0.75); sun.position.set(120, 260, 160); scene.add(sun);
  var fill = new T.DirectionalLight(0xffffff, 0.35); fill.position.set(-150, 80, -200); scene.add(fill);
  var robot = new T.Group(); scene.add(robot);

  function cssVar(n) { return getComputedStyle(document.documentElement).getPropertyValue(n).trim(); }

  // parts drawn see-through so the wires stay visible
  var GHOST = ['Component8', 'Component9', 'Component10', 'Component11', 'Component12', 'Component13', 'Component14', 'Spacing stick', 'Temp', 'M3 Dome Nut', 'LEFT_WHEEL', 'RIGHT_WHEEL', 'arduino uno'];
  function isGhost(n) { return GHOST.some(function (k) { return n.indexOf(k) === 0; }); }

  var wires = [], labelSprites = [], selected = null;

  function makeLabelTexture(text) {
    var c = document.createElement('canvas'); c.height = 96;
    var g = c.getContext('2d'); g.font = '600 48px "IBM Plex Mono", monospace';
    c.width = Math.max(150, Math.ceil(g.measureText(text).width) + 48);
    g = c.getContext('2d');
    g.fillStyle = cssVar('--surface') || '#fff'; g.strokeStyle = cssVar('--hl') || '#1F6FEB'; g.lineWidth = 7;
    var w = c.width, r = 22; g.beginPath();
    g.moveTo(r, 5); g.arcTo(w - 5, 5, w - 5, 91, r); g.arcTo(w - 5, 91, 5, 91, r); g.arcTo(5, 91, 5, 5, r); g.arcTo(5, 5, w - 5, 5, r);
    g.closePath(); g.fill(); g.stroke();
    g.fillStyle = cssVar('--ink') || '#111'; g.font = '600 48px "IBM Plex Mono", monospace';
    g.textAlign = 'center'; g.textBaseline = 'middle'; g.fillText(text, w / 2, 50);
    var t = new T.CanvasTexture(c); t.encoding = T.sRGBEncoding; t.userData = { aspect: c.width / c.height }; return t;
  }
  function addLabel(text, pos, size) {
    var tex = makeLabelTexture(text);
    var s = new T.Sprite(new T.SpriteMaterial({ map: tex, depthTest: false, transparent: true, sizeAttenuation: false }));
    s.position.copy(v(pos)); s.scale.set(size * tex.userData.aspect, size, 1); s.renderOrder = 20; s.visible = false;
    s.userData.text = text; s.userData.size = size;
    scene.add(s); return s;
  }

  function buildWires() {
    WIRES.forEach(function (w) {
      var group = new T.Group();
      w.strands.forEach(function (st) {
        var curve = new T.CatmullRomCurve3(st.pts.map(v), false, 'centripetal');
        var geo = new T.TubeGeometry(curve, 60, 0.7, 8, false);
        var col = new T.Color(cssVar(C[st.color]) || '#888').convertSRGBToLinear();
        var mesh = new T.Mesh(geo, new T.MeshStandardMaterial({ color: col, roughness: 0.5, transparent: true, opacity: 1 }));
        mesh.userData.wire = w.id; mesh.userData.colorKey = st.color;
        group.add(mesh);
        // little pin-end plug
        var end = st.pts[st.pts.length - 1];
        var plug = new T.Mesh(new T.BoxGeometry(2.3, 2.3, 2.3), mesh.material);
        plug.position.copy(v(end)); plug.userData.wire = w.id; group.add(plug);
      });
      scene.add(group);
      var labels = (w.labels || []).map(function (l) { return addLabel(l[0], l[1], 0.042); });
      wires.push({ id: w.id, group: group, labels: labels, cam: w.cam });
    });
  }
  var boardLabels = [];
  function buildBoardLabels() {
    boardLabels.push(addLabel('Sensor Shield', [44, 116, 5], 0.05));
    boardLabels.push(addLabel('L298N', [-14, 108, 60], 0.05));
  }

  function recolor() {
    wires.forEach(function (w) {
      w.group.traverse(function (o) {
        if (o.userData.colorKey) o.material.color.set(cssVar(C[o.userData.colorKey]) || '#888').convertSRGBToLinear();
      });
      w.labels.forEach(function (s) { s.material.map = makeLabelTexture(s.userData.text); });
    });
    boardLabels.forEach(function (s) { s.material.map = makeLabelTexture(s.userData.text); });
  }

  // ---------- Selection ----------
  var camAnim = null;
  function flyTo(c) {
    camAnim = { t0: performance.now(), dur: 900, p0: camera.position.clone(), p1: v(c.pos), q0: controls.target.clone(), q1: v(c.target) };
    wake();
  }
  function select(id) {
    selected = id || null;
    wires.forEach(function (w) {
      var on = !selected || w.id === selected;
      w.group.traverse(function (o) { if (o.material) { o.material.opacity = on ? 1 : 0.1; o.material.depthWrite = on; } });
      w.labels.forEach(function (s) { s.visible = !!selected && w.id === selected; });
    });
    boardLabels.forEach(function (s) { s.visible = !selected; });
    var w = wires.filter(function (x) { return x.id === selected; })[0];
    flyTo(CAMS[w ? w.cam : 'all']);
  }

  // click a wire in 3D -> same as clicking its table row
  var ray = new T.Raycaster(), mouse = new T.Vector2(), downAt = null;
  renderer.domElement.addEventListener('pointerdown', function (e) { downAt = [e.clientX, e.clientY]; });
  renderer.domElement.addEventListener('pointerup', function (e) {
    if (!downAt || Math.abs(e.clientX - downAt[0]) + Math.abs(e.clientY - downAt[1]) > 6) return;
    var r = renderer.domElement.getBoundingClientRect();
    mouse.set(((e.clientX - r.left) / r.width) * 2 - 1, -((e.clientY - r.top) / r.height) * 2 + 1);
    ray.setFromCamera(mouse, camera);
    var hits = ray.intersectObjects(wires.map(function (w) { return w.group; }), true);
    var id = hits.length ? hits[0].object.userData.wire : null;
    if (window.selectWire) window.selectWire(id); else select(id);
  });

  // ---------- Render loop ----------
  var running = false, onScreen = true, dragging = false;
  function wake() { if (!running && onScreen) { running = true; requestAnimationFrame(frame); } }
  function ease(t) { return 1 - Math.pow(1 - t, 3); }
  function frame(now) {
    var busy = false;
    if (camAnim) {
      var u = Math.min(1, (now - camAnim.t0) / camAnim.dur), f = ease(u);
      camera.position.lerpVectors(camAnim.p0, camAnim.p1, f); controls.target.lerpVectors(camAnim.q0, camAnim.q1, f);
      if (u >= 1) camAnim = null; else busy = true;
    }
    if (controls.update()) busy = true;
    renderer.render(scene, camera);
    if ((busy || dragging) && onScreen) requestAnimationFrame(frame); else running = false;
  }
  controls.addEventListener('start', function () { dragging = true; wake(); });
  controls.addEventListener('end', function () { dragging = false; wake(); });
  controls.addEventListener('change', wake);
  function resize() {
    var w = canvasBox.clientWidth, h = canvasBox.clientHeight; if (!w || !h) return;
    renderer.setSize(w, h, false); camera.aspect = w / h; camera.fov = w / h < 1 ? 42 : 30; camera.updateProjectionMatrix(); wake();
  }
  if (window.ResizeObserver) new ResizeObserver(resize).observe(canvasBox); else window.addEventListener('resize', resize);
  if (window.IntersectionObserver) new IntersectionObserver(function (es) { onScreen = es[0].isIntersecting; wake(); }).observe(canvasBox);
  function onTheme() { if (wires.length) { recolor(); wake(); } }
  if (window.matchMedia) { var mq = window.matchMedia('(prefers-color-scheme: dark)'); if (mq.addEventListener) mq.addEventListener('change', onTheme); }
  new MutationObserver(onTheme).observe(document.documentElement, { attributes: true, attributeFilter: ['data-theme'] });

  // ---------- Build once the model is loaded ----------
  function build() {
    window.robotModel.forEach(function (p) {
      var g = p.group.clone(true);
      g.visible = true; g.position.set(0, 0, 0);
      var ghost = isGhost(p.name);
      g.traverse(function (o) {
        if (!o.material) return;
        o.material = o.material.clone();
        o.material.emissive && o.material.emissive.set(0x000000);
        if (ghost) { o.material.transparent = true; o.material.opacity = 0.22; o.material.depthWrite = false; }
      });
      robot.add(g);
    });
    buildWires(); buildBoardLabels();
    setStatus(''); resize();
    var c = CAMS.all; camera.position.copy(v(c.pos)); controls.target.copy(v(c.target));
    select(window.__wireSel || null);
  }
  setStatus('Loading 3D model...');
  if (window.robotModel) build(); else window.addEventListener('robotmodel', build, { once: true });

  window.wiringViewer = {
    select: function (id) { window.__wireSel = id; if (wires.length) select(id); },
    reset: function () { var w = wires.filter(function (x) { return x.id === selected; })[0]; flyTo(CAMS[w ? w.cam : 'all']); }
  };
})();
