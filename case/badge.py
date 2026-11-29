"""GameKPD badge for the deck inlay: text outlines as a manifold3d CrossSection.

Coordinates are the inlay's own frame (deck facet frame): x across the deck, y front -> back,
centred on the inlay. Text runs front -> back with letter tops toward the keys (-x), the same
way a book spine reads bottom-to-top.
"""
import numpy as np
from matplotlib.textpath import TextPath
from matplotlib.font_manager import FontProperties
from manifold3d import CrossSection, FillRule

NAME, REV = "GameKPD", "v8"
FONT = dict(family="Segoe UI Black")   # Windows font; heavy strokes survive a 0.4 mm nozzle
NAME_H = 5.4          # mm, cap height of "GameKPD"
REV_H = 3.6           # mm, cap height of "v8"
LINE_GAP = 1.3        # mm between the two lines
MAX_LEN = 30.0        # mm, longest line along the inlay (inlay is ~36 mm)


def _text(s, cap_h):
    p = TextPath((0, 0), s, size=1.0, prop=FontProperties(**FONT))
    cap = TextPath((0, 0), "H", size=1.0, prop=FontProperties(**FONT)).get_extents().y1
    polys = [np.asarray(q) * (cap_h / cap) for q in p.to_polygons(closed_only=True) if len(q) >= 3]
    # TrueType: outer contours run clockwise, counters counter-clockwise. Split by winding so
    # overlapping outlines union and counters (D, P, 8 ...) always cut, whatever the font.
    area = lambda q: 0.5 * np.sum(q[:, 0] * np.roll(q[:, 1], -1) - np.roll(q[:, 0], -1) * q[:, 1])
    outers = [q[::-1] for q in polys if area(q) < 0]         # make CCW for a positive fill
    holes = [q for q in polys if area(q) > 0]
    cs = CrossSection([q.tolist() for q in outers], FillRule.Positive)
    if holes:
        cs = cs - CrossSection([q.tolist() for q in holes], FillRule.Positive)
    return cs


def badge(name=NAME, rev=REV):
    a = _text(name, NAME_H)
    b = _text(rev, REV_H)
    ax0, ay0, ax1, ay1 = a.bounds()
    if ax1 - ax0 > MAX_LEN:                                  # shrink to fit the inlay length
        k = MAX_LEN / (ax1 - ax0)
        a, b = a.scale([k, k]), b.scale([k, k])
        ax0, ay0, ax1, ay1 = a.bounds()
    bx0, by0, bx1, by1 = b.bounds()
    # line 2 right-aligned under line 1
    b = b.translate([ax1 - bx1, ay0 - LINE_GAP - by1])
    both = a + b
    x0, y0, x1, y1 = both.bounds()
    both = both.translate([-(x0 + x1) / 2, -(y0 + y1) / 2])
    return both.rotate(90)                                   # text +x -> +y, letter tops -> -x


def min_stroke_ok(cs, stroke):
    """True if every glyph part survives an inward offset of stroke/2 (i.e. strokes >= stroke)."""
    eroded = cs.offset(-stroke / 2, 0)
    return len(eroded.decompose()) >= len(cs.decompose()), len(cs.decompose()), len(eroded.decompose())
