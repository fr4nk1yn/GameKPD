#!/usr/bin/env python3
"""
Bambu Lab A1 mini print package for the v3 keypad.

  python prepare_print.py      # print-oriented STLs -> parts/, sliced projects -> projects/, report.json

Each plate is sliced with the Bambu Studio CLI using the process presets in presets/ (they inherit
the stock "@BBL A1M" presets, so they import cleanly into Bambu Studio) and a stock Bambu filament.
"""
import json, os, subprocess, sys, shutil, re
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
V2 = os.path.dirname(HERE)
sys.path.insert(0, V2)
sys.path.insert(0, HERE)
import keypad_v3 as kp
from manifold3d import Manifold, CrossSection, JoinType

BAMBU = r"C:\Program Files\Bambu Studio\bambu-studio.exe"
SYS = r"C:\Program Files\Bambu Studio\resources\profiles\BBL"
MACHINE = os.path.join(SYS, "machine", "Bambu Lab A1 mini 0.4 nozzle.json")
BED = (180.0, 180.0, 180.0)
FIL = lambda n: os.path.join(SYS, "filament", f"{n}.json")

# plate -> (STL, process preset, filament preset, density g/cm3, colour note)
SUNLU = "SUNLU PLA Matte @BBL A1M"
AMOLEN = "AMOLEN PETG Transparent @BBL A1M"
PLATES = {
    "1_case_tilted": ("keypad_case_tilted.stl", "Keypad Case Tilted 0.16mm @BBL A1M", SUNLU, 1.24, "charcoal; pinky side up 30 deg on a snap-off teardrop frame (recommended)"),
    "1b_case_upright": ("keypad_case.stl",     "Keypad Case 0.16mm @BBL A1M",      SUNLU, 1.24, "charcoal; upright (faster, more visible layer lines on the top)"),
    "2_bottom":     ("keypad_bottom.stl",      "Keypad Bottom 0.20mm @BBL A1M",    SUNLU, 1.24, "black or charcoal"),
    "3_glow_ring":  ("keypad_glow_ring.stl",   "Keypad Glow Ring 0.16mm @BBL A1M", AMOLEN, 1.27, "AMOLEN transparent PETG"),
    "4_deck_inlay": ("deck_inlay_flat.stl",    "Keypad Inlay 0.12mm @BBL A1M",     "Bambu PLA Basic @BBL A1M|#FF6A13;" + SUNLU + "|#3A3D42", 1.24, "orange inlay + charcoal lettering (AMS lite)"),
    "4b_deck_inlay_single": ("deck_inlay_raised_flat.stl", "Keypad Inlay 0.12mm @BBL A1M", "Bambu PLA Basic @BBL A1M|#FF6A13", 1.24, "orange, pause at the lettering -> swap to charcoal"),
    "5_oled_window":("oled_window_flat.stl",   "Keypad Inlay 0.12mm @BBL A1M",     "Bambu PLA Basic @BBL A1M",        1.26, "black (or laser-cut smoked acrylic)"),
    "8_oled_clamp": ("oled_clamp_flat.stl",   "Keypad Bottom 0.20mm @BBL A1M",    SUNLU, 1.24, "any colour (hidden); 2 x M2.5 x 6 self-tapping"),
    "7_switch_coupon": ("switch_fit_coupon.stl", "Keypad Case 0.16mm @BBL A1M",   SUNLU, 1.24, "same filament as the case"),
    "7b_switch_coupon_tilted": ("switch_fit_coupon_tilted.stl", "Keypad Case 0.16mm @BBL A1M", SUNLU, 1.24, "same filament as the case; pads at 62 deg"),
}


def flat_parts(out_dir):
    """Deck inlay and OLED window are tilted in the assembly; rebuild them flat, visible face up."""
    F = kp.build_facets()
    keys = [f for f in F.values() if f.kind == "key"]
    zmin = min(f.place(kp.switch_below()).bounding_box()[2] for f in keys)
    F = kp.build_facets(kp.FLOOR_GAP - zmin)
    deck = F["DECK"]
    iw, ih = deck.w - 2 * kp.INLAY_MARGIN, deck.h - 2 * kp.INLAY_MARGIN
    r, c = kp.INLAY_R - kp.INLAY_CLEAR, kp.INLAY_CLEAR
    cs = CrossSection.square([iw - 2 * c - 2 * r, ih - 2 * c - 2 * r], True).offset(r, JoinType.Round, 2.0, 64)
    inlay = Manifold.extrude(cs, kp.INLAY_T)
    plain = inlay
    import badge as bd
    bd.NAME, bd.REV = kp.BADGE
    txt = bd.badge()
    flush = Manifold.extrude(txt, kp.BADGE_DEPTH).translate([0, 0, kp.INLAY_T - kp.BADGE_DEPTH])
    raised = Manifold.extrude(txt, kp.BADGE_RAISE).translate([0, 0, kp.INLAY_T])
    inlay = plain - flush
    on_bed = [BED[0] / 2, BED[1] / 2, 0]                  # inlay + lettering must stay registered
    kp.write_stl(flush.translate(on_bed), os.path.join(out_dir, "deck_badge_flat.stl"))
    kp.write_stl((plain + raised).translate(on_bed), os.path.join(out_dir, "deck_inlay_raised_flat.stl"))
    inlay = inlay.translate(on_bed)
    wx = kp.OLED_WINDOW[0] + 2 * kp.ACRYLIC_PAD
    wy = kp.OLED_WINDOW[1] + 2 * kp.ACRYLIC_PAD
    window = Manifold.cube([wx, wy, kp.ACRYLIC_T], True).translate([0, 0, kp.ACRYLIC_T / 2])
    kp.write_stl(inlay, os.path.join(out_dir, "deck_inlay_flat.stl"))
    kp.write_stl(window, os.path.join(out_dir, "oled_window_flat.stl"))
    # v3.1: the OLED clamp's print copy (turned PCB-face down) comes straight from keypad_v3.py
    return dict(deck_inlay_mm=[round(iw - 2 * c, 2), round(ih - 2 * c, 2), kp.INLAY_T],
                oled_window_mm=[wx, wy, kp.ACRYLIC_T])


def centre_on_bed(path):
    import struct
    b = open(path, "rb").read(); n = struct.unpack("<I", b[80:84])[0]
    a = np.frombuffer(b[84:84 + n * 50], dtype=[("n", "<f4", 3), ("v", "<f4", (3, 3)), ("a", "<u2")]).copy()
    v = a["v"].reshape(-1, 3); mn, mx = v.min(0), v.max(0)
    v += np.array([BED[0] / 2 - (mn[0] + mx[0]) / 2, BED[1] / 2 - (mn[1] + mx[1]) / 2, -mn[2]], np.float32)
    a["v"] = v.reshape(-1, 3, 3)
    open(path, "wb").write(b[:84] + a.tobytes())


def gcode_stats(project):
    import zipfile
    g = zipfile.ZipFile(project).read("Metadata/plate_1.gcode").decode(errors="ignore")
    m = re.search(r"; total filament length \[mm\] : ([\d.]+)", g)
    t = re.search(r"; model printing time: ([^;]+);", g)
    return (float(m.group(1)) if m else 0.0), (t.group(1).strip() if t else "?")


def _case_blockers():
    import support_blockers
    return support_blockers.blocker_mesh()


def _coupon_blockers():
    import switch_coupon
    return switch_coupon.blockers()


def _tilted_blockers():
    import tilted_case
    return tilted_case.blockers(np.load(os.path.join(HERE, "parts", "keypad_case_tilted_matrix.npy")))


def _tilted_coupon_blockers():
    import switch_coupon
    return switch_coupon.blockers_tilted()


BLOCKERS = {"1b_case_upright": _case_blockers, "1_case_tilted": _tilted_blockers, "7_switch_coupon": _coupon_blockers,
            "7b_switch_coupon_tilted": _tilted_coupon_blockers}

PRE_PLACED = {"_frame_only.stl", "switch_fit_coupon.stl", "switch_fit_coupon_tilted.stl", "keypad_case_tilted.stl", "deck_inlay_flat.stl", "deck_badge_flat.stl", "deck_inlay_raised_flat.stl"}
COLOURS = {"orange": "#FF6A13", "charcoal": "#3A3D42"}


def pause_xml(z_top):
    """Bambu custom G-code: pause before the layer whose top is z_top (swap filament there)."""
    return "\n".join([
        '<?xml version="1.0" encoding="utf-8"?>',
        "<custom_gcodes_per_layer>", "<plate>", '<plate_info id="1"/>',
        f'<layer top_z="{z_top:.2f}" type="1" extruder="1" color="" extra="" gcode="M400 U1"/>',
        '<mode value="SingleExtruder"/>', "</plate>", "</custom_gcodes_per_layer>", ""])


def post_process(name, project):
    """Second colour for the inlay plates. Returns the CLI result or None."""
    import support_blockers as sb
    if name == "4_deck_inlay":
        badge = Manifold()
        import struct
        b = open(os.path.join(HERE, "parts", "deck_badge_flat.stl"), "rb").read(); n = struct.unpack("<I", b[80:84])[0]
        from manifold3d import Mesh
        v = np.frombuffer(b[84:84 + n * 50], dtype=[("n", "<f4", 3), ("v", "<f4", (3, 3)), ("a", "<u2")])["v"].reshape(-1, 3)
        u, inv = np.unique(np.round(v, 5), axis=0, return_inverse=True)
        badge = Manifold(Mesh(vert_properties=u.astype(np.float32), tri_verts=inv.reshape(-1, 3).astype(np.uint32)))
        return sb.apply_part(project, badge, name="GameKPD badge", extruder=2)
    if name == "4b_deck_inlay_single":
        lh0, lh = 0.2, 0.12                                # first layer, then 0.12 mm layers
        k = int(np.ceil((kp.INLAY_T + 1e-6 - lh0) / lh))
        z_top = lh0 + k * lh                               # first layer printed above the inlay top
        if z_top <= kp.INLAY_T + 1e-6: z_top += lh
        return sb.apply_part(project, None, custom_gcode_xml=pause_xml(z_top))
    return None


def stl_size(path):
    import struct
    b = open(path, "rb").read(); n = struct.unpack("<I", b[80:84])[0]
    v = np.frombuffer(b[84:84 + n * 50], dtype=[("n", "<f4", 3), ("v", "<f4", (3, 3)), ("a", "<u2")])["v"].reshape(-1, 3)
    mn, mx = v.min(0), v.max(0)
    return dict(width=float(mx[0] - mn[0]), depth=float(mx[1] - mn[1]), height=float(mx[2] - mn[2]),
                inside=bool(mn[0] >= 2 and mn[1] >= 2 and mx[0] <= BED[0] - 2 and mx[1] <= BED[1] - 2))


def flatten(kind, name):
    """Resolve a preset's `inherits` chain (the CLI does not) into one complete settings dict."""
    for d in (os.path.join(HERE, "presets"), os.path.join(SYS, kind)):
        p = os.path.join(d, f"{name}.json")
        if os.path.exists(p):
            cur = json.load(open(p, encoding="utf-8")); break
    else:
        raise FileNotFoundError(f"{kind} preset {name!r}")
    base = flatten(kind, cur["inherits"]) if cur.get("inherits") else {}
    base.update({k: v for k, v in cur.items() if k != "inherits"})
    return base


def flat_file(kind, name, out_dir):
    d = flatten(kind, name)
    d.update({"name": name, "from": "User" if os.path.exists(os.path.join(HERE, "presets", f"{name}.json")) else "system"})
    d.pop("instantiation", None)
    if kind == "process":
        d["curr_bed_type"] = "Textured PEI Plate"     # A1 mini stock plate (PETG has no Cool Plate temp)
    p = os.path.join(out_dir, f"{kind}_{name}.json".replace("@", "at").replace(" ", "_"))
    json.dump(d, open(p, "w", encoding="utf-8"), indent=1)
    return p, d


def flat_filament(spec, out_dir):
    """'Preset name' or 'Preset name|#RRGGBB' -> flattened filament file (colour baked in)."""
    name, _, colour = spec.partition("|")
    path, d = flat_file("filament", name, out_dir)
    if colour:
        d["default_filament_colour"] = [colour]; d["filament_colour"] = [colour]
        path = path.replace(".json", f"_{colour.lstrip('#')}.json")
        json.dump(d, open(path, "w", encoding="utf-8"), indent=1)
    return path


def slice_plate(name, stl, process, filament, out_dir):
    build = os.path.join(HERE, "_build"); os.makedirs(build, exist_ok=True)   # scratch: flat presets, logs
    flat = os.path.join(build, "flat_presets"); os.makedirs(flat, exist_ok=True)
    machine, _ = flat_file("machine", "Bambu Lab A1 mini 0.4 nozzle", flat)
    proc, pd = flat_file("process", process, flat)
    fil = ";".join(flat_filament(f, flat) for f in filament.split(";"))
    log = os.path.join(build, f"{name}.log")
    work = os.path.join(build, "work_" + name); os.makedirs(work, exist_ok=True)
    # parts are pre-centred on the bed: the CLI's auto-arrange drops parts when tree supports are on
    cmd = [BAMBU, "--debug", "1", "--arrange", "0", "--slice", "0",
           "--load-settings", f"{machine};{proc}", "--load-filaments", fil,
           "--outputdir", work, "--export-3mf", f"{name}.3mf", stl]
    with open(log, "w") as fh:
        rc = subprocess.run(cmd, stdout=fh, stderr=subprocess.STDOUT, timeout=1800).returncode
    res = json.load(open(os.path.join(work, "result.json")))
    shutil.move(os.path.join(work, f"{name}.3mf"), os.path.join(out_dir, f"{name}.3mf"))
    gcode = open(os.path.join(work, "plate_1.gcode"), errors="ignore").read()
    shutil.rmtree(work, ignore_errors=True)
    m = re.search(r"; total filament length \[mm\] : ([\d.]+)", gcode)
    t = re.search(r"; model printing time: ([^;]+);", gcode)
    return rc, res, (float(m.group(1)) if m else 0.0), (t.group(1).strip() if t else "?")


if __name__ == "__main__":
    parts = os.path.join(HERE, "parts"); projects = os.path.join(HERE, "projects")
    os.makedirs(parts, exist_ok=True); os.makedirs(projects, exist_ok=True)
    rep = {"flat_parts": flat_parts(parts)}
    for f in ("keypad_case.stl", "keypad_bottom.stl", "keypad_glow_ring.stl", "oled_clamp_flat.stl"):
        shutil.copy(os.path.join(V2, "out", f), os.path.join(parts, f))
    for f in os.listdir(parts):                     # centre every part on the bed, sitting at z = 0
        if f.endswith(".stl") and f not in PRE_PLACED: centre_on_bed(os.path.join(parts, f))
    import tilted_case                              # built from the centred upright case, already placed
    tilted_case.write(parts)
    import switch_coupon                            # already centred, in step with its blockers
    switch_coupon.write(os.path.join(parts, "switch_fit_coupon.stl"))
    switch_coupon.write_tilted(os.path.join(parts, "switch_fit_coupon_tilted.stl"))
    total_g, plates = 0.0, {}
    for name, (stl, proc, fil, rho, colour) in PLATES.items():
        rc, res, length, ptime = slice_plate(name, os.path.join(parts, stl), proc, fil, projects)
        pp = post_process(name, os.path.join(projects, f"{name}.3mf"))
        if pp is not None:
            rc = pp["return_code"]; res = pp
            length, ptime = gcode_stats(os.path.join(projects, f"{name}.3mf"))
        if name in BLOCKERS:                        # keep supports out of the switch clip pockets
            import support_blockers
            res = support_blockers.apply(os.path.join(projects, f"{name}.3mf"), BLOCKERS[name]())
            rc = res["return_code"]
            length, ptime = gcode_stats(os.path.join(projects, f"{name}.3mf"))
        pl = res["sliced_plates"][0]
        bb = stl_size(os.path.join(parts, stl))
        grams = length * np.pi * (1.75 / 2) ** 2 / 1000 * rho
        total_g += grams
        fits = bb["inside"] and bb["height"] <= BED[2]
        plates[name] = dict(ok=(rc == 0 and res["return_code"] == 0), message=res["error_string"],
                            process=proc, filament=fil, colour=colour, time=ptime, grams=round(grams, 1),
                            size_mm=[round(bb["width"], 1), round(bb["depth"], 1), round(bb["height"], 1)],
                            fits_a1_mini=bool(fits), warning=pl.get("warning_message", ""),
                            support_s=round(pl["feature_type_times"].get("Support", 0) + pl["feature_type_times"].get("Support interface", 0)))
    rep["plates"] = plates
    rep["total_grams"] = round(total_g)
    json.dump(rep, open(os.path.join(HERE, "report.json"), "w"), indent=1)
    print(json.dumps(rep, indent=1))
