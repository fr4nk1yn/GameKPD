"""Find the print tilt for the case that gives the best top-surface finish.

For every build direction d (unit vector, in the upright case's frame; d = +Z is the normal upright print)
it scores the visible top surface (faces of the upright case pointing up, nz > 0.25, and above the rim):
  - cusp = layer height x |n . d|  (step height of the layer staircase on a face with normal n)
  - share of that surface with cusp > 0.10 mm at 0.16 mm layers
  - terraces: faces within 12 deg of flat in print show wide "contour rings" -> counted separately
and rejects directions where
  - any switch axis is more than 62 deg from vertical (steepest pocket tested with coupon 7b),
  - visible top surface would face down by more than 50 deg (would need supports on a show face),
  - the tilted case + frame would not fit the A1 mini (180 x 180 x 180 mm, 5 mm margin).

    ./run.sh tools/orient_case.py      -> prints the ranking, writes out/orientation.json
"""
import json, math, os, struct, sys
import numpy as np
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE)
import keypad_v3 as kp

LH = 0.16
MAX_SWITCH_DEG = 62.0
MAX_DOWN_DEG = 50.0
BED = 175.0


def load(path):
    b = open(path, "rb").read(); n = struct.unpack("<I", b[80:84])[0]
    return np.frombuffer(b[84:84 + n * 50], dtype=[("n", "<f4", 3), ("v", "<f4", (3, 3)), ("a", "<u2")])["v"].astype(float)


def switch_axes():
    F = kp.build_facets()
    return np.array([f.M[:3, 2] for f in F.values() if f.kind == "key"])


def rot_to(d):
    """Rotation taking the case frame to the printer frame so that d becomes +Z (minimal rotation)."""
    z = np.array([0, 0, 1.0]); v = np.cross(d, z); c = float(d @ z)
    if np.linalg.norm(v) < 1e-9: return np.eye(3)
    vx = np.array([[0, -v[2], v[1]], [v[2], 0, -v[0]], [-v[1], v[0], 0]])
    return np.eye(3) + vx + vx @ vx / (1 + c)


def score(d, tri, n, area, top, axes, verts):
    nd = n[top] @ d
    a = area[top]
    cusp = LH * np.abs(nd)
    flat = np.degrees(np.arccos(np.clip(np.abs(nd), 0, 1))) < 12.0       # near-flat in print: terraces
    down = nd < -math.cos(math.radians(90 - MAX_DOWN_DEG))
    sw = np.degrees(np.arccos(np.clip(axes @ d, -1, 1)))
    P = verts @ rot_to(d).T
    size = P.max(0) - P.min(0)
    ovh30 = float(a[nd < -0.5].sum() / a.sum())                          # v3.1: show faces facing down >30 deg
    return dict(overhang30_share=ovh30, mean_cusp=float((cusp * a).sum() / a.sum()), share_over_010=float(a[cusp > 0.10].sum() / a.sum()),
                terrace_share=float(a[flat].sum() / a.sum()), down_share=float(a[down].sum() / a.sum()),
                switch_max_deg=float(sw.max()), switch_min_deg=float(sw.min()), size=size.tolist())


def main():
    tri = load(os.path.join(HERE, "out", "keypad_case.stl"))
    e1, e2 = tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0]
    cr = np.cross(e1, e2); area = np.linalg.norm(cr, axis=1) / 2
    n = cr / np.maximum(np.linalg.norm(cr, axis=1, keepdims=True), 1e-12)
    zc = tri[:, :, 2].mean(1)
    zrim = tri[:, :, 2].min() + 3.0
    top = (n[:, 2] > 0.25) & (zc > zrim) & (area > 1e-6)
    # outer walls are show faces too: steep faces whose centroid sits on the outline and faces outward
    from shapely.geometry import Polygon, Point
    from shapely.ops import unary_union
    sys.path.insert(0, os.path.join(HERE, "print")); import tilted_case as tc
    case = tc.load(os.path.join(HERE, "out", "keypad_case.stl"))
    loops = [np.asarray(p_) for p_ in case.project().to_polygons() if len(p_) > 2]
    outline = max((Polygon(p_).buffer(0) for p_ in loops), key=lambda g: g.area)   # outer outline only
    cen = tri.mean(1)
    steep = (np.abs(n[:, 2]) <= 0.25) & (area > 1e-6)
    wall = np.zeros(len(tri), bool)
    for i in np.where(steep)[0]:
        q = Point(cen[i, 0] + n[i, 0] * 0.6, cen[i, 1] + n[i, 1] * 0.6)
        if not outline.contains(q) and outline.exterior.distance(Point(cen[i, :2])) < 1.2:
            wall[i] = True
    top = top | wall
    print(f"show faces: top {area[top & ~wall].sum() / 100:.0f} cm2, outer wall {area[wall].sum() / 100:.0f} cm2")
    axes = switch_axes()
    verts = tri.reshape(-1, 3)[::7]
    res = []
    for th in range(0, 76, 3):
        for ph in range(0, 360, 10):
            if th == 0 and ph: continue
            t, p = math.radians(th), math.radians(ph)
            d = np.array([math.sin(t) * math.cos(p), math.sin(t) * math.sin(p), math.cos(t)])
            s = score(d, tri, n, area, top, axes, verts)
            s.update(tilt=th, azimuth=ph, d=d.round(4).tolist())
            s["ok"] = (s["switch_max_deg"] <= MAX_SWITCH_DEG and s["down_share"] < 0.002 and max(s["size"]) <= BED
                       and s["overhang30_share"] < 0.01)   # v3.1: no visible face hanging >30 deg (slicer would support it)
            res.append(s)
    ok = sorted([r for r in res if r["ok"]], key=lambda r: r["mean_cusp"] + 0.04 * r["terrace_share"] + 0.02 * r["overhang30_share"] * 100)
    up = [r for r in res if r["tilt"] == 0][0]
    v2 = min(res, key=lambda r: np.linalg.norm(np.array(r["d"]) - [0, math.sin(math.radians(45)), math.cos(math.radians(45))]))
    out = dict(upright=up, v2_45_back_up=v2, best=ok[:8], top_area_cm2=round(float(area[top].sum()) / 100, 1))
    json.dump(out, open(os.path.join(HERE, "out", "orientation.json"), "w"), indent=1)
    f = lambda r: (f"tilt {r['tilt']:2d} az {r['azimuth']:3d}  ovh>30 {r['overhang30_share']:.1%}  cusp {r['mean_cusp']:.3f}  >0.10 {r['share_over_010']:.0%}  "
                   f"terraces {r['terrace_share']:.0%}  down {r['down_share']:.1%}  switch {r['switch_min_deg']:.0f}-{r['switch_max_deg']:.0f}  "
                   f"size {[round(v) for v in r['size']]}")
    print("upright      ", f(up)); print("v2 (45 back) ", f(v2))
    for r in ok[:8]: print("candidate    ", f(r))
    cur = [r for r in res if r['tilt'] == 45 and r['azimuth'] == 350][0]
    print("v3 (45/350)  ", f(cur))


if __name__ == "__main__":
    main()
