#!/usr/bin/env python3
"""Count support extrusions that touch a show face of the case (sloped top or outer wall, outside).

    python check_show_faces.py [projects/1_case_tilted.3mf]
"""
import os, sys, json, zipfile
import numpy as np
from scipy.spatial import cKDTree

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE); sys.path.insert(0, os.path.join(os.path.dirname(HERE), "tools"))
import check_switch_pockets as cp
import orient_case as oc
from shapely.geometry import Polygon, Point
import tilted_case as tc


def show_faces():
    tri = oc.load(os.path.join(cp.kp.OUT, "keypad_case.stl"))
    e1, e2 = tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0]
    cr = np.cross(e1, e2); area = np.linalg.norm(cr, axis=1) / 2
    n = cr / np.maximum(np.linalg.norm(cr, axis=1, keepdims=True), 1e-12)
    zc = tri[:, :, 2].mean(1); cen = tri.mean(1)
    top = (n[:, 2] > 0.25) & (zc > tri[:, :, 2].min() + 3.0) & (area > 1e-6)
    # only the faces you see from above: within 0.6 mm of the highest surface over that spot
    g = 0.5; key = np.floor(cen[:, :2] / g).astype(int); hmax = {}
    rng = np.random.default_rng(0)
    for t3, a_ in zip(tri, area):                     # fill the height grid across every triangle
        k_ = max(3, int(a_ / 0.05))
        u = rng.random((k_, 2)); f_ = u.sum(1) > 1; u[f_] = 1 - u[f_]
        q = t3[0] + u[:, :1] * (t3[1] - t3[0]) + u[:, 1:] * (t3[2] - t3[0])
        for (kx, ky), z in zip(map(tuple, np.floor(q[:, :2] / g).astype(int)), q[:, 2]):
            if z > hmax.get((kx, ky), -1e9): hmax[(kx, ky)] = z
    top &= np.array([zc[i] >= hmax.get(tuple(key[i]), -1e9) - 0.6 for i in range(len(tri))])
    case = tc.load(os.path.join(cp.kp.OUT, "keypad_case.stl"))
    outline = max((Polygon(np.asarray(p)).buffer(0) for p in case.project().to_polygons() if len(p) > 2), key=lambda g: g.area)
    wall = np.zeros(len(tri), bool)
    for i in np.where((np.abs(n[:, 2]) <= 0.25) & (area > 1e-6))[0]:
        if not outline.contains(Point(cen[i, 0] + n[i, 0] * .6, cen[i, 1] + n[i, 1] * .6)) and \
                outline.exterior.distance(Point(cen[i, :2])) < 1.2:
            wall[i] = True
    return cen, n, top, wall


def main(project):
    gcode = zipfile.ZipFile(project).read("Metadata/plate_1.gcode").decode(errors="ignore")
    pts = cp.support_points(gcode)
    up = cp.kp.BASE_T + cp.kp.FOOT_H - cp.kp.FOOT_RECESS
    shift = cp.stl_min(os.path.join(HERE, "parts", "keypad_case.stl")) - cp.stl_min(os.path.join(cp.kp.OUT, "keypad_case.stl"))
    P = np.array([p[:3] for p in pts])
    if "tilted" in os.path.basename(project):
        M = np.load(os.path.join(HERE, "parts", "keypad_case_tilted_matrix.npy"))
        P = (np.linalg.inv(M) @ np.c_[P, np.ones(len(P))].T).T[:, :3]
    P = P - shift - [0, 0, up]                    # model frame, same as out/keypad_case.stl minus 'up'
    cen, n, top, wall = show_faces()
    cen = cen - [0, 0, up]
    out = {}
    for name, m in (("top", top), ("outer_wall", wall)):
        tree = cKDTree(cen[m]); d, i = tree.query(P, distance_upper_bound=1.0)
        ok = np.isfinite(d)
        side = np.einsum("ij,ij->i", P[ok] - cen[m][i[ok]], n[m][i[ok]]) > -0.1
        out[name + "_support_pts"] = int(side.sum())
        if side.any():
            H = P[ok][side]
            F = cp.kp.build_facets()
            names = list(F); C = np.array([F[k].pt(0, 0, 0)[:2] for k in names])
            near = [names[j] for j in np.argmin(np.linalg.norm(H[:, None, :2] - C[None], axis=2), 1)]
            cnt = {}
            for k_, z_ in zip(near, H[:, 2]):
                c_ = cnt.setdefault(k_, [0, 1e9, -1e9]); c_[0] += 1; c_[1] = min(c_[1], round(z_, 1)); c_[2] = max(c_[2], round(z_, 1))
            out[name + "_by_nearest_pad (n, zmin, zmax)"] = dict(sorted(cnt.items(), key=lambda kv: -kv[1][0]))
    return out


if __name__ == "__main__":
    proj = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "projects", "1_case_tilted.3mf")
    print(json.dumps(main(proj), indent=1))
