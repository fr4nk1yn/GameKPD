#!/usr/bin/env python3
"""
Low-profile sculpted MX keycaps for the v3 contoured keypad, made for resin (SLA/MSLA) printing.

Same family as KLP Lame (low-profile saddle caps), but an original shape tuned to this keypad:
  * finger caps  - "Saddle": shallow cylindrical dish across the key, rolled-off front/back
                   edges so the finger glides along the curled column
  * thumb caps   - "Arc": the saddle turned 90 deg, so the thumb glides sideways along the arc
  * homing cap   - "Saddle" + a soft raised dash (echoes the keypad's rounded-rect inlay)
  * rounded corners (R = CORNER_R) and a filleted top edge to match the case's 3 mm rim
  * stem_fit_test.stl - four stems with different cross clearances, to dial in your resin

    python keycaps.py      # writes out/*.stl and out/report.json, checks the caps on the keypad

Cap frame: z = 0 is the bottom of the stem, +y points away from the user (column direction).
The MX stem interface (5.5 mm stem tube, ~4.1 x 1.3 mm cross, 1.4 mm stem below the skirt,
1.4 mm inner skirt chamfer for housing clearance) follows common low-profile MX practice.
"""
import json, math, os, sys
import numpy as np
from manifold3d import Manifold, Mesh, CrossSection, JoinType, OpType

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
OUT = os.path.join(HERE, "out")

# =============================== PARAMETERS ===============================
FOOT        = 18.0      # skirt footprint (keypad pitch is 19.05)
CORNER_R    = 2.4       # plan-view corner radius (case uses 3 mm rounding)
DRAFT_DEG   = 7.0       # outer wall draft
SKIRT_Z     = 1.4       # skirt bottom above stem bottom (stem tube protrudes below)
H0          = 4.8       # top-surface height at the key centre (above stem bottom)
DISH        = 0.75      # cylindrical dish: edges this much higher than the centre
GLIDE       = 1.6       # roll-off at the glide edges
GLIDE_Y0    = 2.0       # roll-off starts this far from the centre
EDGE_R      = 0.8       # top-edge fillet
TOP_T       = 1.4       # top thickness
WALL_T      = 1.1       # side wall thickness (resin: >= 1.0)
SKIRT_CHAMFER = 1.4     # inner bottom chamfer (switch-housing clearance when pressed)
HOME_BAR    = (4.2, 1.3, 0.45)   # homing dash: length, width, height
HOME_Y      = -2.6      # dash position (toward the user)

STEM_D      = 5.6       # 0.75 mm wall around the cross; larger risks the switch housing
STEM_FILLET = 0.6       # flare where the stem meets the top (stress relief in brittle resin)
CROSS_L, CROSS_W = 4.10, 1.31     # MX cross socket; tune with stem_fit_test.stl
STEM_TOL    = 0.04      # added to both cross dimensions; confirm with stem_fit_test.stl
SOCKET_D    = 3.4       # cross socket depth
ENTRY_CHAMFER = 0.3

# placement on the switch (keypad plate frame)
Z_STEM_BOTTOM = 8.2     # stem bottom above plate top with the key at rest (MX, cross seated)
TRAVEL      = 4.0

# per-key variants on the keypad
HOMING_KEYS = ["K32"]           # middle-finger home key
THUMB_KEYS  = ["T1", "T2", "T3"]
GRID        = 96                # height-field resolution
PRINT_TILT  = 55.0              # print plate: caps tilted this much (cavity open, no suction)
# ===========================================================================


def rsquare(size, r):
    return CrossSection.square([size - 2 * r, size - 2 * r], True).offset(r, JoinType.Round, 2.0, 64)

def tapered(size0, z0, z1, draft, r):
    """Rounded-square frustum: size0 at z0, shrinking by the draft angle up to z1."""
    s1 = size0 - 2 * math.tan(math.radians(draft)) * (z1 - z0)
    a = Manifold.extrude(rsquare(size0, r), 0.01).translate([0, 0, z0])
    b = Manifold.extrude(rsquare(s1, max(r - 0.3, 0.3)), 0.01).translate([0, 0, z1 - 0.01])
    return Manifold.batch_hull([a, b])

def rsq_sdf(x, y, half, r):
    qx, qy = np.abs(x) - (half - r), np.abs(y) - (half - r)
    out = np.hypot(np.maximum(qx, 0), np.maximum(qy, 0))
    return out + np.minimum(np.maximum(qx, qy), 0) - r

def heightfield(fz, zb, lo=-10.5, hi=10.5, n=GRID):
    """Closed solid under the surface z = fz(x, y), down to z = zb."""
    t = np.linspace(lo, hi, n); X, Y = np.meshgrid(t, t, indexing="ij")
    Z = fz(X, Y)
    top = np.stack([X.ravel(), Y.ravel(), Z.ravel()], 1)
    bot = np.stack([X.ravel(), Y.ravel(), np.full(X.size, zb)], 1)
    V = np.vstack([top, bot]).astype(np.float32)
    idx = lambda i, j: i * n + j
    tris = []
    for i in range(n - 1):
        for j in range(n - 1):
            a, b, c, d = idx(i, j), idx(i + 1, j), idx(i + 1, j + 1), idx(i, j + 1)
            tris += [(a, b, c), (a, c, d)]                       # top (CCW from above)
            o = n * n
            tris += [(a + o, c + o, b + o), (a + o, d + o, c + o)]  # bottom
    o = n * n
    ring = [idx(i, 0) for i in range(n)] + [idx(n - 1, j) for j in range(1, n)] + \
           [idx(i, n - 1) for i in range(n - 2, -1, -1)] + [idx(0, j) for j in range(n - 2, 0, -1)]
    for k in range(len(ring)):
        a, b = ring[k], ring[(k + 1) % len(ring)]
        tris += [(a, a + o, b + o), (a, b + o, b)]
    return Manifold(Mesh(vert_properties=V, tri_verts=np.array(tris, np.uint32)))


def top_surface(kind):
    hw = FOOT / 2
    tn = math.tan(math.radians(DRAFT_DEG))
    def f(x, y):
        u, v = (x, y) if kind != "thumb" else (y, x)        # thumb: glide along local x (the arc)
        z = H0 + DISH * (u / hw) ** 2
        z = z - GLIDE * (np.maximum(np.abs(v) - GLIDE_Y0, 0) / (hw - GLIDE_Y0)) ** 2
        if kind == "homing":
            L, W, Hb = HOME_BAR
            d = rsq_sdf(x / (L / W), y - HOME_Y, W / 2, W / 2 - 0.01)   # stretched pill
            z = z + Hb * np.clip(0.5 - d / 0.5, 0, 1) ** 1.5
        # fillet the top edge: distance inside the outer wall at this height
        half = FOOT / 2 - tn * (z - SKIRT_Z)
        din = -rsq_sdf(x, y, half, CORNER_R)
        k = np.clip(EDGE_R - din, 0, EDGE_R)
        z = z - (EDGE_R - np.sqrt(np.maximum(EDGE_R ** 2 - k ** 2, 0)))
        return z
    return f


def keycap(kind="saddle", tol=STEM_TOL):
    f = top_surface(kind)
    outer = tapered(FOOT, SKIRT_Z, H0 + 3, DRAFT_DEG, CORNER_R) ^ heightfield(f, SKIRT_Z - 1)
    # cavity: inner frustum with a bottom chamfer, capped by the top surface lowered by TOP_T
    inner_size = FOOT - 2 * WALL_T
    cav = union([tapered(inner_size, SKIRT_Z + SKIRT_CHAMFER, H0 + 3, DRAFT_DEG, max(CORNER_R - WALL_T, 0.4)),
                 Manifold.batch_hull([
                     Manifold.extrude(rsquare(FOOT - 0.8, max(CORNER_R - 0.4, 0.4)), 0.01).translate([0, 0, SKIRT_Z - 0.5]),
                     Manifold.extrude(rsquare(inner_size, max(CORNER_R - WALL_T, 0.4)), 0.01).translate([0, 0, SKIRT_Z + SKIRT_CHAMFER])])])
    fin = top_surface("saddle" if kind == "homing" else kind)   # homing bar stays solid (no trapped void)
    cav = cav ^ heightfield(lambda x, y: fin(x, y) - TOP_T, SKIRT_Z - 2)
    cap = outer - cav
    # stem tube + cross socket
    ceil = H0 - TOP_T
    stem = Manifold.cylinder(H0, STEM_D / 2, STEM_D / 2, 64) +            Manifold.cylinder(STEM_FILLET + 0.3, STEM_D / 2, STEM_D / 2 + STEM_FILLET, 64).translate([0, 0, ceil - STEM_FILLET])
    stem = stem ^ heightfield(lambda x, y: f(x, y) - 0.2, -1)
    L, W = CROSS_L + tol, CROSS_W + tol
    cross = union([Manifold.cube([L, W, SOCKET_D + 1], True).translate([0, 0, (SOCKET_D + 1) / 2 - 1]),
                   Manifold.cube([W, L, SOCKET_D + 1], True).translate([0, 0, (SOCKET_D + 1) / 2 - 1])])
    c = ENTRY_CHAMFER
    lead = Manifold.batch_hull([Manifold.cube([L + 2 * c, W + 2 * c, 0.01], True).translate([0, 0, -0.005]),
                                Manifold.cube([L, W, 0.01], True).translate([0, 0, c])]) + \
           Manifold.batch_hull([Manifold.cube([W + 2 * c, L + 2 * c, 0.01], True).translate([0, 0, -0.005]),
                                Manifold.cube([W, L, 0.01], True).translate([0, 0, c])])
    cap = (cap + stem) - (cross + lead)
    return cap


def union(parts):
    return Manifold.batch_boolean([p for p in parts], OpType.Add)


def fit_test():
    """Four short stems with cross clearance -0.02 / +0.02 / +0.06 / +0.10 mm; 1-4 notches mark which."""
    parts = []
    for i, tol in enumerate((-0.02, 0.02, 0.06, 0.10)):
        L, W = CROSS_L + tol, CROSS_W + tol
        s = Manifold.cylinder(SOCKET_D + 1.2, STEM_D / 2, STEM_D / 2, 64)
        s = s + Manifold.cube([8, 8, 1.2], True).translate([0, 0, SOCKET_D + 0.6])
        s = s - union([Manifold.cube([L, W, SOCKET_D * 2], True), Manifold.cube([W, L, SOCKET_D * 2], True)])
        for k in range(i + 1):                                   # i+1 notches = which offset
            s = s - Manifold.cube([0.8, 1.2, 2], True).translate([-3.2 + 1.4 * k, 4.0, SOCKET_D + 1.2])
        parts.append(s.translate([i * 10.0, 0, 0]))
    bar = Manifold.cube([38, 2, 1.2]).translate([-4, 3.0, SOCKET_D])
    return union(parts + [bar])


RESIN_BED   = (143.0, 89.0)      # Anycubic Photon Mono 2 build plate (X x Y), mm
LIFT        = 5.0               # caps sit this high above the plate: room for the slicer's supports
SPARES      = {"saddle": 1, "thumb": 1}


def print_plate(caps, counts, spares=SPARES):
    """All caps (+ spares) tilted PRINT_TILT about X (glide edge down), stem-cavity open to the side so
    nothing cups resin, laid out in a grid centred on the Photon Mono 2 plate, LIFT mm up. Add supports
    in Photon Workshop / Lychee / Chitubox (light-medium, on the skirt edge and the underside only:
    never on the top surface)."""
    items = [k for k, n in counts.items() for _ in range(n + spares.get(k, 0))]
    cols = 6
    rows = -(-len(items) // cols)
    tilted = {k: caps[k].rotate([PRINT_TILT, 0, 0]) for k in caps}
    w = max(c.bounding_box()[3] - c.bounding_box()[0] for c in tilted.values()) + 4.0
    h = max(c.bounding_box()[4] - c.bounding_box()[1] for c in tilted.values()) + 5.0
    x0 = RESIN_BED[0] / 2 - (cols - 1) * w / 2; y0 = RESIN_BED[1] / 2 - (rows - 1) * h / 2
    parts = []
    for i, k in enumerate(items):
        c = tilted[k]; bb = c.bounding_box()
        c = c.translate([-(bb[0] + bb[3]) / 2 + x0 + (i % cols) * w, -(bb[1] + bb[4]) / 2 + y0 + (i // cols) * h, LIFT - bb[2]])
        parts.append(c)
    plate = union(parts)
    bb = plate.bounding_box()
    assert bb[0] >= 2 and bb[1] >= 2 and bb[3] <= RESIN_BED[0] - 2 and bb[4] <= RESIN_BED[1] - 2, "plate does not fit the Mono 2"
    return plate, dict(caps=len(items), grid=[cols, rows], footprint_mm=[round(bb[3] - bb[0], 1), round(bb[4] - bb[1], 1)],
                       height_mm=round(bb[5], 1), resin_ml=round(plate.volume() / 1000 * 1.15, 1))


def write_stl(man, path):
    import struct
    m = man.to_mesh()
    v = np.asarray(m.vert_properties)[:, :3].astype(np.float32); t = np.asarray(m.tri_verts)
    a, b, c = v[t[:, 0]], v[t[:, 1]], v[t[:, 2]]
    n = np.cross(b - a, c - a); ln = np.linalg.norm(n, axis=1, keepdims=True); n = n / np.where(ln == 0, 1, ln)
    rec = np.zeros(len(t), dtype=[("n", "<f4", 3), ("v", "<f4", (3, 3)), ("a", "<u2")])
    rec["n"] = n; rec["v"] = np.stack([a, b, c], 1)
    with open(path, "wb") as fh:
        fh.write(b"keycap".ljust(80, b" ")); fh.write(struct.pack("<I", len(t))); fh.write(rec.tobytes())


def check_on_keypad(caps):
    """Place the caps on the keypad and check travel clearance against neighbours and the case."""
    import keypad_v3 as kp
    F = kp.build_facets()
    keys = [f for f in F.values() if f.kind == "key"]
    zmin = min(f.place(kp.switch_below()).bounding_box()[2] for f in keys)
    F = kp.build_facets(kp.FLOOR_GAP - zmin)
    keys = [f for f in F.values() if f.kind == "key"]
    model, krep = kp.build(False)
    up = kp.BASE_T + kp.FOOT_H - kp.FOOT_RECESS
    case = model["case"]
    placed, swept, names = [], [], []
    by_kind = {}
    for f in keys:
        kind = "thumb" if f.name in THUMB_KEYS else ("homing" if f.name in HOMING_KEYS else "saddle")
        c = caps[kind].translate([0, 0, Z_STEM_BOTTOM])
        hull = Manifold.batch_hull([c, c.translate([0, 0, -TRAVEL])])
        placed.append(f.place(c).translate([0, 0, up])); swept.append(f.place(hull).translate([0, 0, up]))
        by_kind.setdefault(kind, []).append(placed[-1])
        names.append((f.name, kind))
    gaps = []
    for i in range(len(swept)):
        for j in range(i + 1, len(swept)):
            g = swept[i].min_gap(swept[j], 5.0)
            if g < 5.0: gaps.append((round(g, 2), names[i][0], names[j][0]))
    gaps.sort()
    rep = dict(tightest_cap_gaps_pressed=gaps[:6],
               cap_vs_case_pressed_mm3=round((union(swept) ^ case).volume(), 3),
               min_gap_cap_to_case_mm=round(min(s.min_gap(case, 5.0) for s in swept), 2),
               home_cap_top_above_desk=round(placed[[n for n, _ in names].index(f"K3{kp.HOME_ROW}")].bounding_box()[5], 1),
               variants={n: k for n, k in names})
    return {k: union(v) for k, v in by_kind.items()}, rep


if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    caps = {k: keycap(k) for k in ("saddle", "homing", "thumb")}
    rep = {}
    for k, m in caps.items():
        write_stl(m, os.path.join(OUT, f"cap_{k}.stl"))
        bb = m.bounding_box()
        rep[k] = dict(status=str(m.status()), genus=m.genus(), volume_mm3=round(m.volume(), 1),
                      size=[round(bb[3] - bb[0], 2), round(bb[4] - bb[1], 2), round(bb[5] - bb[2], 2)])
    write_stl(fit_test(), os.path.join(OUT, "stem_fit_test.stl"))
    placed, krep = check_on_keypad(caps)
    for k, m in placed.items():
        write_stl(m, os.path.join(OUT, f"preview_on_keypad_{k}.stl"))
    rep["keypad"] = krep
    rep["counts"] = {k: list(krep["variants"].values()).count(k) for k in caps}
    plate, rep["resin_plate"] = print_plate(caps, rep["counts"])
    write_stl(plate, os.path.join(OUT, "resin_plate_mono2.stl"))
    json.dump(rep, open(os.path.join(OUT, "report.json"), "w"), indent=1)
    print(json.dumps(rep, indent=1))
