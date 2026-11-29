"""Build keypad_v3_assembly.FCStd from out/*.stl (run inside FreeCAD: GUI macro, MCP, or freecadcmd).

Printed parts become solids (Part::Feature) where FreeCAD accepts the converted shape as valid; the
rest stay meshes (Mesh::Feature): their float32 STL triangulation has tiny self-intersections that
FreeCAD's shape check rejects. The STLs in out/ are the print files either way. Preview parts (caps,
switches, boards, strip) are meshes.

    "C:\\Program Files\\FreeCAD 1.1\\bin\\freecadcmd.exe" tools\\assemble_freecad.py
"""
import os, sys
import FreeCAD as App
import Mesh, Part

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__))) if "__file__" in globals() else \
    os.getcwd()  # GUI macro: run with the case folder as working directory
OUT = os.path.join(HERE, "out")
FC = os.path.join(HERE, "keypad_v3_assembly.FCStd")

# name, stl, colour (r, g, b), transparency %, make solid
PARTS = [
    ("Case",        "keypad_case.stl",        (0.20, 0.21, 0.23), 0,  True),
    ("GlowRing",    "keypad_glow_ring.stl",   (0.55, 0.90, 1.00), 45, True),
    ("Bottom",      "keypad_bottom.stl",      (0.12, 0.12, 0.13), 0,  True),
    ("DeckInlay",   "keypad_deck_inlay.stl",  (1.00, 0.42, 0.07), 0,  True),
    ("DeckBadge",   "keypad_deck_badge.stl",  (0.23, 0.24, 0.26), 0,  True),
    ("OledWindow",  "oled_window.stl",        (0.05, 0.05, 0.06), 30, True),
    ("OledClamp",   "oled_clamp.stl",         (0.30, 0.30, 0.30), 0,  True),
    ("Keycaps",     "../keycaps/out/preview_on_keypad_saddle.stl", (0.86, 0.85, 0.82), 0, False),
    ("ThumbCaps",   "../keycaps/out/preview_on_keypad_thumb.stl",  (0.86, 0.85, 0.82), 0, False),
    ("HomingCap",   "../keycaps/out/preview_on_keypad_homing.stl", (1.00, 0.42, 0.07), 0, False),
    ("Switches",    "preview_switches.stl",   (0.15, 0.15, 0.15), 0,  False),
    ("LedStrip",    "preview_strip.stl",      (1.00, 1.00, 0.95), 0,  False),
    ("RP2040Zero",  "preview_mcu.stl",        (0.10, 0.45, 0.20), 0,  False),
    ("Oled091",     "preview_oled.stl",       (0.10, 0.20, 0.60), 0,  False),
]


def build(make_solids=True):
    if App.listDocuments().get("keypad_v3_assembly"):
        App.closeDocument("keypad_v3_assembly")
    doc = App.newDocument("keypad_v3_assembly")
    gui = App.GuiUp
    for name, stl, rgb, tr, solid in PARTS:
        p = os.path.join(OUT, stl)
        if not os.path.exists(p):
            continue
        m = Mesh.Mesh(p)
        o = None
        if solid and make_solids:
            try:                                  # solid only if FreeCAD accepts it as valid
                sh = Part.Shape(); sh.makeShapeFromMesh(m.Topology, 0.05)
                sol = Part.makeSolid(sh)
                try:
                    r = sol.removeSplitter()
                    if r.isValid(): sol = r
                except Exception:
                    pass
                if sol.isValid():
                    o = doc.addObject("Part::Feature", name); o.Shape = sol
            except Exception:
                o = None
        if o is None:                             # kept as a mesh (the STL is the print file anyway)
            o = doc.addObject("Mesh::Feature", name); o.Mesh = m
        if gui:
            v = o.ViewObject
            v.ShapeColor = rgb; v.Transparency = tr
            if hasattr(v, "Lighting"):
                v.Lighting = "Two side"
    doc.recompute()
    doc.saveAs(FC)
    return doc


if __name__ in ("__main__", "assemble_freecad") or True:
    solids = os.environ.get("KP_SOLIDS", "1") == "1"
    build(solids)
    print("saved", FC)
