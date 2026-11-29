#!/usr/bin/env python3
"""Measure the real (surface-normal) wall thickness of the smooth top surface between key pads.

    python web_thickness.py        # prints stats + the thinnest areas, writes renders/web_thickness.png
"""
import os, sys
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import keypad_v3 as kp


def measure():
    kp.build(False)
    d = kp.build.web_debug
    top, bot, tris = d["top"], d["bot"], d["tris"]
    a, b, c = top[tris[:, 0]], top[tris[:, 1]], top[tris[:, 2]]
    n = np.cross(b - a, c - a); n /= np.linalg.norm(n, axis=1, keepdims=True)
    n[n[:, 2] < 0] *= -1                                  # outward = up-ish
    # thickness at each corner along the triangle's own normal; the wall is as thin as its thinnest corner
    t = np.min(np.stack([np.einsum("ij,ij->i", top[tris[:, k]] - bot[tris[:, k]], n) for k in range(3)], 1), 1)
    slope = np.degrees(np.arccos(np.clip(n[:, 2], -1, 1)))
    cen = (a + b + c) / 3
    area = 0.5 * np.linalg.norm(np.cross(b - a, c - a), axis=1)
    return dict(t=t, slope=slope, cen=cen, area=area, top=top, tris=tris)


def nearest_facets(p, F, k=2):
    names = sorted(F, key=lambda nme: np.linalg.norm(F[nme].pt(0, 0, 0) - p))
    return names[:k]


if __name__ == "__main__":
    m = measure()
    t, slope, cen, area = m["t"], m["slope"], m["cen"], m["area"]
    print(f"web triangles {len(t)}  thickness min {t.min():.2f} mm  median {np.median(t):.2f} mm")
    for lim in (0.8, 1.2, 2.0, 3.0):
        sel = t < lim
        print(f"  < {lim:.1f} mm: {sel.sum():4d} triangles, {area[sel].sum():6.1f} mm^2, slope {slope[sel].min() if sel.any() else 0:.0f}-{slope[sel].max() if sel.any() else 0:.0f} deg")
    F = kp.build_facets()
    keys = [f for f in F.values() if f.kind == "key"]
    zmin = min(f.place(kp.switch_below()).bounding_box()[2] for f in keys)
    F = kp.build_facets(kp.FLOOR_GAP - zmin)
    thin = np.where(t < 2.0)[0]
    groups = {}
    for i in thin:
        key = tuple(sorted(nearest_facets(cen[i], F)))
        g = groups.setdefault(key, dict(n=0, area=0.0, tmin=9, z=[]))
        g["n"] += 1; g["area"] += area[i]; g["tmin"] = min(g["tmin"], t[i]); g["z"].append(cen[i][2])
    print("thin (< 2 mm) areas, by the two nearest pads:")
    for k, g in sorted(groups.items(), key=lambda kv: -kv[1]["area"])[:10]:
        print(f"  {'/'.join(k):12s} {g['n']:4d} tris {g['area']:6.1f} mm^2  thinnest {g['tmin']:.2f} mm  z {min(g['z']):.1f}-{max(g['z']):.1f}")
