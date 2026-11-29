# GameKPD v3: contoured left-hand keypad, floating glow-ring case

Ergonomic left-hand keypad for a large hand:
- 17 Cherry MX keys: 14 finger keys plus 3 thumb keys.
- Splay: pinky 8°, ring 4°, inner index −3° (the other way).
- Contoured rows and 8° tent.
- Thumb arc placed where your v7p's thumb keys are.
- The case sits on a translucent PETG glow ring lit by an FCOB strip, so it looks like it floats.
- RP2040-Zero, 0.91" OLED, hand-wired.

v3 is the current revision (v1 and v2 are not included in this repo).

## v3.1 revision (2026-11-17, after your review)
| You said | Change |
|---|---|
| Sharp areas round the OLED and K51 / K52 | **Deck raised and rolled.** The deck sat 11–18 mm below K51 / K52 with a 3–6 mm gap, a 72° drop. It now sits 1–3 mm below them and rolls toward the outside (`DECK_Z` −9 → 2.2, `DECK_PITCH` 14 → 9°, `DECK_ROLL` 11°). **OLED raised 3.3 mm, flattened (pitch 15 → 5°) and moved 2.5 mm right**, away from the K43 / K52 corner. Every pad-to-pad step round the OLED and deck is now ≤ 45° (was 61–75°) |
| A fractal dip under the OLED (also in v2) | **New top-surface fill.** The old Clough-Tocher interpolation overshot in the narrow, steep gaps and left a crinkled dip. The fill is now a thin plate solved together with the key pads, so it leaves each pad tangentially (no folds at pad edges) and is clamped so it can't dip. The mesh is 2.5× finer. Anything left standing above the surface is trimmed (pad-plate overhangs on falling edges, about 7 mm³). The shell is a uniform 4.0 mm |
| You have enough strip to wrap the whole base | **The strip runs the full ring path:** 467 mm, cut at **74 LEDs (~462 mm)**. The firmware count is 74 and the brightness cap is 22 (~383 mA worst case). Only the USB opening stays dark |
| The palm rest doesn't need to be part of the case, and it blocks the glow ring | **Palm rest removed:** no cut-out and no magnet pads on the front wall. It's a separate project now, `../../palm-rest`, with your TPU / leather WIP, the old tray and the keypad's outline |

Also:
- **OLED clamp:** its bosses now hang to wherever the shell's underside actually is, and are trimmed to stay 0.8 mm under the top surface. The clamp's arms slope down to them. Screws: 2 × M2.5 × 6 with 4.2–4.6 mm of thread.
- **Rounded rim:** smoother (40-segment rounding, 1 mm sampling), so the small diamond facets on the rim are gone.

## What changed from v2
| | v2 | v3 |
|---|---|---|
| Thumb arc | pivot (32, −137), keys at 97/82/67° | pivot (23.3, −135.7), keys at 88.3/73.3/58.3°. Fitted to v7p within ~1 mm (`tools/fit_thumbs.py`). The row slopes down like v7p; keys still follow the arc |
| OLED | flat to the deck, loose in its pocket | right of K43, above the thumb row, turned −10° to follow it; held by a printed clamp + 2 × M2.5 × 6 |
| MCU bay | board-length slot, end stop across the far end | 0.4 mm longer slot, 10 mm open past the far end for wires, two corner stops that take USB-C insertion force |
| Unlit wall | whole back-right corner | only ±11 mm round the USB opening: the ring glows down the whole right side |
| LED strip | case laid out for 1.8 mm, pockets in the ring at the bosses | case laid out for the 2.7 mm FCOB; bosses moved in, strip clears every screw thread by ≥ 0.86 mm, no ring pockets (ring stays 1.9 mm+) |
| Screws | M3 self-tapping | **M2.5 × 10 pan-head self-tapping** × 6 (default) or M3 heat-set inserts (see below) |
| Case print | back up 45° on a pointed-arch frame | **pinky side up 30°** (v3.1; v3 was thumb side up 45°, which left visible faces hanging) on a snap-off frame with **teardrop windows** |
| Keycaps | low-profile saddle | same family, checked on v3; solid homing bar (no trapped resin void); Mono 2 plate with spares |
| Presets | stock Bambu filaments | SUNLU PLA Matte + AMOLEN transparent PETG filament presets |
| Firmware | no matrix yet | [`../firmware/gamepad17/rev3/keyboard.json`](../firmware/gamepad17/rev3/keyboard.json): rev2 pins and layout + OLED + LED strip |

## Size and checks (from `out/report.json`)
- **Size:** 147.5 × 118 mm, 38 mm tall with feet. Home-row cap tops sit 34.5 mm above the desk.
- **No collisions:** every interference check reads 0 mm³ (switches, caps pressed, strip, ring, bottom plate, MCU, OLED, clamp).
- **Key spacing:** the closest pressed caps are 0.98 mm apart (K23 / K33), same as v2.
- **Weight:** the pockets take ~71 g of steel shot + epoxy.
- **Strip:** its path round the ring is 467 mm; cut the strip at 74 LEDs (~462 mm). Only the USB opening is dark.
- **Shell:** 4.0 mm everywhere (`web_thickness.py`).

## Fasteners
- **Default: M2.5 self-tapping.** 6 × M2.5 × 10 pan-head (PT / DIN 7981 style). Pilots are 2.2 mm and 7 mm deep, with 4.9 mm of thread engagement. Add 2 × M2.5 × 6 for the OLED clamp.
- **Option: the boombox hardware.** `out_heatset/` has the case, bottom and ring built for M3 heat-set inserts (4.0 × 5.5 mm hole, 7.2 mm bosses) with 6 × M3 × 8 pan-head screws. The OLED clamp still uses M2.5 × 6. To print that variant tilted, run:
  `KP_FASTENER=m3_heatset ./run.sh keypad_v3.py && ./run.sh print/prepare_print.py`.
  This rebuilds `out/` as the heat-set version; run `./run.sh keypad_v3.py` again to go back.

## Files
- `keypad_v3.py`: parametric model → `out/*.stl` + `out/report.json`
- `keypad_v3_assembly.FCStd`: FreeCAD assembly with every part, coloured. The script makes a printed part a solid only if FreeCAD accepts the converted shape; in v3.1 none pass FreeCAD's strict shape check (float32 STL triangulation), so every part is a mesh. The STLs are the print files either way. Rebuild it with `"C:\Program Files\FreeCAD 1.1\bin\freecadcmd.exe" tools\assemble_freecad.py`.
- `renders/v3_*.png`: views of the assembly (`v3_oled_closeup.png` shows the v3.1 OLED / deck area)
- `print/`: A1 mini print package (see `print/README.md`)
- `keycaps/`: resin keycaps (see `keycaps/RESIN_PRINTING.md`)
- `WIRING.md`: matrix, pins, diodes, assembly order
- [`../firmware/`](../firmware/): QMK firmware (`gamepad17/rev3` is this case)
- `tools/`:
  - `fit_thumbs.py`: thumb fit to v7p
  - `orient_case.py`: print-orientation search
  - `assemble_freecad.py`: builds the FreeCAD assembly
- `review/gemini_critique.json`: independent critique (see below)

Run anything with `./run.sh <script>`. It uses uv + Python 3.13, which has prebuilt wheels for manifold3d and triangle.

## Independent review (Gemini 3.1 Pro, 2026-11-17)
Gemini had the brief, the numbers and five renders, but not my reasoning:

| Gemini point | Outcome |
|---|---|
| Nothing stops the RP2040-Zero being pushed in by USB-C insertion force | **Fixed.** Corner backstops at the far end |
| Heat-set bosses would be too thin | **Fixed.** The heat-set variant uses 7.2 mm bosses (1.6 mm wall). The 6.4 mm boss is only for M2.5 self-tappers |
| The OLED's retention wasn't specified | **Fixed.** Printed clamp + 2 × M2.5 |
| 87 mm unlit on the back wall | **Fixed in v3.1:** the strip now runs the whole ring |
| Angled switch holes may sag and lose clip retention | Already tested: the tilted coupon (7b) clipped well at 62° with the 14.1 mm hole (2026-11-13). v3's steepest pocket is 61° |
| LED heat could soften the plastic | The firmware caps brightness at ~11 % (~400 mA total), so not a concern |

## Not done / open
- **Firmware not compiled.** The QMK MSYS install here can't run `qmk`: its Python is missing from `C:\QMK_MSYS\clang64\bin`. `keyboard.json` uses the same pins and matrix as `gamepad17/rev2`, which you've already built. Running `qmk setup` (or reinstalling QMK MSYS) will let it compile.
- **Wiring clearance:** under the lowest switches it's 3.5 mm, the same as v2. Lay the diodes flat (see `WIRING.md`).
