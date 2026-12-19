# Adds one part from a .3mf file to the viewer meshes (robot.json + robot.b64.txt), moved by an offset in mm.
# Used for printed parts that are not in the robot STEP, e.g. the sensor spacing stick:
#   python3 tools/add_3mf_part.py spacing_stick.3mf "Spacing stick:1" 0 -5.0 -191.67 0.42 0.45 0.47
# (args: file, part name, dx dy dz, linear RGB colour). Re-run it after regenerating robot.bin with export_step.py.
# If a part with the same name exists, it is replaced. Triangles are un-shared so every face gets a flat normal.
import base64, json, pathlib, sys, zipfile, xml.etree.ElementTree as ET
import numpy as np

here = pathlib.Path(__file__).resolve().parent.parent
src, name = sys.argv[1], sys.argv[2]
dx, dy, dz = (float(a) for a in sys.argv[3:6])
color = [float(a) for a in sys.argv[6:9]] if len(sys.argv) >= 9 else [0.42, 0.45, 0.47]

# read the mesh from the 3MF (core namespace, one or more objects)
NS = "{http://schemas.microsoft.com/3dmanufacturing/core/2015/02}"
root = ET.fromstring(zipfile.ZipFile(src).read("3D/3dmodel.model"))
tris = []
for mesh in root.iter(NS + "mesh"):
    V = np.array([[float(v.get(a)) for a in "xyz"] for v in mesh.iter(NS + "vertex")])
    T = np.array([[int(t.get(a)) for a in ("v1", "v2", "v3")] for t in mesh.iter(NS + "triangle")])
    tris.append(V[T])                      # (n, 3, 3): un-shared corners
P = np.concatenate(tris).reshape(-1, 3) + [dx, dy, dz]
q = np.round(P * 100).astype("<i2")         # same format as export_step.py: Int16, 0.01 mm
assert np.abs(P * 100).max() < 32767, "part is out of the Int16 range"
idx = np.arange(len(q), dtype="<u2" if len(q) < 65536 else "<u4")

man = json.loads((here / "robot.json").read_text())
raw = bytearray(base64.b64decode((here / "robot.b64.txt").read_text()))
man["parts"] = [p for p in man["parts"] if p["name"] != name]   # replace (old bytes stay, unused)

def append(b):
    while len(raw) % 4: raw.append(0)       # keep typed-array offsets aligned
    off = len(raw); raw.extend(b); return off

vOff = append(q.tobytes()); iOff = append(idx.tobytes())
man["parts"].append({"name": name, "prims": [{"color": color, "vOff": vOff, "vCount": len(q), "iOff": iOff,
                                               "iCount": len(idx), "i32": idx.dtype.itemsize == 4}]})
(here / "robot.json").write_text(json.dumps(man))
(here / "robot.b64.txt").write_text(base64.b64encode(bytes(raw)).decode())
print("%s: %d triangles, bbox %s .. %s" % (name, len(q) // 3, P.min(0).round(2), P.max(0).round(2)))
