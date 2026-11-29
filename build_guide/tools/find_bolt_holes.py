"""Find M3-sized cylindrical holes in each top-level part (world coords) and group coaxial ones into bolt stacks."""
import sys, json, math
import numpy as np
from OCP.STEPCAFControl import STEPCAFControl_Reader
from OCP.TDocStd import TDocStd_Document
from OCP.TCollection import TCollection_ExtendedString
from OCP.XCAFDoc import XCAFDoc_DocumentTool, XCAFDoc_ShapeTool
from OCP.collections import Sequence_TDF_Label
from OCP.TDataStd import TDataStd_Name
from OCP.TopExp import TopExp_Explorer
from OCP.TopAbs import TopAbs_FACE
from OCP.TopoDS import TopoDS
from OCP.BRepAdaptor import BRepAdaptor_Surface
from OCP.GeomAbs import GeomAbs_Cylinder
from OCP.BRepBndLib import BRepBndLib
from OCP.Bnd import Bnd_Box

doc = TDocStd_Document(TCollection_ExtendedString("doc"))
r = STEPCAFControl_Reader(); r.SetNameMode(True); r.ReadFile(sys.argv[1]); r.Transfer(doc)
ST = XCAFDoc_DocumentTool.ShapeTool_s(doc.Main())
def name(lab):
    a = TDataStd_Name(); return a.Get().ToExtString() if lab.FindAttribute(TDataStd_Name.GetID_s(), a) else "?"
roots = Sequence_TDF_Label(); ST.GetFreeShapes(roots)
comps = Sequence_TDF_Label(); XCAFDoc_ShapeTool.GetComponents_s(roots.Value(1), comps, False)

holes = []
for i in range(1, comps.Length()+1):
    lab = comps.Value(i); pname = name(lab)
    shape = XCAFDoc_ShapeTool.GetShape_s(lab)   # located in world
    exp = TopExp_Explorer(shape, TopAbs_FACE)
    seen = set()
    while exp.More():
        f = TopoDS.Face(exp.Current()); exp.Next()
        s = BRepAdaptor_Surface(f)
        if s.GetType() != GeomAbs_Cylinder: continue
        c = s.Cylinder(); R = c.Radius()
        if not (1.3 <= R <= 2.0): continue
        ax = c.Axis(); d = ax.Direction(); d = np.array([d.X(), d.Y(), d.Z()])
        # keep only axis-aligned holes
        k = int(np.argmax(abs(d)))
        if abs(d[k]) < 0.99: continue
        b = Bnd_Box(); BRepBndLib.Add_s(f, b); mn, mx = b.CornerMin(), b.CornerMax()
        lo = np.array([mn.X(), mn.Y(), mn.Z()]); hi = np.array([mx.X(), mx.Y(), mx.Z()])
        ctr = (lo+hi)/2
        key = (k, round(ctr[(k+1)%3],1), round(ctr[(k+2)%3],1), round(lo[k],1))
        if key in seen: continue
        seen.add(key)
        holes.append({"part": pname, "axis": "XYZ"[k], "R": round(R,2), "c": [round(v,2) for v in ctr], "lo": round(lo[k],2), "hi": round(hi[k],2)})

# group coaxial holes (same axis, same perpendicular position within 0.6 mm)
groups = []
for h in holes:
    k = "XYZ".index(h["axis"]); p = [h["c"][(k+1)%3], h["c"][(k+2)%3]]
    for g in groups:
        if g["axis"] == h["axis"] and math.dist(g["p"], p) < 0.6:
            g["holes"].append(h); break
    else:
        groups.append({"axis": h["axis"], "p": p, "holes": [h]})
out = []
for g in groups:
    parts = sorted(set(h["part"].split(":")[0] for h in g["holes"]))
    lo = min(h["lo"] for h in g["holes"]); hi = max(h["hi"] for h in g["holes"])
    out.append({"axis": g["axis"], "p": [round(v,2) for v in g["p"]], "parts": parts, "lo": lo, "hi": hi, "len": round(hi-lo,1),
                "detail": [(h["part"], h["R"], h["lo"], h["hi"]) for h in g["holes"]]})
json.dump(out, open(sys.argv[2], "w"), indent=1)
skip = ("arduino", "Shield", "L298N Driver", "Sensor")
for g in sorted(out, key=lambda g: (g["parts"], g["axis"], g["p"])):
    if all(any(s in p for s in skip) for p in g["parts"]) and len(g["parts"]) == 1: continue
    print(g["axis"], g["p"], f"len={g['len']:5}", g["parts"], [(d[0].split(':')[0][:14], d[1], d[2], d[3]) for d in g["detail"]])
print("--- single-part electronics holes:")
for g in out:
    if len(g["parts"]) == 1 and any(s in g["parts"][0] for s in skip):
        print(g["axis"], g["p"], g["len"], g["parts"], g["detail"][0][1])
