#!/usr/bin/env python3
"""v3 case, printed tilted on a snap-off support frame with organic (teardrop) windows.

Orientation (v3.1, 2026-11-17): pinky side raised 30 deg (build direction tilted 30 deg toward azimuth
190 in the case's frame). v3 printed the thumb side up 45 deg, which scored best on layer steps, but
5 % of the show faces then hung more than 30 deg and got slicer support on them; you saw surface
issues there in the slice. ../tools/orient_case.py now also rejects any direction where more than 1 % of the
show faces hang more than 30 deg. At 30 deg either side of the case can go up with about the same
finish (about 51 % of show surface over 0.10 mm steps, about 0 % hanging). The pinky side is up at your
request. The switch pockets sit 15-36 deg from vertical, well inside the 62 deg the tilted coupon was
tested at.

The frame ("curtain") is a thin wall that drops straight to the bed from the bottom rim of the outer
wall, i.e. the face that later sits on the glow ring and is hidden:
  - it touches the rim only through 0.6 mm-wide teeth (dashed 3 mm on / 2 mm off), which snap off;
  - it is opened up with teardrop windows: a round (egg-shaped) lower part, which faces up and needs
    nothing, closing to a point with flanks ROOF_DEG from horizontal - so no part of a window, and
    no part of the frame, needs support. Window sizes follow the space available and alternate rows
    are offset half a pitch, like rising bubbles;
  - solid bands run along the bed and under the teeth, and the frame ends (at openings in the rim,
    e.g. the USB cut-out) stay solid posts.
Tree supports (inside the shell) and the switch-pocket blockers do the rest.

    ./run.sh print/tilted_case.py       # parts/keypad_case_tilted.stl (+ matrix for the blockers)
"""
import os, sys, json, math
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
sys.path.insert(0, HERE)
import keypad_v3 as kp
from manifold3d import Manifold, Mesh, CrossSection, JoinType

TILT_DEG, AZIMUTH_DEG = 30.0, 190.0     # build direction in the upright case frame (tools/orient_case.py)
TOOTH_W = 0.6         # contact width on the rim
TOOTH_H = 1.0         # tooth height, square to the rim
DASH = (3.0, 2.0)     # tooth length, gap (mm along the rim)
CURTAIN_W = 1.4       # curtain wall thickness
TOP_BAND = 3.0        # solid rail just under the teeth
BED_BAND = 3.0        # solid foot along the bed
WIN_PITCH = 20.0      # window spacing along the curtain
WIN_R = 8.0           # largest window half-width
WIN_ASPECT = 1.5      # lower part is an egg this much taller than wide
ROOF_DEG = 55.0       # window flanks this steep (from horizontal) or steeper: no support needed
RUNG = 2.4            # solid band between stacked windows
POST = 4.0            # minimum solid post between neighbouring windows
BED = (180.0, 180.0)
CASE_STL = os.path.join(HERE, "parts", "keypad_case.stl")       # upright, centred on the bed


def load(path):
    import struct
    b = open(path, "rb").read(); n = struct.unpack("<I", b[80:84])[0]
    v = np.frombuffer(b[84:84 + n * 50], dtype=[("n", "<f4", 3), ("v", "<f4", (3, 3)), ("a", "<u2")])["v"].reshape(-1, 3)
    u, inv = np.unique(np.round(v.astype(float), 5), axis=0, return_inverse=True)
    return Manifold(Mesh(vert_properties=u.astype(np.float32), tri_verts=inv.reshape(-1, 3).astype(np.uint32)))


def _area(p):
    p = np.asarray(p); return 0.5 * float(np.dot(p[:, 0], np.roll(p[:, 1], -1)) - np.dot(np.roll(p[:, 0], -1), p[:, 1]))


def rim_region(case):
    """The outer wall's bottom face (z = 0 upright), as a few strips (it is open at the USB cut-out)."""
    polys = [p for p in case.slice(0.05).to_polygons() if abs(_area(p)) > 100]
    strips = CrossSection([p if _area(p) > 0 else p[::-1] for p in polys])
    perim = sum(float(np.linalg.norm(np.roll(np.asarray(p), -1, 0) - np.asarray(p), axis=1).sum()) for p in polys)
    return strips, 2 * strips.area() / perim


def dashes(region, on, off):
    bb = region.bounds(); c = np.array([(bb[0] + bb[2]) / 2, (bb[1] + bb[3]) / 2])
    p = np.vstack([np.asarray(q) for q in region.to_polygons()])
    r = float(np.median(np.linalg.norm(p - c, axis=1)))
    step = (on + off) / r; n = int(2 * math.pi / step); step = 2 * math.pi / n
    wedges = []
    for k in range(n):
        t = np.linspace(k * step, k * step + step * on / (on + off), 5)
        wedges.append(CrossSection([np.r_[[c], np.c_[c[0] + 400 * np.cos(t), c[1] + 400 * np.sin(t)]].tolist()]))
    return CrossSection.batch_boolean(wedges, kp.OpType.Add)


def build_dir():
    t, p = math.radians(TILT_DEG), math.radians(AZIMUTH_DEG)
    return np.array([math.sin(t) * math.cos(p), math.sin(t) * math.sin(p), math.cos(t)])


def rot_to(d):
    z = np.array([0, 0, 1.0]); v = np.cross(d, z); c = float(d @ z)
    if np.linalg.norm(v) < 1e-9: return np.eye(3)
    vx = np.array([[0, -v[2], v[1]], [v[2], 0, -v[0]], [-v[1], v[0], 0]])
    return np.eye(3) + vx + vx @ vx / (1 + c)


def tilt_matrix(case):
    """Upright bed frame -> printer frame: build direction to +Z, then spun about Z for the smallest
    footprint, sitting on the bed, centred on the plate."""
    v0 = np.asarray(case.to_mesh().vert_properties)[:, :3]
    R0 = rot_to(build_dir()); best = None
    for spin in range(0, 180, 5):
        R = kp.RZ(spin)[:3, :3] @ R0
        v = v0 @ R.T; ext = v.max(0) - v.min(0)
        if best is None or max(ext[:2]) < best[0]: best = (max(ext[:2]), R)
    R = np.eye(4); R[:3, :3] = best[1]
    v = v0 @ best[1].T; mn, mx = v.min(0), v.max(0)
    return kp.T(BED[0] / 2 - (mn[0] + mx[0]) / 2, BED[1] / 2 - (mn[1] + mx[1]) / 2, -mn[2]) @ R


def droplet(r, roof_deg=ROOF_DEG, aspect=WIN_ASPECT, n=40):
    """Teardrop window profile (u across, v up; v = 0 at its lowest point). Lower part is half an egg
    (r wide, r*aspect tall); it continues up the egg until the outline is roof_deg steep, then runs
    straight to a point. Returns (polygon, total height)."""
    b = r * aspect
    k = math.tan(math.radians(roof_deg))
    # on the ellipse u = r cos t, v = b sin t the slope |dv/du| = (b/r) cot t falls to k at t*
    ts = math.atan2(b, r * k)
    t_lo = np.linspace(-math.pi / 2, ts, n)                     # right half, bottom -> tangent point
    right = np.c_[r * np.cos(t_lo), b + b * np.sin(t_lo)]
    ut, vt = right[-1]
    apex = vt + ut * k                                           # straight flank at slope k to u = 0
    left = right[::-1] * [-1, 1]
    poly = np.vstack([right, [[0.0, apex]], left[:-1]])
    return poly, apex


def frame(case, M):
    """Frame solid in printer coordinates."""
    region, rim_w = rim_region(case)
    # The glow-ring groove splits the wall's bottom face into an outer and an inner lip. The frame
    # carries the outer lip only (one curtain, not two); the inner lip's face is a 45 deg overhang in
    # this orientation and prints on its own.
    foot = case.project()
    outer_band = foot - foot.offset(-kp.WALL_R, JoinType.Round)
    lip = region ^ outer_band
    lp = [np.asarray(p) for p in lip.to_polygons() if abs(_area(p)) > 100]   # drop inner-lip slivers at tight corners
    lip = CrossSection([p.tolist() if _area(p) > 0 else p[::-1].tolist() for p in lp])
    perim = sum(float(np.linalg.norm(np.roll(p, -1, 0) - p, axis=1).sum()) for p in lp)
    region, rim_w = lip, 2 * lip.area() / perim
    A = M[:2, :2]; t2 = M[:2, 3]
    m = M[:3, 2]                         # upright +Z (the rim's normal) in the printer frame
    c_rim = float(m @ M[:3, 3])          # rim plane: m . p = c_rim

    def to_bed(cs):                      # upright z = 0 region -> its footprint on the bed
        return cs.transform(np.c_[A, t2])

    def below_rim(man, d):               # keep m.p <= c_rim - d
        return man.trim_by_plane(list(-m), d - c_rim)

    def above_rim(man, d):               # keep m.p >= c_rim - d
        return man.trim_by_plane(list(m), c_rim - d)

    def z_rim(xy):                       # rim height above a bed point
        return (c_rim - m[0] * xy[0] - m[1] * xy[1]) / m[2]

    H = 220.0
    teeth2d = to_bed(region.offset((TOOTH_W - rim_w) / 2, JoinType.Round) ^ dashes(region, *DASH))
    teeth = above_rim(below_rim(teeth2d.extrude(H), -0.05), TOOTH_H)
    plan = to_bed(region)
    wall2d = plan.offset((CURTAIN_W - (plan.area() / max(region.area(), 1e-9)) * rim_w) / 2, JoinType.Round)
    curtain = below_rim(wall2d.extrude(H), TOOTH_H - 0.05)

    # window stations: walk each rim strip's outline (resampled every 0.5 mm). Its outline runs along
    # both faces of the thin strip and turns round at the two open ends (USB cut-out): those turn-round
    # points are found from the direction reversing, and windows keep clear of them.
    stations = []
    w_plan = (plan.area() / max(region.area(), 1e-9)) * rim_w
    for poly in plan.to_polygons():
        p = np.asarray(poly); seg = np.linalg.norm(np.roll(p, -1, 0) - p, axis=1)
        s_ = np.r_[0, np.cumsum(seg)]; Ltot = s_[-1]
        ss = np.arange(0, Ltot, 0.5)
        idx = np.clip(np.searchsorted(s_, ss) - 1, 0, len(p) - 1)
        fr_ = (ss - s_[idx]) / np.maximum(seg[idx], 1e-9)
        q = p[idx] + fr_[:, None] * (p[(idx + 1) % len(p)] - p[idx])
        nq = len(q); k6 = 6                                                 # +-3 mm
        tang = q[(np.arange(nq) + k6) % nq] - q[(np.arange(nq) - k6) % nq]
        tang /= np.maximum(np.linalg.norm(tang, axis=1, keepdims=True), 1e-9)
        from shapely.geometry import Polygon as SPoly, Point as SPt
        strip = SPoly(p).buffer(0)
        d_in = q - q[(np.arange(nq) - k6) % nq]; d_out = q[(np.arange(nq) + k6) % nq] - q
        cosang = np.einsum("ij,ij->i", d_in, d_out) / np.maximum(
            np.linalg.norm(d_in, axis=1) * np.linalg.norm(d_out, axis=1), 1e-9)
        ends = q[cosang < -0.2]                                              # direction reverses: strip end
        for i in range(0, nq, int(WIN_PITCH / 0.5)):
            pt, tg = q[i], tang[i]
            nrm2 = np.array([-tg[1], tg[0]])
            # centre of the wall: step half the projected rim width into the strip
            c_ = pt + nrm2 * w_plan / 2
            if not strip.contains(SPt(*c_)):
                c_ = pt - nrm2 * w_plan / 2
            if len(ends) and np.min(np.linalg.norm(ends - pt, axis=1)) < WIN_R + 6.0:
                continue
            if all(np.linalg.norm(c_ - s0[0]) > 0.7 * WIN_PITCH for s0 in stations):
                # straightness: how far the outline strays from the tangent line within +-r
                near = q[np.abs(((q - pt) @ tg)) < WIN_R]
                near = near[np.linalg.norm(near - pt, axis=1) < WIN_R * 1.5]
                dev = np.abs((near - pt) @ nrm2)
                stations.append((c_, len(stations), tg, float(np.sort(dev)[-1]) if len(dev) else 0.0))

    cutters, n_win, sizes = [], 0, []
    for cxy, k, d2, dev in stations:
        rmax = min(WIN_R, (WIN_PITCH - POST) / 2)
        if dev > 3.5:                    # sharp bend in the wall: a smaller window, so it only cuts this wall
            rmax = max(3.0, rmax * 3.5 / dev)
        T3 = np.array([d2[0], d2[1], 0.0]); Z3 = np.array([0, 0, 1.0]); N3 = np.cross(T3, Z3)
        z_top = min(z_rim(cxy + d2 * s) for s in (-rmax, 0, rmax)) - TOOTH_H - TOP_BAND
        z = BED_BAND + (0.5 * (WIN_PITCH * 0.35) if k % 2 else 0.0)        # alternate rows offset: bubbles
        while True:
            avail = z_top - z
            r = rmax
            _, h = droplet(r)
            if h > avail:                                                 # smaller drop where it's low
                r = rmax * avail / h; _, h = droplet(r)
            if r < 2.2: break
            prof, h = droplet(r)
            cs = CrossSection([prof.tolist()])
            L = CURTAIN_W + 2 * 3.6           # cuts through +-3.6 mm of wall wander
            cut = Manifold.extrude(cs, L)
            o = np.array([cxy[0], cxy[1], z]) - N3 * L / 2
            Mw = np.c_[T3, Z3, N3, o]                                       # (u, v, w) -> printer
            if np.linalg.det(Mw[:, :3]) < 0: Mw[:, 2] *= -1; Mw[:, 3] = np.array([cxy[0], cxy[1], z]) + N3 * L / 2
            cutters.append(cut.transform(Mw)); n_win += 1; sizes.append(round(2 * r, 1))
            z += h + RUNG
            rmax = max(rmax * 0.88, 3.0)                                    # drops get smaller going up
    fr = kp.union([teeth, curtain - kp.union(cutters)]).trim_by_plane([0, 0, 1], 0.0)
    return fr, dict(rim_width_mm=round(rim_w, 2), tooth_w_mm=TOOTH_W, dash_mm=DASH, curtain_w_mm=CURTAIN_W,
                    teeth=len(teeth2d.decompose()), windows=n_win, window_widths_mm=[min(sizes), max(sizes)] if sizes else [],
                    roof_deg=ROOF_DEG)


def build():
    case = load(CASE_STL)
    M = tilt_matrix(case)
    fr, info = frame(case, M)
    out = kp.union([kp.xf(case, M), fr]).trim_by_plane([0, 0, 1], 0.0)
    out = kp.union([q for q in out.decompose() if q.volume() > 1.0])
    bb = out.bounding_box()
    info.update(tilt_deg=TILT_DEG, azimuth_deg=AZIMUTH_DEG,
                size_mm=[round(bb[3] - bb[0], 1), round(bb[4] - bb[1], 1), round(bb[5] - bb[2], 1)],
                case_cm3=round(case.volume() / 1000, 1), frame_cm3=round(fr.volume() / 1000, 1),
                pieces=len(out.decompose()), frame_pieces=len(fr.decompose()), status=str(out.status()))
    return out, M, info, fr


def blockers(M):
    import support_blockers as sb
    return kp.xf(sb.blocker_mesh(), M).trim_by_plane([0, 0, 1], 0.0)


def write(parts_dir):
    out, M, info, fr = build()
    kp.write_stl(out, os.path.join(parts_dir, "keypad_case_tilted.stl"))
    kp.write_stl(fr, os.path.join(parts_dir, "_frame_only.stl"))
    np.save(os.path.join(parts_dir, "keypad_case_tilted_matrix.npy"), M)
    return out, M, info


if __name__ == "__main__":
    out, M, info = write(os.path.join(HERE, "parts"))
    print(json.dumps(info, indent=1))
