#!/usr/bin/env python3
"""Find support extrusions that land inside a switch hole or the clip pocket under its lip.

    python check_switch_pockets.py [projects/1_case.3mf]
"""
import os, re, sys, struct, zipfile, json
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import keypad_v3 as kp


def stl_min(path):
    b = open(path, "rb").read(); n = struct.unpack("<I", b[80:84])[0]
    v = np.frombuffer(b[84:84 + n * 50], dtype=[("n", "<f4", 3), ("v", "<f4", (3, 3)), ("a", "<u2")])["v"]
    return v.reshape(-1, 3).min(0).astype(float)


def support_points(gcode):
    pts, z, feat, x, y = [], 0.0, "", 0.0, 0.0
    for line in gcode.splitlines():
        if line.startswith("; Z_HEIGHT:"):
            z = float(line.split(":")[1])
        elif line.startswith("; FEATURE:"):
            feat = line.split(":", 1)[1].strip()
        elif line.startswith(("G1", "G2", "G3")):
            mx = re.search(r"X([-\d.]+)", line); my = re.search(r"Y([-\d.]+)", line)
            me = re.search(r"E([-\d.]+)", line)
            nx = float(mx.group(1)) if mx else x; ny = float(my.group(1)) if my else y
            if me and float(me.group(1)) > 0 and feat.startswith("Support"):
                for t in np.linspace(0, 1, max(2, int(np.hypot(nx - x, ny - y) / 0.5))):
                    pts.append((x + (nx - x) * t, y + (ny - y) * t, z - 0.05, feat))
            x, y = nx, ny
    return pts


def main(project):
    gcode = zipfile.ZipFile(project).read("Metadata/plate_1.gcode").decode(errors="ignore")
    pts = support_points(gcode)
    # bed frame -> keypad model frame (z = 0 at top of the bottom plate)
    up = kp.BASE_T + kp.FOOT_H - kp.FOOT_RECESS
    shift = stl_min(os.path.join(HERE, "parts", "keypad_case.stl")) - stl_min(os.path.join(kp.OUT, "keypad_case.stl"))
    P = np.array([p[:3] for p in pts])
    if "tilted" in os.path.basename(project):        # printer frame -> upright bed frame first
        M = np.load(os.path.join(HERE, "parts", "keypad_case_tilted_matrix.npy"))
        P = (np.linalg.inv(M) @ np.c_[P, np.ones(len(P))].T).T[:, :3]
    P = P - shift - [0, 0, up]
    feats = np.array([p[3] for p in pts])
    F = kp.build_facets()
    keys = [f for f in F.values() if f.kind == "key"]
    zmin = min(f.place(kp.switch_below()).bounding_box()[2] for f in keys)
    F = kp.build_facets(kp.FLOOR_GAP - zmin)
    hits = {}
    hu, hh = kp.UNDERCUT / 2, kp.HOLE / 2
    for f in (f for f in F.values() if f.kind == "key"):
        Minv = np.linalg.inv(f.M)
        L = (Minv @ np.c_[P, np.ones(len(P))].T).T[:, :3]
        in_pocket = (np.abs(L[:, 0]) < hu) & (np.abs(L[:, 1]) < hu) & (L[:, 2] > -9.0) & (L[:, 2] < -kp.LIP_T)
        in_hole = (np.abs(L[:, 0]) < hh) & (np.abs(L[:, 1]) < hh) & (L[:, 2] >= -kp.LIP_T) & (L[:, 2] < 0.5)
        ledge = in_pocket & ((np.abs(L[:, 0]) > hh) | (np.abs(L[:, 1]) > hh)) & (L[:, 2] > -kp.LIP_T - 1.5)
        if in_pocket.any() or in_hole.any():
            hits[f.name] = dict(pocket_pts=int(in_pocket.sum()), under_ledge_pts=int(ledge.sum()),
                                hole_pts=int(in_hole.sum()),
                                interface_pts=int((in_pocket & (feats == "Support interface")).sum()))
    return dict(support_points=len(P), keys_affected=len(hits), detail=hits)


if __name__ == "__main__":
    proj = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "projects", "1_case.3mf")
    print(json.dumps(main(proj), indent=1))
