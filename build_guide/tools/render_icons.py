# Renders the kit-card pictures into kit/. Serve the build_guide folder on 127.0.0.1:8767, then: python3 tools/render_icons.py
import json, subprocess, urllib.parse, pathlib
ICONS = {
  "bottom-plate": dict(parts=["Component8"], dir=[0.6, 1.5, 0.9]),
  "top-plate":    dict(parts=["Component10"], dir=[0.6, 1.5, 0.9]),
  "tower":        dict(parts=["Component14:1"], dir=[0.9, 0.7, 1.0]),
  "holders":      dict(parts=["Component11", "Component12", "Component9"], dir=[0.8, 1.1, 1.0]),
  "spacer":       dict(parts=["Component13:1"], dir=[0.9, 0.9, 1.0]),
  "spacing-stick": dict(parts=["Spacing stick"], dir=[0.5, 1.2, 1.0]),
  "motor":        dict(parts=["LEFT_MOTOR"], dir=[-1.0, 0.8, 0.7]),
  "wheel":        dict(parts=["LEFT_WHEEL_HUB", "LEFT_WHEEL_TIRE"], dir=[-1.0, 0.5, 0.6]),
  "sensor":       dict(parts=["Sensor:1"], dir=[0.7, -0.9, 1.0]),
  "l298n":        dict(parts=["L298N"], dir=[0.6, 0.6, 1.0]),
  "uno":          dict(parts=["arduino uno"], dir=[0.5, 1.4, 0.8]),
  "shield":       dict(parts=["Sensor Shield"], dir=[0.5, 1.4, 0.8]),
  "logic-switch": dict(parts=["Button Module", "Lock_button"], dir=[0.7, 1.2, 0.9]),
  "battery":      dict(custom="battery", dir=[0.6, 0.9, 1.0]),
  "jumpers":      dict(custom="jumpers", dir=[0.2, 1.0, 0.9]),
  "dome-nut":     dict(parts=["M3 Dome Nut_uni_5721 v1:15"], dir=[0.9, 0.6, 1.0]),
  "bolt30":       dict(custom="bolt", len=30, fit=38, dir=[0.25, 0.5, 1.0]),
  "bolt15":       dict(custom="bolt", len=15, fit=38, dir=[0.25, 0.5, 1.0]),
  "bolt12":       dict(custom="bolt", len=12, fit=38, dir=[0.25, 0.5, 1.0]),
  "nut":          dict(custom="nut", fit=12, dir=[0.3, 1.0, 0.8]),
}
out = pathlib.Path(__file__).resolve().parent.parent / "kit"
out.mkdir(exist_ok=True)
for name, v in ICONS.items():
    v = dict(v, size=320)
    url = "http://127.0.0.1:8767/tools/render_icon.html#" + urllib.parse.quote(json.dumps(v))
    subprocess.run(["timeout", "90", "google-chrome", "--headless=new", "--no-sandbox", "--enable-unsafe-swiftshader", "--use-angle=swiftshader",
                    "--hide-scrollbars", "--default-background-color=00000000", "--window-size=320,320", "--virtual-time-budget=15000",
                    "--screenshot=%s/%s.png" % (out, name), url], stderr=subprocess.DEVNULL, stdout=subprocess.DEVNULL)
    print(name)
