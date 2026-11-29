#!/usr/bin/env python3
"""
Contoured columnar left-hand gaming keypad - v2 "floating" case.
17 keys (5 + 5 + 4 fingers, 3 thumb), 0.91" OLED, Cherry MX, hand-wired RP2040-Zero.

Key layout, thumb arc, OLED and controller placement are identical to v1. v2 changes the body:
  * smooth interpolated top surface between the key pads (no visible triangles)
  * smoothed outline (small notches filled, convex corners rounded) and a 3 mm rounded rim
  * lowered, sloped controller deck with a recessed accent-colour inlay
  * recessed OLED with a 45 deg chamfered frame and a 1 mm smoked window
  * walls stop 4.5 mm above the bottom plate; below them a translucent, inward-tapered
    glow ring carries an addressable LED strip (underglow) and gives a "floating" look
  * M3 self-tapping screws (no heat-set inserts), heads hidden under silicone bumpons
  * weight pockets in the bottom plate (steel shot + epoxy)
  * chamfered USB-C lead-in
  * v3.1: no palm rest (a separate project now: ../../palm-rest)

    pip install manifold3d triangle shapely numpy scipy
    python keypad_v3.py          # writes out/*.stl, out/report.json

Axes: +X toward the thumb (right), +Y away from the user, +Z up. Units: mm.
Model frame: z = 0 is the top face of the bottom plate.
"""
import json, math, os, struct, sys
import numpy as np
import triangle as tri
from shapely.geometry import Polygon, Point, box as sbox, MultiPoint
from shapely.geometry.polygon import orient
from shapely.ops import unary_union
from manifold3d import Manifold, CrossSection, OpType, JoinType

# =============================== PARAMETERS ===============================
PITCH      = 19.05
SHELL_T    = 4.0
HOLE       = 14.1
LIP_T      = 1.5
UNDERCUT   = 15.6

# --- finger well (unchanged from v1) --------------------------------------
ROW_ANGLE  = 16.0
ROW_PITCH  = 19.6
CAP_TOP    = 14.2
HOME_ROW   = 2
COLUMNS = {
    1: dict(x=-43.8, y=-17.0, z=5.0, splay=8.0,  roll=9.0),   # pinky
    2: dict(x=-21.8, y=-4.0,  z=1.5, splay=4.0,  roll=4.0),   # ring
    3: dict(x=0.0,   y=0.0,   z=0.0, splay=0.0,  roll=0.0),   # middle
    4: dict(x=20.2,  y=-5.0,  z=1.0, splay=0.0,  roll=-3.0),  # index
    5: dict(x=40.8,  y=-8.5,  z=3.5, splay=-3.0, roll=-8.0),  # index, inner
}
ROWS = {1: [1, 2, 3, 4, 5], 2: [1, 2, 3, 4, 5], 3: [1, 2, 3, 4]}

# --- thumb arc (unchanged) --------------------------------------------------
THUMB_PIVOT  = (23.3, -135.7)   # v3: fitted to the v7p thumb positions (tools/fit_thumbs.py)
THUMB_RADIUS = 85.0
THUMB_ANGLES = [88.3, 73.3, 58.3]  # v3 (v2: 97, 82, 67): row slopes down like v7p, keys still follow the arc
THUMB_Z      = -4.0
THUMB_PITCH  = 10.0

# --- OLED (unchanged placement) ----------------------------------------------
OLED_PCB    = (38.0, 12.0)
OLED_WINDOW = (25.0, 8.0)
OLED_WIN_DX = -1.5
OLED_POS    = (55.0, -29.5, 3.8)   # v3: right of K43, above the thumb row (v3: (52.5, -29, 0.5); v3.1 moved it out of the K43 / K52 corner)
OLED_PITCH  = 5.0       # v3.1 (v3: 15): flatter, so its edges meet K43 and K52 without a cliff
OLED_YAW    = -10.0      # v3: turn the OLED to follow the thumb row (deg, + = counter-clockwise)
OLED_ROLL   = 1.0       # v3.1: roll about the OLED's long axis' normal (deg, + = right end down)
OLED_SINK   = 1.5       # module sits this much deeper so the frame can be chamfered
ACRYLIC_T   = 1.0       # smoked window (laser-cut acrylic or 1 mm translucent print)
ACRYLIC_PAD = 2.5       # window overlap beyond the visible opening, each side
OLED_CLAMP_T = 2.0      # v3: printed clamp plate behind the OLED module
OLED_BOSS_R  = 2.9
PILOT_M25, SCREW_M25 = 2.2, 2.9   # the OLED clamp always uses M2.5 x 6 self-tapping screws

# --- deck over the controller bay (lowered + sloped in v2) -----------------
DECK_X      = (53.0, 76.0)
DECK_Y      = (-17.0, 25.0)
DECK_Z      = 2.2       # v3.1 (v2/v3: -9): the deck sits 1-3 mm below K51/K52 instead of 11-18 mm
DECK_PITCH  = 9.0       # v3.1 (v2/v3: 14) follows the K5x column's rise
DECK_ROLL   = 11.0      # v3.1: + = right (outer) edge down
INLAY_MARGIN, INLAY_T, INLAY_R, INLAY_CLEAR = 3.5, 1.2, 3.0, 0.15   # accent-colour deck inlay
BADGE       = ("GameKPD", "v8")   # name + revision on the inlay (None = plain inlay); font etc. in badge.py
BADGE_DEPTH = 0.6       # flush two-colour lettering depth (AMS lite)
BADGE_RAISE = 0.4       # raised-lettering height for the single-extruder variant

# --- whole-body attitude ------------------------------------------------------
TENT        = 8.0
FLOOR_GAP   = 3.5

# --- outline / walls / top surface -------------------------------------------
WALL_OUT    = 3.0       # wall centre-line distance outside the key frames (v1: 2.3)
WALL_R      = 1.6       # wall half thickness
RIM_R       = 3.0       # radius of the rounded top edge (v1 effectively 1.6)
FILL_R      = 6.0       # closes notches narrower than ~2x this in the outline
ROUND_R     = 3.0       # rounds convex outline corners
OUTLINE_STEP = 1.0      # wall sampling
WEB_STEP    = 0.8       # key-pad edge sampling for the smooth top surface
WEB_AREA    = 0.4       # max triangle area (mm^2) of the smooth top surface

# --- skirt / underglow ring ------------------------------------------------------
GLOW_H      = 4.5       # walls stop here; the translucent ring fills 0..GLOW_H
TAPER_IN    = 3.5       # how far the ring pulls in at the bottom (adaptive, never hits a switch)
TAPER_BLEND = 15.0      # taper fades to 0 over this distance near the controller corner
REVEAL      = 0.6       # ring face sits this far inside the wall -> shadow line
RING_T      = 2.0       # ring wall thickness at the bottom (inner face is vertical)
STRIP_W, STRIP_T = 5.0, 2.7   # FCOB strip 360 x 5 x 2.7 mm (v3: the case is laid out for the full depth)
STRIP_D     = STRIP_T
STRIP_SINK  = 0.5         # strip sits in a groove this deep in the base, so its 5 mm width ends at GLOW_H
THREAD_CLR  = 0.4         # min gap between the strip's back and a screw thread (M3 thread r = 1.5)
RELIEF_MAX  = 0.8         # deepest pocket allowed in the glow ring's inner face (ring is RING_T thick)
LED_PER_M   = 160         # user's FCOB addressable strip (2026-11-14; replaced the 60/m SK6812)
STRIP_LEN   = None        # v3.1: None = cut the strip to the full ring path (user has enough strip); or a length in mm
ZONE_MARGIN = 4.0       # around the controller: no taper, no ring, opaque wall

# --- base plate, screws, feet, weight -----------------------------------------
BASE_T      = 3.5       # v1: 2.5
BOSS_TARGETS = [(-36, 20), (-54, -5), (-50, -32), (73, -40), (35, 25)]   # wall bosses (snap to nearest free spot)
PILLARS      = [(32.5, -40.5)]     # v1's (57,-11) post sits under the lowered deck: dropped
# v3 fasteners. "m25_selftap" (default): M2.5 pan-head self-tapping screws straight into the case bosses.
# "m3_heatset": the Bluetooth boombox hardware - M3 heat-set inserts (4.0 mm hole, 5.5 mm deep) + M3 machine screws.
FASTENER = os.environ.get("KP_FASTENER", "m25_selftap")
_FAST = {
    #               boss D, pilot/insert hole D, depth, clearance D, head D, head H, thread r, label
    "m25_selftap": (6.4,    2.2,                 7.0,   2.9,         5.0,    1.9,    1.25, "M2.5 pan-head self-tapping (PT / DIN 7981 style)"),
    "m3_heatset":  (7.2,    4.0,                 5.5,   3.4,         6.2,    2.3,    2.0,  "M3 pan-head machine screw into M3 heat-set inserts (4.0 x 5.5 mm, as the boombox)"),
}[FASTENER]
BOSS_D, BOSS_H = _FAST[0], 8.5
PILOT_D, PILOT_DEPTH = _FAST[1], _FAST[2]
TONGUE_W, TONGUE_H, GROOVE_CLR = 1.0, 0.7, 0.15   # ring registration tongues (top and bottom)
WIRE_GAP    = 3.0       # bosses stay this far below any switch (room for diodes / wires)
SCREW_D, HEAD_D, HEAD_H = _FAST[3], _FAST[4], _FAST[5]   # pan-head screw seats in a flat counterbore
THREAD_R    = _FAST[6]  # outer radius of whatever is in the boss (thread or insert knurl)
# v3: boss centre this far in from the ring's inner face, so the 2.7 mm strip passes the screw with
# >= 0.5 mm to spare and no pocket in the ring (v2 used 0.3 + BOSS_D / 2 and pocketed the ring)
BOSS_INSET  = max(0.3 + BOSS_D / 2, STRIP_D + 0.3 + 0.5 + SCREW_D / 2)
FOOT_D, FOOT_RECESS, FOOT_H = 12.7, 1.0, 3.5      # 3M SJ5302-style bumpons
WEIGHT_FLOOR, WEIGHT_RIB, WEIGHT_CELL = 1.0, 1.6, 22.0
FILL_DENSITY = 5.0      # g/cm^3, steel BBs + epoxy

# --- RP2040-Zero (unchanged) ----------------------------------------------------
MCU_L, MCU_W, MCU_T = 23.5, 18.0, 1.0
USB_W, USB_H = 8.94, 3.16
MCU_FACE_Z  = 6.1
MCU_SIDE_GAP = 4.5
USB_ZONE_HW = 11.0      # v3: half-width of the opaque wall section round the USB opening
MCU_STOP_W  = 3.0       # v3: width of each far-end corner backstop
MCU_CLR     = 0.4       # v3: slot is this much longer than the board
MCU_WIRE_L  = 10.0      # v3: open space past the board's far end for the wires on its end pads (GP9-GP13)
USB_CHAMFER = 1.5

# ===========================================================================

OUT = os.environ.get("KP_OUT") or os.path.join(os.path.dirname(os.path.abspath(__file__)), "out")
EPS = 0.3


def T(x=0, y=0, z=0):
    m = np.eye(4); m[:3, 3] = (x, y, z); return m
def RX(d):
    a = math.radians(d); c, s = math.cos(a), math.sin(a)
    m = np.eye(4); m[1, 1], m[1, 2], m[2, 1], m[2, 2] = c, -s, s, c; return m
def RY(d):
    a = math.radians(d); c, s = math.cos(a), math.sin(a)
    m = np.eye(4); m[0, 0], m[0, 2], m[2, 0], m[2, 2] = c, s, -s, c; return m
def RZ(d):
    a = math.radians(d); c, s = math.cos(a), math.sin(a)
    m = np.eye(4); m[0, 0], m[0, 1], m[1, 0], m[1, 1] = c, -s, s, c; return m
def xf(man, M):
    return man.transform(np.ascontiguousarray(M[:3, :]))
def box(x0, x1, y0, y1, z0, z1):
    return Manifold.cube([x1 - x0, y1 - y0, z1 - z0]).translate([x0, y0, z0])
def union(parts):
    parts = [p for p in parts if p is not None]
    return Manifold.batch_boolean(parts, OpType.Add) if parts else Manifold()
def cyl(c, z0, z1, r, seg=32):
    return Manifold.cylinder(z1 - z0, r, r, seg).translate([c[0], c[1], z0])
def hcyl(p, d, z, r, t0, t1, seg=32):
    """Horizontal cylinder along unit 2D direction d, from p+d*t0 to p+d*t1, at height z."""
    th = math.degrees(math.atan2(d[1], d[0])) - 90
    M = T(p[0] + d[0] * t0, p[1] + d[1] * t0, z) @ RZ(th) @ RX(-90)
    return xf(Manifold.cylinder(t1 - t0, r, r, seg), M)
def smoothstep(x):
    x = np.clip(x, 0, 1); return x * x * (3 - 2 * x)
def circ_smooth(v, k):
    w = np.exp(-0.5 * (np.arange(-2 * k, 2 * k + 1) / k) ** 2); w /= w.sum()
    vv = np.concatenate([v[-2 * k:], v, v[:2 * k]])
    return np.convolve(vv, w, "valid")
def circ_min(v, k):
    return np.min([np.roll(v, s) for s in range(-k, k + 1)], axis=0)
def ring_normals(P):
    t = np.roll(P, -1, 0) - np.roll(P, 1, 0); t /= np.linalg.norm(t, axis=1, keepdims=True)
    return np.stack([t[:, 1], -t[:, 0]], 1)          # outward for a CCW loop
def largest(g):
    if g.geom_type == "MultiPolygon":
        g = max(g.geoms, key=lambda p: p.area)
    return orient(g, 1.0)
def resample(poly, step):
    ring = poly.exterior; L = ring.length; n = max(int(L / step), 16)
    return np.array([ring.interpolate(L * i / n).coords[0] for i in range(n)])
def cs_from(poly):
    poly = orient(poly, 1.0)
    rings = [np.asarray(poly.exterior.coords)[:-1].tolist()] + \
            [np.asarray(h.coords)[:-1].tolist() for h in poly.interiors]
    return CrossSection(rings)
def extrude_poly(g, z0, z1):
    geoms = g.geoms if hasattr(g, "geoms") else [g]
    return union([Manifold.extrude(cs_from(p), z1 - z0).translate([0, 0, z0])
                  for p in geoms if p.area > 0.5])
def hits(a, b):
    return (a ^ b).volume() > 1e-6


class Facet:
    """A flat pad of the top shell (a key seat, the OLED bezel or the deck)."""
    def __init__(self, name, w, h, M, kind, mids=None):
        self.name, self.w, self.h, self.M, self.kind = name, w, h, M, kind
        hx, hy = w / 2 - EPS, h / 2 - EPS
        mids = mids or {}
        loop = [("BL", (-hx, -hy))]
        loop += [(f"B{i}", (-hx + 2 * hx * f, -hy)) for i, f in enumerate(mids.get("B", []))]
        loop += [("BR", (hx, -hy))]
        loop += [(f"R{i}", (hx, -hy + 2 * hy * f)) for i, f in enumerate(mids.get("R", []))]
        loop += [("TR", (hx, hy))]
        loop += [(f"T{i}", (hx - 2 * hx * f, hy)) for i, f in enumerate(mids.get("T", []))]
        loop += [("TL", (-hx, hy))]
        loop += [(f"L{i}", (-hx, hy - 2 * hy * f)) for i, f in enumerate(mids.get("L", []))]
        self.loop = loop
        self.posts = dict(loop)
    def pt(self, x, y, z=0.0):
        return (self.M @ np.array([x, y, z, 1.0]))[:3]
    def post(self, n):
        x, y = self.posts[n]
        return self.pt(x, y, 0.0), self.pt(x, y, -SHELL_T)
    def solid(self):
        return xf(Manifold.cube([self.w, self.h, SHELL_T], True).translate([0, 0, -SHELL_T / 2]), self.M)
    def place(self, man):
        return xf(man, self.M)
    def samples(self, step):
        L = [np.array(p) for _, p in self.loop]; out = []
        for a, b in zip(L, L[1:] + L[:1]):
            k = max(1, int(math.ceil(np.linalg.norm(b - a) / step)))
            out += [a + (b - a) * s / k for s in range(k)]
        return np.array(out)


def build_facets(lift=0.0):
    G = T(0, 0, lift) @ RY(-TENT)
    rc = (ROW_PITCH / 2) / math.sin(math.radians(ROW_ANGLE / 2))
    rr = rc + CAP_TOP
    F = {}
    for r, cols in ROWS.items():
        for c in cols:
            p = COLUMNS[c]
            M = (G @ T(p["x"], p["y"], p["z"]) @ RZ(p["splay"]) @ RY(p["roll"])
                 @ T(0, 0, rr) @ RX(ROW_ANGLE * (HOME_ROW - r)) @ T(0, 0, -rr))
            F[f"K{c}{r}"] = Facet(f"K{c}{r}", PITCH, PITCH, M, "key")
    for i, ang in enumerate(THUMB_ANGLES, 1):
        a = math.radians(ang)
        px = THUMB_PIVOT[0] + THUMB_RADIUS * math.cos(a)
        py = THUMB_PIVOT[1] + THUMB_RADIUS * math.sin(a)
        M = G @ T(px, py, THUMB_Z) @ RZ(ang - 90) @ RX(THUMB_PITCH)
        F[f"T{i}"] = Facet(f"T{i}", PITCH, PITCH, M, "key")
    M = G @ T(*OLED_POS) @ RZ(OLED_YAW) @ RY(OLED_ROLL) @ RX(OLED_PITCH)
    F["OLED"] = Facet("OLED", OLED_PCB[0] + 4.4, OLED_PCB[1] + 4.4, M, "oled",
                      mids={"T": [0.5], "B": [0.33, 0.66]})
    w, h = DECK_X[1] - DECK_X[0], DECK_Y[1] - DECK_Y[0]
    M = G @ T(sum(DECK_X) / 2, sum(DECK_Y) / 2, DECK_Z) @ RY(DECK_ROLL) @ RX(DECK_PITCH)
    F["DECK"] = Facet("DECK", w, h / math.cos(math.radians(DECK_PITCH)), M, "deck",
                      mids={"L": [0.33, 0.66], "B": [0.5]})
    return F


PERIMETER = [
    ("K11", "TL"), ("K11", "BL"), ("K12", "TL"), ("K12", "BL"), ("K13", "TL"), ("K13", "BL"),
    ("K13", "BR"), ("K23", "BL"), ("K23", "BR"), ("K33", "BL"), ("K33", "BR"), ("K43", "BL"),
    ("T1", "TL"), ("T1", "BL"), ("T1", "BR"), ("T2", "BL"), ("T2", "BR"), ("T3", "BL"),
    ("T3", "BR"), ("T3", "TR"), ("OLED", "BR"), ("OLED", "TR"), ("DECK", "BR"), ("DECK", "TR"),
    ("DECK", "TL"), ("K51", "TR"), ("K51", "TL"), ("K41", "TR"), ("K41", "TL"), ("K31", "TR"),
    ("K31", "TL"), ("K21", "TR"), ("K21", "TL"), ("K11", "TR"),
]


def cap_solid(pressed_sweep=False):
    def sq(s, z):
        return [[x * s / 2, y * s / 2, z] for x in (-1, 1) for y in (-1, 1)]
    pts = sq(18.2, 6.6) + sq(12.7, CAP_TOP)
    if pressed_sweep:
        pts += sq(18.2, 2.6)
    return Manifold.hull_points(np.array(pts, float))
def switch_solid():
    return union([box(-7, 7, -7, 7, -5.0, 0), box(-6.5, 6.5, -6.5, 6.5, -8.5, -5.0),
                  box(-7.8, 7.8, -7.8, 7.8, 0, 6.2)])
def switch_below():
    return box(-7.2, 7.2, -7.2, 7.2, -8.5, 0)


def miter_offset(P, d):
    n = len(P); out = []
    for i in range(n):
        a, b, c = P[i - 1], P[i], P[(i + 1) % n]
        e1, e2 = b - a, c - b
        n1 = np.array([e1[1], -e1[0]]) / np.linalg.norm(e1)
        n2 = np.array([e2[1], -e2[0]]) / np.linalg.norm(e2)
        k = max(1.0 + n1 @ n2, 0.45)
        out.append(b + d * (n1 + n2) / k)
    return np.array(out)


def z_on_loop(Q, P3):
    """Height of the nearest point (in plan) on the closed 3D polyline P3, for each Q."""
    best = np.full(len(Q), np.inf); z = np.zeros(len(Q))
    for a, b in zip(P3, np.roll(P3, -1, 0)):
        ab = b[:2] - a[:2]
        t = np.clip(((Q - a[:2]) @ ab) / max(ab @ ab, 1e-9), 0, 1)
        d = np.linalg.norm(Q - (a[:2] + t[:, None] * ab), axis=1)
        m = d < best; best[m] = d[m]; z[m] = (a[2] + t * (b[2] - a[2]))[m]
    return z



FAIR_DIP    = 0.3       # v3.1: the web may sag at most ~this far below the dip-free (harmonic) surface
FAIR_BUMP   = 0.8       # ... and rise at most ~this far above it
FAIR_SMOOTH = 30         # Taubin smoothing passes after the solve


def fair_surface(P, tris, fixed, zfix, rows):
    """Heights for the free vertices of a plan-view triangulation: minimum bending energy (discrete
    thin plate: sum over `rows` of the squared cotangent Laplacian / vertex area). The key pads are part of
    the triangulation with their vertices fixed on the pad planes, so the Laplacian rows at a pad's edge
    reach into the pad and the web leaves every pad tangentially. Rim vertices are fixed but have no row
    (free slope there). The result is clamped smoothly to the harmonic (membrane) solution, which can't
    dip or bump (maximum principle), so the plate can't overshoot into a pit."""
    from scipy.sparse import coo_matrix, diags
    from scipy.sparse.linalg import spsolve
    n = len(P)
    def cr(a, b): return a[0] * b[1] - a[1] * b[0]
    I, J, W, area = [], [], [], np.zeros(n)
    for t in tris:
        p = P[t]
        area[t] += abs(cr(p[1] - p[0], p[2] - p[0])) / 6.0
        for a in range(3):
            i, j, o = t[(a + 1) % 3], t[(a + 2) % 3], t[a]
            u, v = P[i] - P[o], P[j] - P[o]
            w = 0.5 * (u @ v) / max(abs(cr(u, v)), 1e-12)
            I += [i, j, i, j]; J += [j, i, i, j]; W += [w, w, -w, -w]
    C = coo_matrix((W, (I, J)), shape=(n, n)).tocsr()          # C @ z ~ area * Laplacian(z)
    u_, f_, r_ = np.where(~fixed)[0], np.where(fixed)[0], np.where(rows)[0]
    zf = zfix[f_]
    Cr = C[r_, :]
    K = (Cr.T @ diags(1.0 / np.maximum(area[r_], 1e-9)) @ Cr).tocsr()
    zb = spsolve(K[u_][:, u_].tocsc(), -(K[u_][:, f_] @ zf))
    zh = spsolve(C[u_][:, u_].tocsc(), -(C[u_][:, f_] @ zf))         # harmonic: no dips, no bumps
    def sp(x, s=0.15): return s * np.logaddexp(0.0, x / s)          # softplus: ~0 until x > 0
    z = zb + sp((zh - FAIR_DIP) - zb) - sp(zb - (zh + FAIR_BUMP))
    out = np.array(zfix, float); out[u_] = z
    # light Taubin smoothing of the free heights (removes triangle-scale ripple, keeps the shape)
    dg = -C.diagonal(); dg[dg == 0] = 1                    # cotangent weights: planes stay planes
    for _ in range(FAIR_SMOOTH):
        for lam in (0.5, -0.53):
            out[u_] += lam * (C @ out)[u_] / dg[u_]
    fair_surface.debug = dict(zb=zb, zh=zh, u=u_)
    return out


def build(verbose=True):
    rep = {}
    # ---- place the facets, then lift everything so the lowest switch clears the floor
    F = build_facets()
    keys = [f for f in F.values() if f.kind == "key"]
    zmin = min(f.place(switch_below()).bounding_box()[2] for f in keys)
    F = build_facets(FLOOR_GAP - zmin)
    keys = [f for f in F.values() if f.kind == "key"]
    sw_keep = union([f.place(switch_below()) for f in keys])

    # ---- original perimeter (key-frame corners) and the v1 wall line
    idx, top = {}, []
    for f in F.values():
        for n in f.posts:
            idx[(f.name, n)] = len(top); top.append(f.post(n)[0])
    top = np.array(top)
    per = [idx[p] for p in PERIMETER]
    P3 = top[per]
    W0 = miter_offset(P3[:, :2], WALL_OUT + EPS)

    # ---- controller bay, located from the straight back / right walls
    iTR = PERIMETER.index(("DECK", "TR"))
    y_in = W0[iTR][1] - WALL_R
    x_in = W0[iTR][0] - WALL_R
    bx1 = x_in - MCU_SIDE_GAP; bx0 = bx1 - MCU_W; bxc = (bx0 + bx1) / 2
    by1 = y_in; by0 = by1 - MCU_L - MCU_CLR
    zs = MCU_FACE_Z
    conn_c = zs - MCU_T - USB_H / 2
    mcu_add = [
        box(bx0 - 1.5, x_in + 1.0, by0 - 2.2, y_in + 1.0, zs, zs + 2.2),
        # v3: corner backstops at the far end take the USB-C insertion force; the 12 mm between
        # them stays open for the wires on the end pads
        box(bx0, bx0 + MCU_STOP_W, by0 - 2.2, by0 - 0.2, zs - 1.4, zs + 0.1),
        box(bx1 - MCU_STOP_W, bx1, by0 - 2.2, by0 - 0.2, zs - 1.4, zs + 0.1),
        box(bx1 + 0.15, bx1 + 1.5, by1 - 2.6, by1 - 0.3, zs - 1.1, zs + 0.1),
        box(bx1 + 0.15, bx1 + 1.5, by0 + 0.4, by0 + 2.6, zs - 1.1, zs + 0.1),
        box(bx0 - 1.5, bx0 - 0.15, by0 + 0.4, by0 + 2.6, zs - 1.1, zs + 0.1),
    ]
    y_out = y_in + 2 * WALL_R
    relief = (bxc - 6.6, bxc + 6.6, 0.0, conn_c + 3.6)
    c = USB_CHAMFER
    mcu_cut = [
        box(relief[0], relief[1], y_in + 0.8, y_out + 1, relief[2], relief[3]),
        box(bxc - USB_W / 2 - 0.25, bxc + USB_W / 2 + 0.25, y_in - 0.5, y_in + 1.0, 0.0, zs - MCU_T + 0.2),
        Manifold.hull_points(np.array(                                    # chamfered lead-in
            [[x, y_out - c, z] for x in relief[:2] for z in relief[2:]] +
            [[x, y_out + 0.6, z] for x in (relief[0] - c - 0.6, relief[1] + c + 0.6)
             for z in (relief[2], relief[3] + c + 0.6)])),
    ]
    mcu_keep = box(bx0 - 3, x_in, by0 - MCU_WIRE_L, y_in, 0, zs + 2.2)
    wire_zone = box(bx0 + MCU_STOP_W + 0.2, bx1 - MCU_STOP_W - 0.2, by0 - MCU_WIRE_L, by0, 0.0, zs - 0.05)
    mcu_board = union([box(bx0, bx1, by0, by1, zs - MCU_T, zs),
                       box(bxc - USB_W / 2, bxc + USB_W / 2, by1 - 6.3, by1 + 1.0, conn_c - USB_H / 2, conn_c + USB_H / 2),
                       box(bxc - 3.5, bxc + 3.5, by0 + 6, by0 + 13, zs - MCU_T - 0.9, zs - MCU_T)])
    # v3: the opaque (unlit) wall section only spans the USB opening on the back wall, so the ring
    # glows along the whole right side (v2 blanked the full controller corner)
    zone = sbox(bxc - USB_ZONE_HW, by1 - 6.0, bxc + USB_ZONE_HW, y_in + 40)
    zone_prism = box(*zone.bounds[0::2], *zone.bounds[1::2], -BASE_T - 1, GLOW_H + 0.01)

    # ---- OLED pocket: module sunk OLED_SINK deeper, chamfered frame, smoked window
    oled = F["OLED"]
    g = -1.0 - OLED_SINK                                  # glass top in the facet frame
    pw, ph = OLED_PCB[0] + 0.6, OLED_PCB[1] + 0.6
    wx0, wx1 = OLED_WIN_DX - OLED_WINDOW[0] / 2, OLED_WIN_DX + OLED_WINDOW[0] / 2
    wy = OLED_WINDOW[1] / 2
    fz = g + ACRYLIC_T                                    # frame floor = acrylic top
    ax0, ax1, ay = wx0 - ACRYLIC_PAD, wx1 + ACRYLIC_PAD, wy + ACRYLIC_PAD
    frame = Manifold.hull_points(np.array(
        [[x, y, fz - 0.01] for x in (wx0, wx1) for y in (-wy, wy)] +
        [[x, y, 0.5] for x in (wx0 + fz - 0.5, wx1 - fz + 0.5) for y in (-wy + fz - 0.5, wy - fz + 0.5)]))
    oled_cut = [oled.place(box(-pw / 2, pw / 2, -ph / 2, ph / 2, -SHELL_T - 6, g)),
                oled.place(box(ax0 - 0.1, ax1 + 0.1, -ay - 0.1, ay + 0.1, g - 0.1, fz)),
                oled.place(frame)]
    oled_board = oled.place(union([box(-19, 19, -6, 6, -3.6, -2.4), box(-17, 13, -5.75, 5.75, -2.4, -1.0)])
                            .translate([0, 0, -OLED_SINK]))
    oled_keep = oled.place(box(-pw / 2, pw / 2, -ph / 2, ph / 2, -8 - OLED_SINK, 0))
    oled_window = oled.place(box(ax0, ax1, -ay, ay, g, fz))

    # ---- switch cut-outs and soldering keep-outs
    cutter = union([box(-HOLE / 2, HOLE / 2, -HOLE / 2, HOLE / 2, -SHELL_T - 1, 1),
                    box(-UNDERCUT / 2, UNDERCUT / 2, -UNDERCUT / 2, UNDERCUT / 2, -9.0, -LIP_T)])
    sw_cut = [f.place(cutter) for f in keys]
    def pin_column(f):          # soldering access: pins + diode pads, straight down to the floor
        m = f.place(box(-4.5, 4.5, -4.5, 4.5, -8.5, -8.4)).to_mesh()
        v = np.asarray(m.vert_properties)[:, :3]
        return Manifold.hull_points(np.vstack([v, v * [1, 1, 0]]))
    wiring = union([f.place(box(-7.2, 7.2, -7.2, 7.2, -8.5 - WIRE_GAP, 0)) for f in keys])
    blocked = union([wiring, mcu_keep, oled_keep] + [pin_column(f) for f in keys])

    # ---- smoothed outline: fill small notches, round convex corners
    fpolys = [Polygon([f.post(n)[0][:2] for n, _ in f.loop]) for f in F.values()]
    Wpoly = Polygon(W0).buffer(0)
    Spoly = largest(Wpoly.buffer(FILL_R, 64).buffer(-FILL_R, 64).buffer(-ROUND_R, 64).buffer(ROUND_R, 64))
    Sin_poly = largest(Spoly.buffer(-(RIM_R - WALL_R), 64))
    for fp, f in zip(fpolys, F.values()):
        assert Sin_poly.contains(fp), f"smoothed outline cuts into {f.name}; reduce ROUND_R"
    Si = resample(Sin_poly, OUTLINE_STEP)                 # rim apex line
    nrm = ring_normals(Si)
    S = Si + nrm * (RIM_R - WALL_R)                       # wall centre line
    nS = len(S)
    KW = max(1, round(2.0 / OUTLINE_STEP))                # v3.1: smoothing windows in samples per 2 mm
    zt = circ_smooth(z_on_loop(Si, P3), 2 * KW)           # rim height follows the old perimeter

    # ---- smooth top surface between the pads (v3.1: thin-plate fairing; v2/v3 used Clough-Tocher, which
    # overshot on the steep, narrow gaps and left crinkled "fractal" facets and a dip under the OLED)
    V, VAL, SEG, regions = [], [], [], []
    flist = list(F.values())
    for fi, f in enumerate(flist):
        P = f.samples(WEB_STEP); i0 = len(V)
        for x, y in P:
            t = f.pt(x, y, 0)
            V.append(t[:2]); VAL.append(t[2])
        SEG += [(i0 + k, i0 + (k + 1) % len(P)) for k in range(len(P))]
        regions.append([*f.pt(0, 0, 0)[:2], fi + 1, 0])
    i_rim = len(V)
    for (x, y), z in zip(Si, zt):
        V.append([x, y]); VAL.append(z)
    SEG += [(i_rim + k, i_rim + (k + 1) % nS) for k in range(nS)]
    V, VAL = np.array(V, float), np.array(VAL, float)
    tt = tri.triangulate({"vertices": V, "segments": np.array(SEG), "regions": np.array(regions)},
                         f"pq25a{WEB_AREA}AY")
    NV, TR = tt["vertices"], tt["triangles"]
    assert np.allclose(NV[:len(V)], V), "outline and pads intersect in plan view"
    reg = tt["triangle_attributes"][:, 0].round().astype(int)
    nN = len(NV)
    zall = np.zeros(nN); fixed = np.zeros(nN, bool)
    zall[:len(V)] = VAL; fixed[:len(V)] = True
    for fi, f in enumerate(flist):                       # pad vertices sit on their pad's plane
        vi = np.unique(TR[reg == fi + 1])
        nz_, o_ = f.M[:3, 2], f.M[:3, 3]
        zall[vi] = o_[2] - (nz_[0] * (NV[vi, 0] - o_[0]) + nz_[1] * (NV[vi, 1] - o_[1])) / nz_[2]
        fixed[vi] = True
    rows = np.zeros(nN, bool); rows[np.unique(TR[reg == 0])] = True    # every vertex touching the web ...
    rows[i_rim:len(V)] = False                                            # ... except the rim (free slope)
    zall = fair_surface(NV, TR, fixed, zall, rows)
    assert not np.isnan(zall).any()
    # keep only the web triangles, re-indexed
    tw = TR[reg == 0]
    keep = np.unique(tw); remap = -np.ones(nN, int); remap[keep] = np.arange(len(keep))
    wtop = np.column_stack([NV[keep], zall[keep]])
    tt = dict(triangles=remap[tw])
    n_input = int((keep < len(V)).sum())
    # Underside = top pushed SHELL_T along the surface normal (area-weighted vertex normals).
    # A straight-down offset left steep slopes (deck -> inner index keys, K43 -> T1) under 1 mm
    # thick, and those printed with gaps. Pockets, OLED, bay and strip clearances are cut afterwards.
    tris = tt["triangles"]
    fa, fb, fc = wtop[tris[:, 0]], wtop[tris[:, 1]], wtop[tris[:, 2]]
    fn = np.cross(fb - fa, fc - fa); fn[fn[:, 2] < 0] *= -1
    vn = np.zeros_like(wtop)
    for k in range(3):
        np.add.at(vn, tris[:, k], fn)
    vn /= np.linalg.norm(vn, axis=1, keepdims=True)
    # on creases the averaged normal leans away from some faces: lengthen the offset there so every
    # adjacent face keeps the full SHELL_T (capped at 2.5x for very sharp folds)
    fu = fn / np.linalg.norm(fn, axis=1, keepdims=True)
    mind = np.ones(len(wtop))
    for k in range(3):
        np.minimum.at(mind, tris[:, k], np.einsum("ij,ij->i", vn[tris[:, k]], fu))
    wbot = wtop - vn * (SHELL_T / np.clip(mind, 0.55, 1.0))[:, None]   # v3.1: cap 1.8x (was 2.5x)
    build.web_debug = dict(top=wtop, bot=wbot, tris=tt["triangles"], n_input=n_input)
    web = [Manifold.hull_points(np.vstack([wtop[t3], wbot[t3]])) for t3 in tt["triangles"]]
    # v3.1: nothing may stand above the smooth top surface (pad-plate overhangs on falling edges, an
    # underside poking out through the far side of a narrow pit). Not near the rim, whose rounded crest
    # is meant to rise above the web.
    rim_line = Polygon(Si).exterior
    above = [Manifold.hull_points(np.vstack([wtop[t3], wtop[t3] + [0, 0, 60]])) for t3 in tt["triangles"]
             if rim_line.distance(Point(wtop[t3][:, :2].mean(0))) > 2 * RIM_R + 1.0]
    above_web = union(above)
    rep["web_triangles"] = len(tt["triangles"])

    # ---- skirt taper: full in the open, zero near the controller, reduced where a switch is close
    dz = np.array([zone.distance(Point(p)) for p in S])
    in_zone = dz < 1e-6
    taper = TAPER_IN * smoothstep(dz / TAPER_BLEND)
    reveal = REVEAL * np.clip(dz / 3.0, 0, 1)
    def strip_c(i, tp):
        return S[i] - nrm[i] * tp + nrm[i] * (WALL_R - REVEAL - RING_T - STRIP_T / 2)
    for i in range(nS):
        if in_zone[i]: continue
        while taper[i] > 0:
            col = cyl(strip_c(i, taper[i]), 0, STRIP_W + 0.3, STRIP_T / 2 + 0.5, 12)
            if not hits(col, sw_keep): break
            taper[i] = max(taper[i] - 0.5, 0)
    taper = circ_smooth(circ_min(taper, 3 * KW), 2 * KW)
    taper[in_zone] = 0
    foot = S - nrm * taper[:, None]

    # ---- rim + upper walls (case, z >= GLOW_H)
    sph = [Manifold.sphere(RIM_R, 40).translate([Si[i][0], Si[i][1], zt[i] - RIM_R]) for i in range(nS)]
    knee = [cyl(S[i], GLOW_H, GLOW_H + 0.01, WALL_R, 32) for i in range(nS)]
    walls = []
    for i in range(nS):
        j = (i + 1) % nS
        walls.append(Manifold.batch_hull([sph[i], sph[j], knee[i], knee[j]]))

    # ---- glow ring (translucent) and the opaque wall band at the controller corner (base)
    ring_segs, strip_segs, band_segs = [], [], []
    def ring_pts(i):
        o = WALL_R - reveal[i]
        ob, ot = foot[i] + nrm[i] * o, S[i] + nrm[i] * o
        ib = foot[i] + nrm[i] * (o - RING_T)
        return [[*ob, 0], [*ot, GLOW_H], [*ib, 0], [*ib, GLOW_H]]
    for i in range(nS):
        j = (i + 1) % nS
        if in_zone[i] and in_zone[j]:
            band_segs.append(Manifold.batch_hull([cyl(S[i], -0.1, GLOW_H, WALL_R, 16), cyl(S[j], -0.1, GLOW_H, WALL_R, 16)]))
            continue
        ring_segs.append(Manifold.hull_points(np.array(ring_pts(i) + ring_pts(j))))
        if in_zone[i] or in_zone[j]:
            band_segs.append(Manifold.batch_hull([cyl(S[i], -0.1, GLOW_H, WALL_R, 16), cyl(S[j], -0.1, GLOW_H, WALL_R, 16)]))
    zone_tall = box(*zone.bounds[0::2], *zone.bounds[1::2], -20, 80)
    def band_seg(i, j, a0, a1, z0, z1, base_pt):   # strip between offsets a0..a1 along the normal
        pts = []
        for k in (i, j):
            b_ = base_pt[k]
            pts += [[*(b_ + nrm[k] * a), z] for a in (a0, a1) for z in (z0, z1)]
        return Manifold.hull_points(np.array(pts))
    tongue_segs, groove_c, groove_b = [], [], []
    for i in range(nS):
        j = (i + 1) % nS
        if in_zone[i] and in_zone[j]: continue
        ib = WALL_R - REVEAL - RING_T                    # ring inner face, relative to foot
        tongue_segs.append(band_seg(i, j, ib + 0.4, ib + 0.4 + TONGUE_W, -TONGUE_H, 0.01, foot))
        groove_b.append(band_seg(i, j, ib + 0.4 - GROOVE_CLR, ib + 0.4 + TONGUE_W + GROOVE_CLR, -TONGUE_H - 0.1, 0.01, foot))
        tongue_segs.append(band_seg(i, j, -0.6, -0.6 + TONGUE_W, GLOW_H - 0.01, GLOW_H + TONGUE_H, S))
        groove_c.append(band_seg(i, j, -0.6 - GROOVE_CLR, -0.6 + TONGUE_W + GROOVE_CLR, GLOW_H - 1, GLOW_H + TONGUE_H + 0.1, S))
    ring = union(ring_segs + tongue_segs) - zone_tall
    ring = max(ring.decompose(), key=lambda m: m.volume())
    ring_groove_case = union(groove_c) - zone_tall
    ring_groove_base = union(groove_b) - zone_tall
    band = union(band_segs) ^ zone_prism

    # ---- screw bosses: walk just inside the glow ring, keep spots that clear everything
    shell = union([f.solid() for f in F.values()] + web)
    inner = Polygon(foot + nrm * (WALL_R - reveal - RING_T)[:, None]).buffer(0)
    g0 = GLOW_H
    cands = []
    for i in range(nS):
        for s in (0.0, 0.5):
            j = (i + 1) % nS
            p = S[i] * (1 - s) + S[j] * s; n_ = nrm[i] * (1 - s) + nrm[j] * s; n_ /= np.linalg.norm(n_)
            tp = taper[i] * (1 - s) + taper[j] * s
            if in_zone[i] and in_zone[j]:
                cc = p - n_ * (WALL_R + BOSS_D / 2 - 1.3)
            else:
                ring_in = p - n_ * tp + n_ * (WALL_R - REVEAL - RING_T)
                cc = ring_in - n_ * BOSS_INSET
            if not inner.contains(Point(cc).buffer(BOSS_D / 2 - 1.4)): continue
            colm = cyl(cc, 0, GLOW_H + BOSS_H, BOSS_D / 2 + 0.6, 24)
            gus = Manifold.batch_hull([cyl(cc, g0, g0 + 4, BOSS_D / 2, 24), cyl(p, g0, g0 + 4, WALL_R, 12)])
            if not hits(colm + gus, blocked):
                cands.append((cc, p))
    cpts = np.array([c[0] for c in cands])
    bosses, gussets, skipped = [], [], []
    for tx, ty in BOSS_TARGETS:
        d = np.linalg.norm(cpts - [tx, ty], axis=1)
        if d.min() > 15:
            skipped.append((tx, ty)); continue
        cc, p = cands[int(np.argmin(d))]
        bosses.append(cc)
        gussets.append(Manifold.batch_hull([cyl(cc, g0, g0 + 4, BOSS_D / 2, 32), cyl(p, g0, g0 + 4, WALL_R, 16)]))
    rep["bosses_skipped"] = skipped
    def top_above(c_):          # top-surface height of the shell straight above a point
        hit = cyl(c_, 0, 80, 0.3, 8) ^ shell
        return hit.bounding_box()[5] if hit.volume() > 1e-9 else 99.0
    case_bosses = [cyl(c_, GLOW_H, min(GLOW_H + BOSS_H, top_above(c_) - 0.8), BOSS_D / 2) for c_ in bosses] + gussets
    # LED strip on the inside of the ring, one continuous run past the bosses: the base standoffs
    # are notched for it (below), the case bosses already clear it above GLOW_H
    # Where a screw is too close for the full strip depth, the strip bows out into a shallow pocket in
    # the ring's inner face (fading over ~10 mm either side, which the strip bends through easily).
    def strip_f0(i):            # centre line of the fitted (STRIP_D deep) strip, against the ring face
        return S[i] - nrm[i] * taper[i] + nrm[i] * (WALL_R - reveal[i] - RING_T - STRIP_D / 2)
    on = dz > 3.0
    sp0 = np.array([strip_f0(i) for i in range(nS)])
    relief = np.zeros(nS); rep["ring_relief_mm"] = []
    for b_ in bosses:
        dd = np.linalg.norm(sp0 - b_, axis=1); dd[~on] = 1e9
        depth = float(np.clip(THREAD_CLR - (dd.min() - STRIP_D / 2 - THREAD_R), 0, RELIEF_MAX))
        depth = math.ceil(depth * 10) / 10
        rep["ring_relief_mm"].append(depth)
        relief = np.maximum(relief, depth * smoothstep(1 - (dd - 6.0) / 10.0))
    relief[~on] = 0
    def strip_f(i):
        return sp0[i] + nrm[i] * relief[i]
    strip_segs, strip_len, runs = [], 0.0, 0
    for i in range(nS):
        j = (i + 1) % nS
        if on[i] and not on[i - 1]: runs += 1
        if on[i] and on[j]:
            a, b = strip_f(i), strip_f(j); strip_len += np.linalg.norm(b - a)
            strip_segs.append(Manifold.batch_hull([cyl(a, -STRIP_SINK, STRIP_W - STRIP_SINK, STRIP_D / 2, 8),
                                                   cyl(b, -STRIP_SINK, STRIP_W - STRIP_SINK, STRIP_D / 2, 8)]))
    strip = union(strip_segs)
    rep["strip_runs"] = runs
    # per-run centre-line length, walked in order starting after the controller corner
    start = int(np.argmax(in_zone & ~np.roll(in_zone, -1))) + 1      # first sample after the zone
    run_info, cur = [], None
    for t in range(nS):
        i = (start + t) % nS; j = (i + 1) % nS
        if on[i] and on[j]:
            a_, b_ = strip_f(i), strip_f(j)
            if cur is None: cur = dict(length=0.0, start=a_)
            cur["length"] += float(np.linalg.norm(b_ - a_)); cur["end"] = b_
        elif cur is not None:
            run_info.append(cur); cur = None
    if cur is not None: run_info.append(cur)
    rep["strip_run_lengths_mm"] = [round(r["length"], 1) for r in run_info]
    rep["strip_run_starts_xy"] = [[round(float(c), 1) for c in r["start"]] for r in run_info]
    # v3: lay the strip CLOCKWISE (seen from above) from the thumb-side edge of the USB opening, so the
    # part it doesn't reach is on the back wall, which faces away from the user
    cw = [i for i in ((start - 1 - t) % nS for t in range(nS)) if on[i]]
    acc, end_xy = 0.0, None
    for a_, b_ in zip(cw, cw[1:]):
        acc += float(np.linalg.norm(strip_f(b_) - strip_f(a_)))
        if STRIP_LEN is not None and acc >= STRIP_LEN and end_xy is None: end_xy = strip_f(b_)
    rep["strip_lay"] = dict(direction="clockwise seen from above, starting at the thumb side of the USB opening",
                            start_xy=[round(float(v), 1) for v in strip_f(cw[0])],
                            strip_ends_xy=[round(float(v), 1) for v in end_xy] if end_xy is not None else "reaches the end",
                            dark_back_wall_mm=round(max(0.0, acc - (STRIP_LEN or acc)), 1),
                            length_to_light_all_mm=round(acc, 0))
    pillars = []
    rep["pillars_xy"] = []
    for tx, ty in PILLARS:              # v3: nearest spot to the target whose column clears every switch / board
        best = None
        for rr_ in np.arange(0, 16.1, 1.0):
            for th in np.linspace(0, 2 * np.pi, max(1, int(rr_ * 2)) + 1)[:-1] if rr_ > 0 else [0.0]:
                px, py = tx + rr_ * math.cos(th), ty + rr_ * math.sin(th)
                if not inner.contains(Point(px, py).buffer(BOSS_D / 2 + 1.0)): continue
                if hits(cyl((px, py), 0, 80, BOSS_D / 2 + 0.6), blocked): continue
                best = (px, py); break
            if best: break
        assert best, f"no free spot for a pillar near {(tx, ty)}"
        px, py = best; rep["pillars_xy"].append([round(px, 1), round(py, 1)])
        col = cyl((px, py), 0, 80, BOSS_D / 2)
        chunk = (col ^ shell).translate([0, 0, -2.0])
        pillars.append(Manifold.batch_hull([cyl((px, py), GLOW_H, GLOW_H + 0.2, BOSS_D / 2), chunk]))
        bosses.append(np.array([px, py]))
    bosses = np.array(bosses)
    # pilot holes never break through the top: stop 1.5 mm under the shell above each boss
    pilots, engage = [], []
    for c_ in bosses:
        zp = min(GLOW_H + PILOT_DEPTH, top_above(c_) - 2.0)
        engage.append(round(float(zp - GLOW_H), 1))
        pilots.append(cyl(c_, GLOW_H - 1, zp, PILOT_D / 2, 24))
    rep["pilot_depths_mm"] = engage

    # ---- deck inlay recess (accent colour)
    deck = F["DECK"]
    iw, ih = deck.w - 2 * INLAY_MARGIN, deck.h - 2 * INLAY_MARGIN
    def rrect(w, h, r, z0, z1):
        cs = CrossSection.square([w - 2 * r, h - 2 * r], True).offset(r, JoinType.Round, 2.0, 48)
        return Manifold.extrude(cs, z1 - z0).translate([0, 0, z0])
    inlay_cut = deck.place(rrect(iw, ih, INLAY_R, -INLAY_T, 1.0))
    inlay = deck.place(rrect(iw - 2 * INLAY_CLEAR, ih - 2 * INLAY_CLEAR, INLAY_R - INLAY_CLEAR, -INLAY_T, 0))
    # "GameKPD v8" badge: lettering inlaid flush into the inlay's top (second colour)
    badge_part = Manifold()
    if BADGE:
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        import badge as _badge
        _badge.NAME, _badge.REV = BADGE
        badge_part = deck.place(Manifold.extrude(_badge.badge(), BADGE_DEPTH).translate([0, 0, -BADGE_DEPTH]))
        inlay = inlay - badge_part


    # ---- v3: OLED clamp. A 2 mm printed plate presses the module's PCB up into its pocket, held by two
    # M2.5 self-tapping screws into bosses hanging from the shell. It stays clear of the module's pin end
    # (x > 12 in the OLED frame) so the 4 wires leave freely.
    zb = -3.6 - OLED_SINK                                   # PCB back face, OLED frame
    # v3.1: screws on either long edge (or one on each). Each screw goes into a boss that hangs from the
    # shell down to a flat face: at the PCB back (as v3) where the shell is higher, or at the lowest point
    # of the shell's underside where it's lower (the raised OLED); the clamp's arms then slope down to it.
    xs = [-12.0, -10.0, -8.0, 6.0, 4.0, 8.0, 2.0]
    cand = [(x_, y_) for y_ in (-9.9, 9.9) for x_ in xs]
    no_go = union([wiring, mcu_keep] + [pin_column(f) for f in keys])
    shell_under = union([f.solid() for f in F.values()] + web) - oled_cut[0]
    Minv = np.linalg.inv(oled.M)
    def seat(c_):               # (boss face z, shell top over the pilot) in the OLED frame, or None
        col = xf(oled.place(cyl(c_, -30, 5, OLED_BOSS_R, 24)) ^ shell_under, Minv)
        if col.volume() < 1e-6: return None
        zf_ = min(zb, col.bounding_box()[2])
        tops = []
        for dx_, dy_ in ((0, 0), (1.7, 0), (-1.7, 0), (0, 1.7), (0, -1.7)):
            pr = xf(oled.place(cyl((c_[0] + dx_, c_[1] + dy_), -30, 5, 0.2, 8)) ^ shell_under, Minv)
            if pr.volume() < 1e-9: return None
            tops.append(pr.bounding_box()[5])
        ztop = min(tops)
        tp = []                      # shell top round the boss rim -> plane the boss must stay under
        for th_ in np.linspace(0, 2 * np.pi, 8, endpoint=False):
            q_ = (c_[0] + OLED_BOSS_R * math.cos(th_), c_[1] + OLED_BOSS_R * math.sin(th_))
            pr = xf(oled.place(cyl(q_, -30, 5, 0.2, 8)) ^ shell_under, Minv)
            if pr.volume() < 1e-9: return None
            tp.append([q_[0], q_[1], pr.bounding_box()[5]])
        tp = np.array(tp)
        A_ = np.column_stack([tp[:, 0], tp[:, 1], np.ones(len(tp))])
        pl = np.linalg.lstsq(A_, tp[:, 2], rcond=None)[0]                   # z = a x + b y + c
        pl[2] -= 0.8 + float(np.max(A_ @ pl - tp[:, 2]))                    # 0.8 mm under every probe
        if hits(oled.place(cyl(c_, zf_ - 2.2, -0.6, OLED_BOSS_R, 24)), no_go):
            if os.environ.get("KP_DEBUG"): print("oled boss blocked", c_)
            return None
        if os.environ.get("KP_DEBUG"): print("oled seat", c_, "face %.2f top %.2f thread %.2f" % (zf_, ztop, ztop - 1.2 - zf_))
        if ztop - 1.2 - zf_ < 4.0: return None                             # >= 4 mm of thread
        return zf_, ztop, pl
    def oled_boss_local(c_, s_):  # boss from its face up to 0.8 mm under the shell's top surface
        a_, b_, c0 = s_[2]
        nrm_ = np.array([a_, b_, -1.0]); ln_ = np.linalg.norm(nrm_)
        return cyl(c_, s_[0], 5, OLED_BOSS_R, 24).trim_by_plane((nrm_ / ln_).tolist(), -c0 / ln_)
    def make_clamp(pts, ss_):
        pads = [cyl(c_, s_[0] - OLED_CLAMP_T, s_[0] - 0.05, OLED_BOSS_R, 32) for c_, s_ in zip(pts, ss_)]
        plate = box(-15.0, 9.0, -4.5, 4.5, zb - OLED_CLAMP_T, zb - 0.05)
        cl = Manifold.batch_hull(pads + [plate]) - union([cyl(c_, -30, 5, SCREW_M25 / 2, 20) for c_ in pts])
        bosses_ = union([oled_boss_local(c_, s_) for c_, s_ in zip(pts, ss_)])
        return cl - xf(shell_under, Minv) - bosses_                         # never into the shell
    good = [(c_, s_) for c_ in cand for s_ in [seat(c_)] if s_]
    clamp_pts = None
    for a_ in range(len(good)):
        for b_ in range(a_ + 1, len(good)):
            (pa, sa), (pb, sb) = good[a_], good[b_]
            if abs(pa[0] - pb[0]) < 14.0: continue                         # spread them out
            cl = make_clamp([pa, pb], [sa, sb])
            if os.environ.get("KP_DEBUG"): print("pair", pa, pb, len(cl.decompose()), hits(oled.place(cl), union([no_go, sw_keep])))
            if len(cl.decompose()) == 1 and not hits(oled.place(cl), union([no_go, sw_keep])):
                clamp_pts, seats, oled_clamp_local = [pa, pb], [sa, sb], cl; break
        if clamp_pts: break
    assert clamp_pts, "no room for both OLED clamp screws"
    oled_clamp = oled.place(oled_clamp_local)
    oled_bosses = [oled.place(oled_boss_local(c_, s_)) for c_, s_ in zip(clamp_pts, seats)]
    oled_pilots = [oled.place(cyl(c_, s_[0] - 0.1, min(s_[0] + 6.0, s_[1] - 1.2), PILOT_M25 / 2, 20))
                   for c_, s_ in zip(clamp_pts, seats)]
    rep["oled_clamp_boss_face_z_oled_frame"] = [round(s_[0], 2) for s_ in seats]
    rep["oled_clamp_thread_mm"] = [round(min(6.0, s_[1] - 1.2 - s_[0]), 1) for s_ in seats]
    # print copy: turned over (PCB face on the bed), as a rotation so it isn't mirrored
    oled_clamp_print = xf(oled_clamp_local, RX(180.0)).translate([0, 0, zb - 0.05])
    rep["oled_clamp_screws_oled_frame"] = clamp_pts

    # ---- assemble the case (everything above GLOW_H)
    case = union([f.solid() for f in F.values()] + web + walls + mcu_add + case_bosses + pillars + oled_bosses)
    bay_clear = box(bx0 - 0.1, bx1 + 0.1, by0, by1 + 1.0, -1, zs)          # board envelope
    strip_clear = union([Manifold.batch_hull([cyl(strip_c(i, taper[i]), 0, STRIP_W + 0.4, STRIP_T / 2 + 0.3, 8),
                                              cyl(strip_c((i + 1) % nS, taper[(i + 1) % nS]), 0, STRIP_W + 0.4, STRIP_T / 2 + 0.3, 8)])
                         for i in range(nS) if not (in_zone[i] or in_zone[(i + 1) % nS])])
    rep["trimmed_above_top_mm3"] = round((case ^ above_web).volume(), 2)
    case = case - union(sw_cut + oled_cut + mcu_cut + pilots + oled_pilots + [inlay_cut, bay_clear, strip_clear, ring_groove_case, above_web])
    case = case.trim_by_plane([0, 0, 1], GLOW_H)
    pieces = sorted(case.decompose(), key=lambda m: -m.volume())
    case = pieces[0]

    # ---- bottom plate: outline, controller-corner wall band, standoffs, keepers, feet, weight
    outline_pts = foot + nrm * (WALL_R - reveal)[:, None]
    outline_pts[in_zone] = S[in_zone] + nrm[in_zone] * WALL_R
    base_poly = orient(Polygon(outline_pts).buffer(0), 1.0)
    base = extrude_poly(base_poly, -BASE_T, 0)
    keep_add = [box(bxc - 3.6, bxc + 3.6, by1 - 6.0, by1 - 0.6, -0.1, conn_c - USB_H / 2 - 0.2),
                box(bxc - 5.0, bxc + 5.0, by0 + 0.3, by0 + 1.8, -0.1, zs - MCU_T - 0.15)]
    # standoffs notched where the strip runs past them (0.3 mm clearance)
    notch = union([Manifold.batch_hull([cyl(strip_f(i), 0.0, GLOW_H + 0.1, STRIP_D / 2 + 0.3, 12),
                                        cyl(strip_f((i + 1) % nS), 0.0, GLOW_H + 0.1, STRIP_D / 2 + 0.3, 12)])
                   for i in range(nS) if on[i] and on[(i + 1) % nS]])
    standoffs = [cyl(c_, -0.1, GLOW_H, BOSS_D / 2) - notch for c_ in bosses]
    # wall left between the notch and the screw clearance hole (negative = hole opens into the notch)
    rep["standoff_wall_to_screw_mm"] = [round(float(min(np.linalg.norm(strip_f(i) - c_) for i in range(nS) if on[i])
                                                    - (STRIP_D / 2 + 0.3) - SCREW_D / 2), 2) for c_ in bosses]
    rep["strip_back_to_thread_mm"] = [round(float(min(np.linalg.norm(strip_f(i) - c_) for i in range(nS) if on[i])
                                                  - STRIP_D / 2 - THREAD_R), 2) for c_ in bosses]
    base = union([base, band] + keep_add + standoffs)
    holes = []
    for c_ in bosses:
        holes.append(cyl(c_, -BASE_T - 1, GLOW_H + 0.1, SCREW_D / 2, 24))
        holes.append(cyl(c_, -BASE_T - 1, -BASE_T + FOOT_RECESS, FOOT_D / 2 + 0.3, 48))
        holes.append(cyl(c_, -BASE_T - 1, -BASE_T + FOOT_RECESS + HEAD_H, HEAD_D / 2, 32))
    # weight pockets (fill with steel BBs + epoxy), ribbed for stiffness
    strip_in = Polygon([strip_c(i, taper[i]) - nrm[i] * STRIP_T / 2 for i in range(nS)]).buffer(0)
    region = strip_in.buffer(-1.5)
    region = region.difference(zone.buffer(3)).difference(sbox(bx0 - 3, by0 - 3, bx1 + 3, by1 + 3))   # v3: none under the MCU
    region = region.difference(
        unary_union([Point(c_).buffer(FOOT_D / 2 + 1.5) for c_ in bosses]))
    cells = []
    x0_, y0_, x1_, y1_ = region.bounds
    for gx in np.arange(x0_, x1_, WEIGHT_CELL):
        for gy in np.arange(y0_, y1_, WEIGHT_CELL):
            cl = region.intersection(sbox(gx + WEIGHT_RIB / 2, gy + WEIGHT_RIB / 2,
                                          gx + WEIGHT_CELL - WEIGHT_RIB / 2, gy + WEIGHT_CELL - WEIGHT_RIB / 2))
            if cl.area > 30: cells.append(cl)
    weight = extrude_poly(unary_union(cells), -BASE_T + WEIGHT_FLOOR, 0.01)
    # strip groove in the base top (0.2 mm clear of the ring's tongue groove on the outside)
    groove = union([Manifold.batch_hull([cyl(strip_f(i), -STRIP_SINK, 0.01, STRIP_D / 2 + 0.2, 12),
                                         cyl(strip_f((i + 1) % nS), -STRIP_SINK, 0.01, STRIP_D / 2 + 0.2, 12)])
                    for i in range(nS) if on[i] and on[(i + 1) % nS]])
    base = base - union(holes + mcu_cut + [weight, ring_groove_base, groove])
    ring_pocket = union([Manifold.batch_hull([cyl(strip_f(i), 0.0, GLOW_H + 0.1, STRIP_D / 2 + 0.1, 16),
                                              cyl(strip_f((i + 1) % nS), 0.0, GLOW_H + 0.1, STRIP_D / 2 + 0.1, 16)])
                         for i in range(nS) if on[i] and on[(i + 1) % nS] and max(relief[i], relief[(i + 1) % nS]) > 0.02])
    ring = ring - union(mcu_cut + [ring_pocket])
    rep["ring_min_thickness_mm"] = round(RING_T - float(relief.max()) - 0.1, 2)


    # ---- preview parts and checks
    caps = [f.place(cap_solid()) for f in keys]
    caps_swept = [f.place(cap_solid(True)) for f in keys]
    switches = [f.place(switch_solid()) for f in keys]
    gaps = []
    for i in range(len(keys)):
        for j in range(i + 1, len(keys)):
            gg = caps_swept[i].min_gap(caps_swept[j], 6.0)
            if gg < 6.0: gaps.append((round(gg, 2), keys[i].name, keys[j].name))
    gaps.sort()
    vol = lambda a, b: round((a ^ b).volume(), 3)
    rep["tightest_cap_gaps"] = gaps[:4]
    rep["cap_vs_case_mm3"] = vol(union(caps_swept), case)
    sb = [f.place(switch_below()) for f in keys]
    rep["switch_vs_case_mm3"] = vol(union([f.place(box(-6.9, 6.9, -6.9, 6.9, -8.5, -LIP_T - 0.01)) for f in keys]), case)
    rep["switch_vs_base_mm3"] = vol(sw_keep, base)
    rep["switch_vs_ring_mm3"] = vol(sw_keep, ring)
    rep["switch_vs_strip_mm3"] = vol(sw_keep, strip)
    rep["strip_vs_case_mm3"] = vol(strip, case)
    rep["strip_vs_base_mm3"] = vol(strip, base)
    rep["ring_vs_case_mm3"] = vol(ring, case)
    rep["ring_vs_base_mm3"] = vol(ring, base)
    rep["case_vs_base_mm3"] = vol(case, base)
    rep["mcu_board_vs_case_mm3"] = vol(mcu_board, case)
    rep["mcu_wire_zone_vs_case_mm3"] = vol(wire_zone, case)
    rep["mcu_bay_mm"] = dict(slot=[round(bx1 - bx0, 1), round(by1 - by0, 1)], wire_space_past_far_end=MCU_WIRE_L,
                             board_xy=[round(bx0, 1), round(by0, 1), round(bx1, 1), round(by1, 1)])
    rep["mcu_board_vs_base_mm3"] = vol(mcu_board, base)
    rep["oled_board_vs_case_mm3"] = vol(oled_board, case)
    rep["oled_vs_switch_mm3"] = vol(oled_keep, sw_keep)
    rep["lowest_switch_pin_above_base"] = round(sw_keep.bounding_box()[2], 2)
    rep["case_pieces"] = [round(p.volume(), 1) for p in pieces]
    rep["case_status"] = str(case.status()); rep["case_genus"] = case.genus()
    up = BASE_T + FOOT_H - FOOT_RECESS                       # desk is this far below z = 0
    bb = union([case, base, ring]).bounding_box()
    rep["size_mm"] = [round(bb[3] - bb[0], 1), round(bb[4] - bb[1], 1), round(bb[5] + up, 1)]
    home_cap = F[f"K3{HOME_ROW}"].pt(0, 0, CAP_TOP)[2]
    rep["home_cap_top_above_desk"] = round(home_cap + up, 1)
    rep["volumes_cm3"] = {k: round(v.volume() / 1000, 1) for k, v in
                          dict(case=case, base=base, ring=ring, inlay=inlay).items()}
    rep["weight_pocket_cm3"] = round(weight.volume() / 1000, 1)
    rep["weight_fill_g"] = round(weight.volume() / 1000 * FILL_DENSITY)
    rep["bosses_xy"] = [[round(float(v), 1) for v in c_] for c_ in bosses]
    grip = BASE_T - FOOT_RECESS - HEAD_H + GLOW_H                  # screw length under the head to the boss face
    if FASTENER == "m25_selftap":
        L_ = int(math.floor((grip + min(engage) - 0.5) / 2) * 2)
        rep["screw"] = f"M2.5 x {L_} {_FAST[7]}, x{len(bosses)} (thread engagement {round(L_ - grip, 1)} mm)"
    else:
        L_ = int(math.floor((grip + PILOT_DEPTH - 0.5) / 2) * 2)
        rep["screw"] = f"M3 x {L_} {_FAST[7]}, x{len(bosses)} + {len(bosses)} M3 heat-set inserts"
    rep["taper_mm_min_max"] = [round(float(taper[~in_zone].min()), 2), round(float(taper.max()), 2)]
    rep["strip_length_mm"] = round(float(strip_len))
    pitch = 1000.0 / LED_PER_M                               # strips can only be cut between LEDs
    rep["strip_path_mm"] = round(sum(r["length"] for r in run_info), 1)
    rep["strip_unlit_mm"] = round(max(0.0, rep["strip_path_mm"] - (STRIP_LEN or rep["strip_path_mm"])), 1)   # gap left at the controller end
    rep["strip_leds"] = int(min(rep["strip_path_mm"], STRIP_LEN or 1e9) // pitch)
    rep["strip_cut_length_mm"] = round(rep["strip_leds"] * pitch, 1)            # cut on the LED pitch
    rep["strip_max_current_A"] = round(rep["strip_leds"] * 0.06, 2)
    rep["usb_centre_above_desk"] = round(conn_c + up, 2)
    rep["oled_window_mm"] = [round(ax1 - ax0, 1), round(2 * ay, 1), ACRYLIC_T]

    # v3.1: footprint for the separate palm-rest project (../../palm-rest): outer outline in plan, the
    # glow band's height above the desk, and the home-row cap height
    ring_out = foot + nrm * (WALL_R - reveal)[:, None]
    build.outline = dict(units="mm, keypad frame: +x toward the thumb, +y away from you, desk at z = 0",
                         case_outer_xy=np.round(S + nrm * WALL_R, 2).tolist(),
                         glow_ring_outer_xy=np.round(ring_out, 2).tolist(),
                         glow_band_above_desk=[round(BASE_T + FOOT_H - FOOT_RECESS, 2),
                                               round(BASE_T + FOOT_H - FOOT_RECESS + GLOW_H, 2)],
                         home_cap_top_above_desk=round(float(F[f"K3{HOME_ROW}"].pt(0, 0, CAP_TOP)[2] + BASE_T + FOOT_H - FOOT_RECESS), 1))
    build.strip_debug = dict(S=S, nrm=nrm, taper=taper, reveal=reveal, in_zone=in_zone, bosses=bosses, on=on,
                             sw_keep=sw_keep, notch=notch)
    rep["oled_clamp_vs_case_mm3"] = vol(oled_clamp, case)
    _h = oled_clamp ^ case
    if _h.volume() > 1e-3:
        bb_ = xf(_h, np.linalg.inv(oled.M)).bounding_box()
        rep["oled_clamp_hit_bbox_oled_frame"] = [round(v, 1) for v in bb_]
    _tops = [min(s_[0] + 6.0, s_[1] - 1.2) for s_ in seats]
    _pb = union([oled.place(cyl(c_, t_ - 1.0, t_, PILOT_M25 / 2, 20)) for c_, t_ in zip(clamp_pts, _tops)]) - union([f.solid() for f in F.values()] + web + oled_bosses)
    if _pb.volume() > 1e-3:
        rep["oled_pilot_breakthrough_bbox_oled_frame"] = [round(v, 1) for v in xf(_pb, np.linalg.inv(oled.M)).bounding_box()]
    rep["oled_clamp_vs_switch_mm3"] = vol(oled_clamp, sw_keep)
    rep["oled_pilot_breakthrough_mm3"] = round(_pb.volume(), 3)
    model = dict(case=case, base=base, ring=ring, inlay=inlay, badge=badge_part, oled_clamp=oled_clamp, oled_clamp_print=oled_clamp_print,
                 window=oled_window, strip=strip,
                 caps=union(caps), switches=union(switches), mcu=mcu_board, oled=oled_board)
    model = {k: (v if k == "oled_clamp_print" else v.translate([0, 0, up])) for k, v in model.items()}
    return model, rep


def write_stl(man, path):
    m = man.to_mesh()
    v = np.asarray(m.vert_properties)[:, :3].astype(np.float32); t = np.asarray(m.tri_verts)
    a, b, c = v[t[:, 0]], v[t[:, 1]], v[t[:, 2]]
    nrm = np.cross(b - a, c - a); ln = np.linalg.norm(nrm, axis=1, keepdims=True); nrm = nrm / np.where(ln == 0, 1, ln)
    rec = np.zeros(len(t), dtype=[("n", "<f4", 3), ("v", "<f4", (3, 3)), ("a", "<u2")])
    rec["n"] = nrm; rec["v"] = np.stack([a, b, c], axis=1)
    with open(path, "wb") as fh:
        fh.write(b"keypad".ljust(80, b" ")); fh.write(struct.pack("<I", len(t))); fh.write(rec.tobytes())
    return len(t)


PRINT_PARTS = dict(oled_clamp="oled_clamp.stl", oled_clamp_print="oled_clamp_flat.stl", case="keypad_case.stl", base="keypad_bottom.stl", ring="keypad_glow_ring.stl",
                   inlay="keypad_deck_inlay.stl", badge="keypad_deck_badge.stl",
                   window="oled_window.stl")

if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    model, rep = build()
    rep["triangles"] = {k: write_stl(model[k], os.path.join(OUT, f)) for k, f in PRINT_PARTS.items()}
    for k in ("strip", "caps", "switches", "mcu", "oled"):
        write_stl(model[k], os.path.join(OUT, f"preview_{k}.stl"))
    json.dump(rep, open(os.path.join(OUT, "report.json"), "w"), indent=1)
    json.dump(build.outline, open(os.path.join(OUT, "keypad_outline.json"), "w"))
    print(json.dumps(rep, indent=1))
