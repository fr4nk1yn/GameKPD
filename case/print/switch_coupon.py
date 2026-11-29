#!/usr/bin/env python3
"""Switch-fit test coupon: three key pads with the case's exact lip / clip-pocket profile.

Holes are 13.9 / 14.0 / 14.1 mm (1 / 2 / 3 dots next to each hole). `--tilted` makes the version for
the tilted case print instead: pads at 62 deg, holes 14.0 / 14.1 / 14.2 mm. The pads are tilted like a
typical keywell pad and the coupon is printed with the same preset, tree supports and pocket
blockers as the case, so whichever hole clips best is the HOLE value to use in keypad_v3.py.
"""
import os, sys
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import keypad_v3 as kp
from manifold3d import Manifold

HOLES = (13.9, 14.0, 14.1)
TILT = 20.0                 # deg, pad tilt (keywell rows are curled 16 deg apart, plus tent)
PAD_Z = 15.0                # pad centre height above the bed (room for the switch body below)
WALL = 2.4
BED_C = (90.0, 90.0)


def pad_frames():
    return [kp.T(BED_C[0] + (i - 1) * kp.PITCH, BED_C[1], PAD_Z) @ kp.RX(TILT) for i in range(len(HOLES))]


def _coupon_uncentred():
    P = kp.PITCH; S = kp.SHELL_T
    frames = pad_frames()
    pads = [kp.xf(Manifold.cube([P, P, S], True).translate([0, 0, -S / 2]), M) for M in frames]
    roof = Manifold.batch_hull(pads)
    down = list(-frames[0][:3, 2] * 30)             # along the pad normal, so the switch columns stay clear
    outer = Manifold.batch_hull([roof, roof.translate(down)]).trim_by_plane([0, 0, 1], 0.0)
    # hollow: same outline shrunk by WALL, swept along the pad normal under the roof
    under = Manifold.batch_hull([kp.xf(Manifold.cube([P, P - 2 * WALL, 0.01], True)
                                       .translate([0, 0, -S - 0.01]), M) for M in frames])
    inner = Manifold.batch_hull([under, under.translate(down)])
    xl = (len(HOLES) * P) / 2 - WALL
    inner = inner ^ kp.box(BED_C[0] - xl, BED_C[0] + xl, -1e3, 1e3, -1, 1e3)
    body = outer - inner
    cuts = []
    for M, h in zip(frames, HOLES):
        cut = kp.union([kp.box(-h / 2, h / 2, -h / 2, h / 2, -S - 1, 1),
                        kp.box(-kp.UNDERCUT / 2, kp.UNDERCUT / 2, -kp.UNDERCUT / 2, kp.UNDERCUT / 2, -9.0, -kp.LIP_T)])
        cuts.append(kp.xf(cut, M))
        n = HOLES.index(h) + 1                       # 1-3 dots on the pad margin, toward the user
        for k in range(n):
            cuts.append(kp.xf(Manifold.cylinder(1.0, 0.6, 0.6, 24).translate([(k - (n - 1) / 2) * 2.0, -8.3, -0.5]), M))
    return (body - kp.union(cuts)).trim_by_plane([0, 0, 1], 0.0)


def _centring():
    bb = _raw().bounding_box()
    return [BED_C[0] - (bb[0] + bb[3]) / 2, BED_C[1] - (bb[1] + bb[4]) / 2, 0.0]


_cache = {}
def _raw():
    if "c" not in _cache:
        _cache["c"] = _coupon_uncentred()
    return _cache["c"]


def coupon():
    return _raw().translate(_centring())


def blockers():
    h = 8.4
    b = kp.union([kp.xf(kp.box(-h, h, -h, h, -10.0, 0.3), M) for M in pad_frames()]).trim_by_plane([0, 0, 1], 0.0)
    return b.translate(_centring())


def configure(tilt=None, holes=None):
    """Switch to another pad tilt / set of hole sizes (e.g. the tilted case's steepest pockets)."""
    global TILT, HOLES
    if tilt is not None: TILT = float(tilt)
    if holes is not None: HOLES = tuple(holes)
    _cache.clear()


# 1_case_tilted prints the switch pockets 28-62 deg from vertical (K51 is the steepest).
# Holes one step either side of the chosen 14.1 mm.
TILTED = dict(tilt=62.0, holes=(14.0, 14.1, 14.2))


def _tilted(fn):
    keep = (TILT, HOLES)
    configure(**TILTED)
    try:
        return fn()
    finally:
        configure(*keep)


def write_tilted(path):
    return _tilted(lambda: write(path))


def blockers_tilted():
    return _tilted(blockers)


def write(path):
    c = coupon()
    kp.write_stl(c, path)
    return c


if __name__ == "__main__":
    name = "switch_fit_coupon.stl"
    if "--tilted" in sys.argv:
        configure(**TILTED); name = "switch_fit_coupon_tilted.stl"
    c = write(os.path.join(HERE, "parts", name))
    bb = c.bounding_box()
    print("status", c.status(), "pieces", len(c.decompose()), "size", np.round([bb[3] - bb[0], bb[4] - bb[1], bb[5] - bb[2]], 1))
