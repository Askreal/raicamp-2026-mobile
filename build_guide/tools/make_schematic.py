"""Build the 'real parts' wiring map in index.html from the CAD renders in schem/.

Every picture is a top view with the robot's FRONT to the right and the robot's LEFT up, so each part
sits where it does on the real robot. The L298N stands up, so it is drawn as seen from the front of
the robot and turned to the same left-up frame.

Pins are CAD world coordinates (mm, see wiring.js). Each picture maps CAD -> SVG with the same
projection used to render it (render settings live in VIEWS, matching tools/render.html).

Run:  python3 tools/make_schematic.py      (rewrites the block between the SCHEMATIC markers)
"""
import pathlib, re

ROOT = pathlib.Path(__file__).resolve().parent.parent

# name: (screen-right axis, screen-up axis, u-range, v-range, px per mm in the PNG), and where it goes
VIEWS = {
    "board":   dict(R=(0, 0, 1), U=(1, 0, 0), u=(-42, 37), v=(-21, 40), s=12, at=(150, 200), k=0.5),
    "sensors": dict(R=(0, 0, 1), U=(1, 0, 0), u=(57, 87), v=(-14, 39), s=12, at=(978, 205), k=0.5),
    "motorL":  dict(R=(0, 0, 1), U=(1, 0, 0), u=(-31, 37), v=(31, 70), s=8, at=(560, 18), k=0.5),
    "motorR":  dict(R=(0, 0, 1), U=(1, 0, 0), u=(-31, 37), v=(-48, -8), s=8, at=(560, 612), k=0.5),
    "driver":  dict(R=(0, -1, 0), U=(1, 0, 0), u=(-107, -61), v=(-11, 37), s=12, at=(690, 205), k=0.5),
}


def P(view, x, y, z):
    """CAD point -> SVG point for one picture."""
    v = VIEWS[view]
    u = x * v["R"][0] + y * v["R"][1] + z * v["R"][2]
    w = x * v["U"][0] + y * v["U"][1] + z * v["U"][2]
    f = v["s"] * v["k"]
    return (round(v["at"][0] + (u - v["u"][0]) * f, 1), round(v["at"][1] + (v["v"][1] - w) * f, 1))


def size(view):
    v = VIEWS[view]
    f = v["s"] * v["k"]
    return round((v["u"][1] - v["u"][0]) * f, 1), round((v["v"][1] - v["v"][0]) * f, 1)


# ---- pins (CAD mm, same numbers as wiring.js) ----
PIN_Y = 109.6
A_Z = [-5.9, -3.4, -1.0, 1.5, 4.0]
SENS_A = [4, 3, 2, 1, 0]   # sensor S1..S5 -> analog pin A4..A0 (S5 on A0, S1 on A4): firmware pins {A0..A4}, index 0 = left
D_Z = {2: 23.0, 3: 20.5, 4: 15.6, 5: 13.1, 6: 10.6, 7: 8.2, 11: -4.2}   # final firmware pins; real pin rows counted from D0 (z 27.9) at the front, skipping the CAD's empty spacer rows (z 18.1, 5.75)
L_X = {"ENA": 11.1, "IN1": 8.55, "IN2": 6.05, "IN3": 3.5, "IN4": 0.95, "ENB": -1.55}
SENSOR_X = [-8.69, 1.31, 11.31, 21.31, 31.31]   # S1 (robot RIGHT, -X) ... S5 (robot LEFT, +X); 2026-12-14 CAD
ANALOG_X = {"G": 6.71, "V": 3.96, "S": 1.21}

def analog(i, c): return P("board", ANALOG_X[c], PIN_Y, A_Z[i])
def dpin(n): return P("board", 15.21, PIN_Y, D_Z[n])
def header(name): return P("driver", L_X[name], 102, 48.6)
def term(x): return P("driver", x, 104.2, 41.5)          # L298N power terminal, opening faces the top edge
def out(x, y): return P("driver", x, y, 42)
def sensor_pad(i, c):
    off = {"G": 1.95, "V": 0, "S": -1.95}[c]
    return P("sensors", SENSOR_X[i] + off, 50, 68.1)
SHIELD_VCC = P("board", -15.4, PIN_Y, -18.6)
SHIELD_GND = P("board", -10.2, PIN_Y, -18.6)


def path(*pts):
    """Rounded orthogonal path through the points (corner radius 7)."""
    d = "M%g %g" % pts[0]
    r = 7
    for i in range(1, len(pts) - 1):
        (x0, y0), (x1, y1), (x2, y2) = pts[i - 1], pts[i], pts[i + 1]
        def toward(a, b, dist):
            dx, dy = b[0] - a[0], b[1] - a[1]
            L = (dx * dx + dy * dy) ** 0.5 or 1
            dd = min(dist, L / 2)
            return (round(a[0] + dx / L * dd, 1), round(a[1] + dy / L * dd, 1))
        p1 = toward((x1, y1), (x0, y0), r)
        p2 = toward((x1, y1), (x2, y2), r)
        d += " L%g %g Q%g %g %g %g" % (p1[0], p1[1], x1, y1, p2[0], p2[1])
    d += " L%g %g" % pts[-1]
    return d


def wire(wid, strands, title):
    """strands: list of (colour class, d). One <g> per table row so the click/highlight code keeps working."""
    hit = "".join('<path class="hit" d="%s"/>' % d for _, d in strands)
    vis = "".join('<path class="%s" d="%s"/>' % (c, d) for c, d in strands)
    return '      <g class="wire" data-w="%s"><title>%s</title>%s%s</g>\n' % (wid, title, hit, vis)


def tag(x, y, text, anchor="middle", cls="tag"):
    w = 7.2 * len(text) + 10
    x0 = x - w / 2 if anchor == "middle" else (x if anchor == "start" else x - w)
    return ('      <g class="%s"><rect x="%g" y="%g" width="%g" height="17" rx="4"/>'
            '<text x="%g" y="%g" text-anchor="middle">%s</text></g>\n') % (cls, round(x0, 1), y - 12.5, round(w, 1), round(x0 + w / 2, 1), y, text)


def build():
    out_svg = []
    W, H = 1160, 770
    out_svg.append('    <svg class="diagram real" id="diagram" viewBox="0 0 %d %d" role="img" aria-labelledby="dg-title">\n' % (W, H))
    out_svg.append('      <title id="dg-title">Wiring map drawn on the real boards from the CAD model, seen from above with the robot front to the right: '
                   'five sensors to A0-A4 (S5 on A0, S1 on A4), D5, D2, D3, D4, D7, D6 to the L298N ENA, IN1, IN2, IN3, IN4, ENB pins, motors to OUT1-OUT4, battery + through the power switch to 12V, battery - to GND, start switch to D11, '
                   'and L298N 5V and GND to the shield VCC/GND screw terminal.</title>\n')
    # pictures
    for name in ["motorL", "motorR", "board", "driver", "sensors"]:
        w, h = size(name)
        x, y = VIEWS[name]["at"]
        out_svg.append('      <image href="schem/%s.png" x="%g" y="%g" width="%g" height="%g"/>\n' % (name, x, y, w, h))

    # ---- part names ----
    bx, by = VIEWS["board"]["at"]; bw, bh = size("board")
    dx_, dy_ = VIEWS["driver"]["at"]; dw, dh = size("driver")
    sx_, sy_ = VIEWS["sensors"]["at"]; sw, sh = size("sensors")
    out_svg.append('      <text x="%g" y="%g" text-anchor="middle" class="t-title">Arduino Uno + Sensor Shield</text>\n' % (bx + bw / 2 - 20, 660))
    out_svg.append('      <text x="%g" y="%g" text-anchor="end" class="t-title">L298N</text>\n' % (778, dy_ + dh + 24))
    out_svg.append('      <text x="%g" y="%g" text-anchor="end" class="t-small">seen from the front</text>\n' % (778, dy_ + dh + 40))
    out_svg.append('      <text x="%g" y="%g" text-anchor="middle" class="t-title">Line sensors</text>\n' % (sx_ + sw / 2, sy_ - 22))
    out_svg.append('      <text x="%g" y="%g" text-anchor="middle" class="t-small">LEDs face down</text>\n' % (sx_ + sw / 2, sy_ - 7))
    for i in range(5):
        p = P("sensors", SENSOR_X[i], 50, 80)
        out_svg.append(tag(p[0] + 18, p[1] + 5, "S%d" % (i + 1), cls="tag big"))
    mL = VIEWS["motorL"]["at"]; mR = VIEWS["motorR"]["at"]
    out_svg.append('      <text x="%g" y="%g" class="t-title">LEFT motor</text>\n' % (858, mL[1] + 60))
    out_svg.append('      <text x="%g" y="%g" class="t-title">RIGHT motor</text>\n' % (858, mR[1] + 75))
    # compass
    out_svg.append('      <g class="compass"><path d="M30 40 H112" marker-end="url(#arr)"/><text x="30" y="30" class="t-small">FRONT this way</text>'
                   '<text x="30" y="62" class="t-small">top of the map = robot LEFT</text></g>\n')
    out_svg.append('      <defs><marker id="arr" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="7" markerHeight="7" orient="auto"><path d="M0 0 L10 5 L0 10 z" class="arrowhead"/></marker></defs>\n')

    # ---- sensor cables: a 3-strand cable with a black plug on each end ----
    OFF = {"G": -2.6, "V": 0.0, "S": 2.6}
    for i in range(5):
        pg, ps = sensor_pad(i, "G"), sensor_pad(i, "S")
        ag, as_ = analog(SENS_A[i], "G"), analog(SENS_A[i], "S")
        start_x = pg[0] - 7                       # left edge of the sensor plug
        mid_y = sensor_pad(i, "V")[1]
        xa = pg[0] - 30 - 10 * i                  # S5 (top of the map) turns down furthest left
        ly = 580 + 10 * (4 - i)                   # S5 runs on the highest lane, so no cables cross
        rx = ag[0]                                # rise straight up into the shield plug
        plug_bottom = as_[1] + 8
        strands = []
        for c in ["G", "V", "S"]:
            o = OFF[c]
            strands.append(({"G": "c-gnd", "V": "c-vcc", "S": "c-sig"}[c],
                            path((start_x, mid_y + o), (xa + o, mid_y + o), (xa + o, ly + o), (rx - o, ly + o), (rx - o, plug_bottom))))
        plugs = ('<rect class="plug" x="%g" y="%g" width="12" height="%g" rx="2"/>' % (pg[0] - 6, pg[1] - 7, ps[1] - pg[1] + 14) +
                 '<rect class="plug" x="%g" y="%g" width="11" height="%g" rx="2"/>' % (ag[0] - 5.5, ag[1] - 7, as_[1] - ag[1] + 15))
        out_svg.append(wire("s%d" % (i + 1), strands, "Sensor S%d to A%d (G, V, S)" % (i + 1, SENS_A[i])).replace("</g>\n", plugs + "</g>\n"))
    a0, a4 = analog(0, "V"), analog(4, "V")
    out_svg.append(tag(a0[0] - 12, a0[1] + 4, "A0", anchor="end", cls="tag pin"))
    out_svg.append(tag(a4[0] + 12, a4[1] + 4, "A4", anchor="start", cls="tag pin"))

    # ---- control wires D5..D10 -> ENA..ENB ----
    names = [(5, "ENA", "ena"), (2, "IN1", "in1"), (3, "IN2", "in2"), (4, "IN3", "in3"), (7, "IN4", "in4"), (6, "ENB", "enb")]
    for k, (n, hn, wid) in enumerate(names):
        a = dpin(n); b = header(hn)
        ly = a[1] + 9 + 6 * k            # D5 turns first, D10 last: no crossings in the D row
        tx = 600 + 9 * (5 - k) if k < 2 else 600 + 9 * k
        tx = [649, 640, 613, 622, 631, 604][k]
        out_svg.append(wire(wid, [("c-ctl", path(a, (a[0], ly), (tx, ly), (tx, b[1]), b))], "D%d to %s" % (n, hn)))
        out_svg.append(tag(b[0] + 26, b[1] + 5, hn, anchor="start", cls="tag pin side"))
    for n in [5, 6]:
        a = dpin(n)
        out_svg.append(tag(a[0], a[1] - 44, "D%d" % n, cls="tag pin"))

    # ---- motors -> OUT terminals (the two tabs sit at the motor's front end) ----
    for wid, motor, x_tab, x_out, names in [("motL", "motorL", 50.6, 34.8, ("OUT1", "OUT2")), ("motR", "motorR", -28.0, -9.5, ("OUT3", "OUT4"))]:
        t_a = P(motor, x_tab + 2.2, 73, 34.5); t_b = P(motor, x_tab - 2.2, 73, 34.5)
        o1 = out(x_out, 91.2); o2 = out(x_out, 86.2)
        if wid == "motR": t_a, t_b = t_b, t_a                 # pair each tab with the terminal it reaches without crossing
        far, near = (t_a, t_b) if wid == "motL" else (t_b, t_a)
        strands = [("c-mot", path(t_a, (o1[0], t_a[1]), o1)) if wid == "motL" else ("c-mot", path(t_b, (o1[0], t_b[1]), o1)),
                   ("c-mot", path(t_b, (o2[0], t_b[1]), o2)) if wid == "motL" else ("c-mot", path(t_a, (o2[0], t_a[1]), o2))]
        out_svg.append(wire(wid, strands, "%s motor to %s and %s" % ("Left" if wid == "motL" else "Right", names[0], names[1])))
        out_svg.append(tag((o1[0] + o2[0]) / 2, o1[1] + (34 if wid == "motL" else -22), names[0] + " + " + names[1], cls="tag pin"))

    # ---- power: L298N 5V/GND -> shield VCC/GND screw terminal (its openings face the rear = left) ----
    t5, tg, t12 = term(15), term(20), term(25)
    v5 = path(t5, (t5[0] - 27, t5[1]), (t5[0] - 27, 186), (118, 186), (118, SHIELD_VCC[1]), SHIELD_VCC)
    gd = path(tg, (tg[0] - 19, tg[1]), (tg[0] - 19, 175), (106, 175), (106, SHIELD_GND[1]), SHIELD_GND)
    out_svg.append(wire("v5", [("c-vcc", v5)], "L298N 5V to shield VCC screw terminal"))
    out_svg.append(wire("gnd", [("c-gnd", gd)], "L298N GND to shield GND screw terminal"))
    out_svg.append(tag(SHIELD_VCC[0] + 32, SHIELD_VCC[1] + 4, "VCC", anchor="start", cls="tag pin side"))
    out_svg.append(tag(SHIELD_GND[0] + 32, SHIELD_GND[1] + 4, "GND", anchor="start", cls="tag pin side"))
    for t, name in [(t12, "12V"), (tg, "GND"), (t5, "5V")]:
        out_svg.append(tag(t[0] + 52, t[1] + 4, name, anchor="start", cls="tag pin"))
    out_svg.append(tag(912, 258, "5V cap ON", cls="tag warn"))
    out_svg.append(tag(818, 455 - 0, "pull ENA + ENB caps", cls="tag warn") if False else "")
    sel = P("board", -5.8, PIN_Y, -14.5)
    out_svg.append(tag(sel[0] + 40, sel[1] - 12, "SEL cap ON", cls="tag warn"))

    # ---- battery + switch (not in the CAD: simple shapes at the rear = left). Both leads leave the top, like a real LiPo ----
    # The power switch (SPST) sits IN the battery + wire, on its way to the L298N 12V terminal: drawn as a switch symbol
    # (two terminals and a lever, shown open = OFF) on the top run of the red wire.
    out_svg.append('      <rect class="box-bat" x="14" y="300" width="84" height="150" rx="8"/>\n'
                   '      <text x="56" y="375" text-anchor="middle" class="t-title">LiPo</text>\n'
                   '      <text x="56" y="393" text-anchor="middle" class="t-small">2S 7.4 V</text>\n'
                   '      <text x="36" y="320" text-anchor="middle" class="t-pin">+</text>\n'
                   '      <text x="76" y="320" text-anchor="middle" class="t-pin">&#8722;</text>\n')
    SW_Y, SW_L, SW_R = 158, 330, 368           # switch terminals on the red wire's top run
    bat = [("c-vcc thick", path((36, 300), (36, SW_Y), (SW_L, SW_Y))),
           ("c-vcc thick", path((SW_R, SW_Y), (t12[0] - 7, SW_Y), (t12[0] - 7, t12[1]), t12)),
           ("c-vcc thick", "M%g %g L%g %g" % (SW_L, SW_Y, SW_R - 4, SW_Y - 15))]   # the lever, open
    terms = ('<circle class="pinbox" cx="%g" cy="%g" r="4"/>' % (SW_L, SW_Y) +
             '<circle class="pinbox" cx="%g" cy="%g" r="4"/>' % (SW_R, SW_Y))
    batg = [("c-gnd thick", path((76, 300), (76, 166), (tg[0] - 12, 166), (tg[0] - 12, tg[1] + 4), (tg[0], tg[1] + 4)))]
    out_svg.append(wire("bat", bat, "Battery + through the power switch to L298N 12V").replace("</g>\n", terms + "</g>\n"))
    out_svg.append('      <text x="%g" y="%g" text-anchor="middle" class="t-small">POWER switch (ON/OFF)</text>\n' % ((SW_L + SW_R) / 2, SW_Y - 26))
    out_svg.append(wire("batg", batg, "Battery - to L298N GND"))

    # ---- START (logic) switch: 3-pin module (S signal, + 5V, - GND) on the shield's D11 row: S, V (5V), G pins ----
    # The firmware sets SW = 11 with INPUT_PULLUP.
    S11 = P("board", 15.21, PIN_Y, -4.2)   # D11 signal pin
    V11 = P("board", 17.96, PIN_Y, -4.2)   # 5V pin of the same row
    G11 = P("board", 20.71, PIN_Y, -4.2)   # GND pin of the same row
    # Drawn at the bottom-left of the map, below the LiPo, to keep the drawing clear. (On the robot it sits at the
    # rear-left corner of the top plate; the build step says so.)
    box_x, box_y, box_w, box_h = 14, 690, 120, 26
    out_svg.append('      <rect class="box" x="%g" y="%g" width="%g" height="%g" rx="5"/>\n'
                   '      <text x="%g" y="%g" text-anchor="middle" class="t-small">START switch</text>\n'
                   % (box_x, box_y, box_w, box_h, box_x + box_w / 2, box_y + 17))
    # module pins along the top edge: G at the left, then 5V, then S at the right
    tG, tV, tS = (box_x + 22, box_y), (box_x + 46, box_y), (box_x + 70, box_y)
    # each wire runs left from its pin, down a lane at the left of the board, then left again to its tab.
    # G (top pin) takes the outer lanes, S (bottom pin) the inner ones, so no two wires cross.
    g_path = path(G11, (130, G11[1]), (130, 650), (tG[0], 650), tG)
    v_path = path(V11, (138, V11[1]), (138, 658), (tV[0], 658), tV)
    s_path = path(S11, (146, S11[1]), (146, 666), (tS[0], 666), tS)
    out_svg.append(wire("start", [("c-gnd", g_path), ("c-vcc", v_path), ("c-sig", s_path)],
                        "Start switch: S to D11 signal, + to the 5V pin, - to GND"))
    out_svg.append(tag(S11[0] + 8, S11[1] + 4, "D11", anchor="start", cls="tag pin side"))
    out_svg.append(tag(V11[0] + 8, V11[1] + 4, "5V", anchor="start", cls="tag pin side"))
    out_svg.append(tag(G11[0] + 8, G11[1] + 4, "GND", anchor="start", cls="tag pin side"))
    out_svg.append('    </svg>\n')
    return "".join(out_svg)


def main():
    html = (ROOT / "index.html").read_text()
    a = html.index('    <svg class="diagram')
    b = html.index("    </svg>\n", a) + len("    </svg>\n")
    html = html[:a] + build() + html[b:]
    (ROOT / "index.html").write_text(html)
    print("schematic written")


if __name__ == "__main__":
    main()
