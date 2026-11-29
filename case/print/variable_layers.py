#!/usr/bin/env python3
"""Variable layer height for the case: thin layers where the top surface is shallow, so the
contour lines ("stair steps") on the sloped key pads and the surface between them get smaller.

A layer of height h on a surface tilted theta from horizontal leaves a step (cusp) of about
h * cos(theta). Every layer is made thin enough that no upward-facing surface it crosses gets a
step bigger than CUSP; vertical walls and the inside of the shell may go up to H_MAX.

    python variable_layers.py [cusp] [out.3mf]   # projects/1_case.3mf -> projects/1_case_fine.3mf (re-sliced)
"""
import os, sys, struct
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

H_MIN, H_MAX = 0.08, 0.20      # A1 mini 0.4 nozzle allows 0.08-0.28
CUSP = 0.07                    # max step left on a visible (upward-facing) surface, mm
FIRST = 0.2                    # initial layer height (fixed by the process preset)
FLAT = 0.999                   # faces flatter than this are single flat tops, not slopes
SMOOTH = 0.6                   # mm: a thin zone starts this far below its slope and ends this far above


def load_stl(path):
    b = open(path, "rb").read(); n = struct.unpack("<I", b[80:84])[0]
    return np.frombuffer(b[84:84 + n * 50], dtype=[("n", "<f4", 3), ("v", "<f4", (3, 3)), ("a", "<u2")])["v"].astype(float)


def wanted_height(tris, dz=0.01):
    """h(z) on a dz grid: the thickest layer that keeps every visible slope's step under CUSP."""
    a, b, c = tris[:, 0], tris[:, 1], tris[:, 2]
    n = np.cross(b - a, c - a); area = np.linalg.norm(n, axis=1)
    ok = area > 1e-9
    nz = np.zeros(len(n)); nz[ok] = n[ok, 2] / area[ok]
    up = (nz > 0.05) & (nz < FLAT)                         # upward-facing slopes = the visible top
    h_face = np.clip(CUSP / np.maximum(nz[up], 1e-6), H_MIN, H_MAX)
    zlo, zhi = tris[up, :, 2].min(1), tris[up, :, 2].max(1)
    top = tris[:, :, 2].max()
    zs = np.arange(0, top + dz, dz)
    h = np.full(len(zs), H_MAX)
    i0 = np.clip(((zlo - SMOOTH) / dz).astype(int), 0, len(zs) - 1)
    i1 = np.clip(((zhi + SMOOTH) / dz).astype(int) + 1, 0, len(zs))
    order = np.argsort(-h_face)                            # thickest first, so thinner ones overwrite
    for k in order:
        h[i0[k]:i1[k]] = np.minimum(h[i0[k]:i1[k]], h_face[k])
    return zs, h, top


def layers(zs, h, top):
    """Walk up the part: each layer takes the thinnest wanted height anywhere inside it."""
    z, out = FIRST, [(0.0, FIRST)]
    while z < top - 1e-6:
        lh = H_MAX
        for _ in range(4):                                 # settle: a thinner layer spans less z
            m = (zs >= z) & (zs <= z + lh)
            lh = float(h[m].min()) if m.any() else H_MAX
        lh = min(lh, top - z) if top - z > H_MIN else lh
        out.append((z, round(lh, 3)))
        z += lh
    # the slicer drops the whole profile unless its last point is exactly at the object's top
    out = [p for p in out if p[0] < top - 1e-4] + [(float(top), out[-1][1])]
    return out


def profile_text(lay, object_id=1):
    """Bambu Metadata/layer_heights_profile.txt: object_id=N|z;h;z;h;... (N = 1-based object order)."""
    vals = []
    for z, lh in lay:
        vals += [f"{z:.6f}", f"{lh:.6f}"]
    return f"object_id={object_id}|" + ";".join(vals) + "\n"


def build(stl, cusp=None):
    global CUSP
    if cusp: CUSP = cusp
    zs, h, top = wanted_height(load_stl(stl))
    lay = layers(zs, h, top)
    hs = np.array([l[1] for l in lay])
    stats = dict(layers=len(lay), uniform_016=int(np.ceil((top - FIRST) / 0.16)) + 1, top_mm=round(float(top), 2),
                 thin_mm=round(float(hs[hs <= 0.081].sum()), 1), min=float(hs.min()), max=float(hs.max()))
    return lay, stats


# Bambu Studio refuses variable layer height with organic tree supports; Tree Slim is its closest
# non-organic style (thin branches, easy to snap off). The switch-pocket blockers still apply.
VLH_SETTINGS = {"support_style": "tree_slim"}


def apply(src, dst, stl, cusp=None):
    """Copy the sliced project src to dst with the variable layer profile, then re-slice dst."""
    import shutil, support_blockers as sb
    lay, stats = build(stl, cusp)
    shutil.copy(src, dst)
    oid = 1                         # the profile is keyed by object order on the plate (1st object), not its 3MF id
    res = sb.apply_part(dst, None, settings=VLH_SETTINGS,
                        extra_files={"Metadata/layer_heights_profile.txt": profile_text(lay, oid)})
    return res, stats


if __name__ == "__main__":
    import json
    cusp = float(sys.argv[1]) if len(sys.argv) > 1 and sys.argv[1] != "--dry" else None
    stl = os.path.join(HERE, "parts", "keypad_case.stl")
    lay, stats = build(stl, cusp)
    print(stats)
    if "--dry" not in sys.argv:
        out = os.path.join(HERE, "projects", sys.argv[2] if len(sys.argv) > 2 else "1_case_fine.3mf")
        res, _ = apply(os.path.join(HERE, "projects", "1_case.3mf"), out, stl, cusp)
        print("reslice:", res["return_code"], res["error_string"])
