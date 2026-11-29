#!/usr/bin/env python3
"""Add a support blocker over every switch pocket to a sliced Bambu case project, then re-slice it.

The clip ledge under each switch hole is only 0.8 mm wide and prints fine unsupported, but on the
tilted key pads the slicer sees it as an overhang and grows tree-support tips into the pocket, where
leftover support would stop the MX clips seating.

    python support_blockers.py [projects/1_case.3mf]
"""
import os, sys, re, json, zipfile, shutil, subprocess, struct
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import keypad_v3 as kp
from manifold3d import Manifold

BAMBU = r"C:\Program Files\Bambu Studio\bambu-studio.exe"
BLOCK_HALF = 8.4          # pocket is 15.6 wide (7.8 half); the key pad is 19.05 (9.5 half)
BLOCK_Z = (-10.0, 0.3)    # facet frame: below the pocket up to just above the pad surface


def stl_min(path):
    b = open(path, "rb").read(); n = struct.unpack("<I", b[80:84])[0]
    v = np.frombuffer(b[84:84 + n * 50], dtype=[("n", "<f4", 3), ("v", "<f4", (3, 3)), ("a", "<u2")])["v"]
    return v.reshape(-1, 3).min(0).astype(float)


def blocker_mesh():
    F = kp.build_facets()
    keys = [f for f in F.values() if f.kind == "key"]
    zmin = min(f.place(kp.switch_below()).bounding_box()[2] for f in keys)
    F = kp.build_facets(kp.FLOOR_GAP - zmin)
    h = BLOCK_HALF
    blk = kp.union([f.place(kp.box(-h, h, -h, h, *BLOCK_Z)) for f in F.values() if f.kind == "key"])
    # model frame -> bed frame (same shift prepare_print applied to the case STL)
    up = kp.BASE_T + kp.FOOT_H - kp.FOOT_RECESS
    shift = stl_min(os.path.join(HERE, "parts", "keypad_case.stl")) - stl_min(os.path.join(kp.OUT, "keypad_case.stl"))
    blk = blk.translate(list(shift + [0, 0, up]))
    return blk.trim_by_plane([0, 0, 1], 0.0)              # nothing below the bed


def mesh_xml(man, oid, offset):
    m = man.to_mesh()
    v = np.asarray(m.vert_properties)[:, :3] - offset; t = np.asarray(m.tri_verts)
    vs = "\n".join(f'     <vertex x="{a:.6f}" y="{b:.6f}" z="{c:.6f}"/>' for a, b, c in v)
    ts = "\n".join(f'     <triangle v1="{a}" v2="{b}" v3="{c}"/>' for a, b, c in t)
    return (f'  <object id="{oid}" p:UUID="0002{oid:04d}-81cb-4c03-9d28-80fed5dfa1dc" type="model">\n'
            f'   <mesh>\n    <vertices>\n{vs}\n    </vertices>\n    <triangles>\n{ts}\n    </triangles>\n   </mesh>\n  </object>\n'), len(t)


def add_blockers(src, dst, blk=None):
    """blk: blocker solid in bed coordinates (default: every keypad switch pocket)."""
    add_part(src, dst, blocker_mesh() if blk is None else blk, "support_blocker", "switch pocket blockers")


def add_part(src, dst, man, subtype="normal_part", name="part 2", extruder=None, filament_colours=None,
             custom_gcode_xml=None, extra_files=None, settings=None):
    """Add `man` (bed coordinates) as a second part of the single object in a Bambu 3MF.

    subtype: normal_part | support_blocker | modifier_part ...; extruder: filament slot for the part.
    filament_colours: optional list of hex colours written to the project settings.
    custom_gcode_xml: optional Metadata/custom_gcode_per_layer.xml contents (pauses, colour changes).
    extra_files: optional {path in the 3MF: text}, e.g. Metadata/layer_heights_profile.txt.
    settings: optional {key: value} overrides for the project's process settings.
    """
    z = zipfile.ZipFile(src)
    files = {n: z.read(n) for n in z.namelist()}
    top = files["3D/3dmodel.model"].decode()
    tr = re.search(r'<component [^>]*transform="([^"]+)"', top).group(1)
    off = np.array([float(x) for x in tr.split()[9:12]])
    blk = man
    if filament_colours:
        cfgj = json.loads(files["Metadata/project_settings.config"])
        nfil = len(cfgj.get("filament_settings_id", [])) or len(filament_colours)
        # the CLI leaves some per-filament arrays at one entry; pad them so every list matches
        for k, v in list(cfgj.items()):
            if (k.startswith("filament_") or k == "default_filament_colour") and isinstance(v, list) and len(v) == 1 and nfil > 1:
                cfgj[k] = v * nfil
        cfgj["filament_colour"] = list(filament_colours) + [filament_colours[-1]] * (nfil - len(filament_colours))
        files["Metadata/project_settings.config"] = json.dumps(cfgj, indent=4, ensure_ascii=False).encode("utf-8")
    if settings:
        cfgj = json.loads(files["Metadata/project_settings.config"])
        cfgj.update(settings)
        files["Metadata/project_settings.config"] = json.dumps(cfgj, indent=4, ensure_ascii=False).encode("utf-8")
    for n, d in (extra_files or {}).items():
        files[n] = d.encode() if isinstance(d, str) else d
    if custom_gcode_xml:
        files["Metadata/custom_gcode_per_layer.xml"] = custom_gcode_xml.encode()
    if blk is None:                                         # settings-only change
        _write(files, dst); return
    xml, nt = mesh_xml(blk, 2, off)
    # sub-model: case mesh is object 1, blocker becomes object 2
    sub = files["3D/Objects/object_1.model"].decode()
    sub = sub.replace("  </object>\n </resources>", "  </object>\n" + xml + " </resources>", 1)
    files["3D/Objects/object_1.model"] = sub.encode()
    # top-level object: renumber 2 -> 3 and add a second component
    comp = re.search(r'(<component [^>]*objectid="1"[^>]*/>)', top).group(1)
    comp2 = comp.replace('objectid="1"', 'objectid="2"').replace("00010000-", "00010001-")
    top = top.replace(comp, comp + "\n    " + comp2)
    top = top.replace('<object id="2" ', '<object id="3" ').replace('<item objectid="2"', '<item objectid="3"')
    files["3D/3dmodel.model"] = top.encode()
    cfg = files["Metadata/model_settings.config"].decode()
    part1 = re.search(r'(    <part id="1".*?</part>\n)', cfg, re.S).group(1)
    mtx = re.search(r'key="matrix" value="([^"]+)"', part1).group(1)
    ext = f'      <metadata key="extruder" value="{extruder}"/>\n' if extruder else ""
    part2 = (f'    <part id="2" subtype="{subtype}">\n'
             f'      <metadata key="name" value="{name}"/>\n'
             f'      <metadata key="matrix" value="{mtx}"/>\n' + ext +
             f'      <mesh_stat face_count="{nt}" edges_fixed="0" degenerate_facets="0" facets_removed="0" facets_reversed="0" backwards_edges="0"/>\n'
             f'    </part>\n')
    cfg = cfg.replace(part1, part1 + part2).replace('<object id="2">', '<object id="3">')
    files["Metadata/model_settings.config"] = cfg.encode()
    _write(files, dst)


def _write(files, dst):
    for n in [n for n in files if n.startswith("Metadata/plate_1.gcode")]:
        del files[n]                                       # stale G-code; re-sliced below
    with zipfile.ZipFile(dst, "w", zipfile.ZIP_DEFLATED) as out:
        for n, d in files.items():
            out.writestr(n, d)


def reslice(path, work):
    os.makedirs(work, exist_ok=True)
    name = os.path.basename(path)
    cmd = [BAMBU, "--debug", "1", "--slice", "0", "--outputdir", work, "--export-3mf", name, path]
    result = os.path.join(work, "result.json")
    if os.path.exists(result): os.remove(result)
    proc = subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.STDOUT)
    # the CLI sometimes finishes writing everything and then never exits: stop waiting once
    # result.json has been written and a grace period has passed
    import time
    t0, done_at = time.time(), None
    while proc.poll() is None and time.time() - t0 < 1800:
        if done_at is None and os.path.exists(result): done_at = time.time()
        if done_at and time.time() - done_at > 30: proc.kill(); break
        time.sleep(1)
    res = json.load(open(result))
    if res["return_code"] == 0:
        shutil.move(os.path.join(work, name), path)
    return res


def apply_part(proj, man, **kw):
    """add_part() on a sliced project, then re-slice it in place. Returns the CLI result."""
    tmp = proj + ".tmp.3mf"
    add_part(proj, tmp, man, **kw)
    res = reslice(tmp, os.path.join(HERE, "_build", "work_parts"))
    if res["return_code"] == 0:
        shutil.move(tmp, proj)
    return res


def apply(proj, blk=None):
    """Add blockers to a sliced project and re-slice it in place. Returns the CLI result."""
    tmp = proj + ".tmp.3mf"
    add_blockers(proj, tmp, blk)
    res = reslice(tmp, os.path.join(HERE, "_build", "work_blockers"))
    if res["return_code"] == 0:
        shutil.move(tmp, proj)
    return res


if __name__ == "__main__":
    proj = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "projects", "1_case.3mf")
    res = apply(proj)
    print("reslice:", res["return_code"], res["error_string"])
