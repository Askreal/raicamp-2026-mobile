import sys, collections, json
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
from OCP.GeomAbs import GeomAbs_Plane
from OCP.Bnd import Bnd_Box
from OCP.BRepBndLib import BRepBndLib
doc = TDocStd_Document(TCollection_ExtendedString("doc"))
r = STEPCAFControl_Reader(); r.SetNameMode(True); r.ReadFile(sys.argv[1]); r.Transfer(doc)
ST = XCAFDoc_DocumentTool.ShapeTool_s(doc.Main())
def name(l):
    a=TDataStd_Name(); return a.Get().ToExtString() if l.FindAttribute(TDataStd_Name.GetID_s(),a) else "?"
roots=Sequence_TDF_Label(); ST.GetFreeShapes(roots)
comps=Sequence_TDF_Label(); XCAFDoc_ShapeTool.GetComponents_s(roots.Value(1),comps,False)
for i in range(1,comps.Length()+1):
    l=comps.Value(i)
    if sys.argv[2] not in name(l): continue
    shp=XCAFDoc_ShapeTool.GetShape_s(l)
    exp=TopExp_Explorer(shp,TopAbs_FACE); tips=[]
    while exp.More():
        f=TopoDS.Face(exp.Current()); exp.Next()
        s=BRepAdaptor_Surface(f)
        if s.GetType()!=GeomAbs_Plane: continue
        n=s.Plane().Axis().Direction()
        if abs(n.Y())<0.99: continue
        b=Bnd_Box(); BRepBndLib.Add_s(f,b); mn,mx=b.CornerMin(),b.CornerMax()
        w,d=mx.X()-mn.X(), mx.Z()-mn.Z()
        if 0.4<w<0.9 and 0.4<d<0.9:
            tips.append((round((mn.X()+mx.X())/2,2), round(mx.Y(),2), round((mn.Z()+mx.Z())/2,2)))
    tips=sorted(set(tips))
    hi=max(t[1] for t in tips)
    up=[t for t in tips if t[1]>hi-6]  # pin tips near the top
    print(name(l), "tips:", len(tips), "upper:", len(up), "max y", hi)
    print("heights:", collections.Counter(round(t[1],1) for t in up).most_common(8))
    rows=collections.defaultdict(list)
    for t in up: rows[round(t[2],1)].append(t)
    for z in sorted(rows):
        r=sorted(rows[z]); print(f"z={z:7} n={len(r):2} y={r[0][1]} x=", [t[0] for t in r])
    json.dump(up, open(sys.argv[3],"w"))
