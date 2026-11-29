import sys, os, json
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import keypad_v3 as kp, numpy as np
F = kp.build_facets(); keys = [f for f in F.values() if f.kind == "key"]
zmin = min(f.place(kp.switch_below()).bounding_box()[2] for f in keys)
F = kp.build_facets(kp.FLOOR_GAP - zmin)
for n, f in F.items():
    c = f.pt(0, 0, 0); cs = [f.post(p)[0] for p in ("BL", "BR", "TR", "TL")]
    print(f"{n:5s} c=({c[0]:6.1f},{c[1]:6.1f},{c[2]:5.1f})  " + " ".join(f"{p}=({q[0]:.1f},{q[1]:.1f},{q[2]:.1f})" for p, q in zip(("BL","BR","TR","TL"), cs)))
