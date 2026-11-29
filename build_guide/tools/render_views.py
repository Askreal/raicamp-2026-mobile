# Renders the schem/*.png pictures. Serve a folder holding tools/render.html, robot.json and robot.b64.txt on 127.0.0.1:8766, then run: python3 render_views.py <outdir>
import json, subprocess, urllib.parse, sys
VIEWS = {
  # All top views share one frame: robot front to the right (R=+Z), robot left up (U=+X).
  "board":   dict(parts=["arduino uno", "Sensor Shield"], R=[0,0,1], U=[1,0,0], u=[-42,37], v=[-21,40], s=12),
  "sensors": dict(parts=["Sensor:"], R=[0,0,1], U=[1,0,0], u=[71,98], v=[-12,35], s=12),
  "motorL":  dict(parts=["RIGHT_MOTOR"], R=[0,0,1], U=[1,0,0], u=[-31,37], v=[31,70], s=8),
  "motorR":  dict(parts=["LEFT_MOTOR"],  R=[0,0,1], U=[1,0,0], u=[-31,37], v=[-48,-8], s=8),
  # The driver stands up facing the front: seen from the front, turned so robot-left is up and its top edge faces the Arduino.
  "driver":  dict(parts=["L298N Driver"], R=[0,-1,0], U=[1,0,0], u=[-107,-61], v=[-11,37], s=12),
}
json.dump(VIEWS, open("views.json","w"))
out = sys.argv[1]
for name, v in VIEWS.items():
    W = round((v["u"][1]-v["u"][0])*v["s"]); H = round((v["v"][1]-v["v"][0])*v["s"])
    url = "http://127.0.0.1:8766/render.html#" + urllib.parse.quote(json.dumps(v))
    subprocess.run(["timeout","90","google-chrome","--headless=new","--no-sandbox","--enable-unsafe-swiftshader","--use-angle=swiftshader",
        "--hide-scrollbars","--default-background-color=00000000",f"--window-size={W},{H}","--virtual-time-budget=15000",
        f"--screenshot={out}/{name}.png", url], stderr=subprocess.DEVNULL, stdout=subprocess.DEVNULL)
    print(name, W, H)
