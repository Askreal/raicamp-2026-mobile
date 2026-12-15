"""Export the robot STEP into a compact web format: robot.json (manifest) + robot.bin (float32 positions, uint32 indices).
Each top-level CAD instance becomes one 'part' with primitives grouped by colour.
Usage: python export.py <in.step> <outdir> [linear_deflection]
"""
import sys, json, struct, math
import numpy as np
from OCP.STEPCAFControl import STEPCAFControl_Reader
from OCP.TDocStd import TDocStd_Document
from OCP.TCollection import TCollection_ExtendedString
from OCP.XCAFDoc import XCAFDoc_DocumentTool, XCAFDoc_ShapeTool, XCAFDoc_ColorType, XCAFDoc_ColorTool
from OCP.TDF import TDF_Label
from OCP.collections import Sequence_TDF_Label
from OCP.TDataStd import TDataStd_Name
from OCP.Quantity import Quantity_Color
from OCP.TopLoc import TopLoc_Location
from OCP.BRepMesh import BRepMesh_IncrementalMesh
from OCP.TopExp import TopExp_Explorer
from OCP.TopAbs import TopAbs_FACE, TopAbs_REVERSED
from OCP.BRep import BRep_Tool
from OCP.TopoDS import TopoDS
from OCP.Bnd import Bnd_Box
from OCP.BRepBndLib import BRepBndLib

src, outdir = sys.argv[1], sys.argv[2]
LIN = float(sys.argv[3]) if len(sys.argv) > 3 else 0.25

doc = TDocStd_Document(TCollection_ExtendedString("doc"))
r = STEPCAFControl_Reader(); r.SetNameMode(True); r.SetColorMode(True)
r.ReadFile(src); r.Transfer(doc)
ST = XCAFDoc_DocumentTool.ShapeTool_s(doc.Main())
CT = XCAFDoc_DocumentTool.ColorTool_s(doc.Main())

def name(lab):
    a = TDataStd_Name()
    return a.Get().ToExtString() if lab.FindAttribute(TDataStd_Name.GetID_s(), a) else "?"

def color_of(*labs):
    c = Quantity_Color()
    for lab in labs:
        for t in (XCAFDoc_ColorType.XCAFDoc_ColorSurf, XCAFDoc_ColorType.XCAFDoc_ColorGen):
            if XCAFDoc_ColorTool.GetColor_s(lab, t, c):
                return (c.Red(), c.Green(), c.Blue())
    return None

def bbox_diag(shape):
    b = Bnd_Box(); BRepBndLib.Add_s(shape, b)
    if b.IsVoid(): return 0
    mn, mx = b.CornerMin(), b.CornerMax()
    return math.dist((mn.X(), mn.Y(), mn.Z()), (mx.X(), mx.Y(), mx.Z()))

def mesh_shape(shape, lin=None, ang=0.5):
    """Return (positions Nx3, indices Mx3) in world coords for a located shape."""
    BRepMesh_IncrementalMesh(shape, lin or LIN, False, ang, True)
    P, I = [], []
    base = 0
    exp = TopExp_Explorer(shape, TopAbs_FACE)
    while exp.More():
        face = TopoDS.Face(exp.Current())
        loc = TopLoc_Location()
        tri = BRep_Tool.Triangulation_s(face, loc)
        if tri is not None:
            trsf = loc.Transformation()
            n = tri.NbNodes()
            pts = np.empty((n, 3))
            for i in range(1, n + 1):
                p = tri.Node(i).Transformed(trsf)
                pts[i - 1] = (p.X(), p.Y(), p.Z())
            rev = face.Orientation() == TopAbs_REVERSED
            tris = np.empty((tri.NbTriangles(), 3), dtype=np.int64)
            for i in range(1, tri.NbTriangles() + 1):
                a, b, c = tri.Triangle(i).Get()
                tris[i - 1] = (a, c, b) if rev else (a, b, c)
            P.append(pts); I.append(tris - 1 + base); base += n
        exp.Next()
    if not P:
        return np.zeros((0, 3)), np.zeros((0, 3), dtype=np.int64)
    return np.vstack(P), np.vstack(I)

def leaves(lab, loc, inherited_color, out):
    """Collect (shape_located, color) for every simple shape under lab."""
    is_ref = XCAFDoc_ShapeTool.IsReference_s(lab)
    target = TDF_Label()
    if is_ref:
        XCAFDoc_ShapeTool.GetReferredShape_s(lab, target)
    else:
        target = lab
    col = color_of(lab, target) or inherited_color
    here = loc.Multiplied(XCAFDoc_ShapeTool.GetLocation_s(lab)) if is_ref else loc
    if XCAFDoc_ShapeTool.IsAssembly_s(target):
        seq = Sequence_TDF_Label()
        XCAFDoc_ShapeTool.GetComponents_s(target, seq, False)
        for i in range(1, seq.Length() + 1):
            leaves(seq.Value(i), here, col, out)
    else:
        shp = XCAFDoc_ShapeTool.GetShape_s(target).Located(here)
        out.append((shp, col, name(target)))

roots = Sequence_TDF_Label(); ST.GetFreeShapes(roots)
root = roots.Value(1)
comps = Sequence_TDF_Label(); XCAFDoc_ShapeTool.GetComponents_s(root, comps, False)

# The 2026-12-14 CAD (Line_maze_final_v2) groups some parts inside two sub-assemblies.
# Open these up so each motor, wheel, nut and tower becomes its own part again.
FLATTEN = ("MotorCOMP", "pole")
# The viewer (viewer.js, wiring.js) knows parts by their old names. Map the new names to them.
RENAME = {"Body1 (4)": "Component8",      # bottom plate
          "Lock_batt": "Component9",      # battery cradle
          "Component76": "Component10",   # top plate
          "Lock_motor": "Component11",    # motor holder
          "Lock_drive": "Component12",    # L298N holder
          "Button Module v1": "Button Module v1",
          "Temp": "Temp"}                 # sensor bar (new in this CAD)

# Parts in the CAD that the build does not use. "Temp" is a plate between the sensors and the base; the real robot has none.
EXCLUDE = ("Temp",)

def rename(pname):
    base, _, num = pname.partition(":")
    base = RENAME.get(base, base)
    return base + (":" + num if num else "")

# Build the list of (part name, items) pairs: one per top-level part, or one per child of a flattened one
sources = []
for i in range(1, comps.Length() + 1):
    lab = comps.Value(i)
    pname = name(lab)
    base = pname.partition(":")[0]
    if base in FLATTEN:
        target = TDF_Label()
        XCAFDoc_ShapeTool.GetReferredShape_s(lab, target)
        kids = Sequence_TDF_Label(); XCAFDoc_ShapeTool.GetComponents_s(target, kids, False)
        here = TopLoc_Location().Multiplied(XCAFDoc_ShapeTool.GetLocation_s(lab))
        for k in range(1, kids.Length() + 1):
            kitems = []
            leaves(kids.Value(k), here, None, kitems)
            sources.append((name(kids.Value(k)), kitems))
    else:
        kitems = []
        leaves(lab, TopLoc_Location(), None, kitems)
        sources.append((pname, kitems))

parts = []
blob = bytearray()
tot_tris = 0
for src_name, items in sources:
    pname = rename(src_name)
    if pname.partition(":")[0] in EXCLUDE:
        print(f"skipped {pname} (not part of the build)")
        continue
    groups = {}
    elec = any(k in pname for k in ("Shield", "arduino", "L298N Driver"))
    lin, ang, minsize = (0.9, 1.0, 2.2) if elec else (LIN, 0.5, 1.2)
    for shp, col, leafname in items:
        if bbox_diag(shp) < minsize:   # drop tiny SMD details
            continue
        P, I = mesh_shape(shp, lin, ang)
        if len(I) == 0:
            continue
        key = tuple(round(c, 3) for c in col) if col else None
        groups.setdefault(key, []).append((P, I))
    prims = []
    for key, lst in groups.items():
        Ps, Is, base = [], [], 0
        for P, I in lst:
            Ps.append(P); Is.append(I + base); base += len(P)
        P = np.round(np.vstack(Ps) * 100).astype(np.int16)   # 0.01 mm units
        I = np.vstack(Is)
        wide = len(P) > 65535
        I = I.astype(np.uint32 if wide else np.uint16)
        while len(blob) % 4: blob += b"\0"
        voff = len(blob); blob += P.tobytes()
        while len(blob) % 4: blob += b"\0"
        ioff = len(blob); blob += I.tobytes()
        prims.append({"color": key, "vOff": voff, "vCount": int(len(P)), "iOff": ioff, "iCount": int(I.size), "i32": wide})
        tot_tris += len(I)
    parts.append({"name": pname, "prims": prims})
    print(f"{pname:40s} prims={len(prims)} tris={sum(p['iCount'] for p in prims)//3}", flush=True)

with open(f"{outdir}/robot.bin", "wb") as f:
    f.write(blob)
with open(f"{outdir}/robot.json", "w") as f:
    json.dump({"units": "mm", "parts": parts}, f)
print("total tris", tot_tris, "bytes", len(blob))
