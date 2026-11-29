# GameKPD v3: Bambu Lab A1 mini print package

All plates were sliced with Bambu Studio 2.9 (A1 mini, 0.4 mm nozzle, Textured PEI plate) and fit
the 180 mm bed. Open a file from `projects/` and press **Print**. Every `.3mf` has the part placed,
the presets below applied, and sliced G-code.

| Plate | File | Filament | Process preset | Time | Weight |
|---|---|---|---|---|---|
| 1 | `1_case_tilted.3mf` | SUNLU PLA Matte, charcoal | Keypad Case Tilted 0.16mm | 8 h 57 m | 123 g |
| 1b | `1b_case_upright.3mf` (alternative) | SUNLU PLA Matte | Keypad Case 0.16mm | 5 h 20 m | 77 g |
| 2 | `2_bottom.3mf` | SUNLU PLA Matte, black/charcoal | Keypad Bottom 0.20mm | 55 m | 25 g |
| 3 | `3_glow_ring.3mf` | AMOLEN PETG Transparent | Keypad Glow Ring 0.16mm | 39 m | 10 g |
| 4 | `4_deck_inlay.3mf` | Bambu PLA Basic orange + SUNLU charcoal (**AMS lite**) | Keypad Inlay 0.12mm | 14 m | 2 g |
| 4b | `4b_deck_inlay_single.3mf` | orange, then charcoal (**no AMS**, pauses) | Keypad Inlay 0.12mm | 5 m | 1 g |
| 5 | `5_oled_window.3mf` | black PLA (or laser-cut 1 mm smoked acrylic) | Keypad Inlay 0.12mm | 3 m | 1 g |
| 7 / 7b | `7_switch_coupon.3mf`, `7b_switch_coupon_tilted.3mf` | same as the case | Keypad Case 0.16mm | 20 m / 1 h 5 m | 7 / 15 g |
| 8 | `8_oled_clamp.3mf` | any PLA (hidden) | Keypad Bottom 0.20mm | 5 m | 1 g |

Print one case (1 **or** 1b) and one inlay (4 **or** 4b). That totals about 155 g of SUNLU PLA Matte and 10 g of PETG.

The palm rest is no longer part of this package (it is a separate, unpublished project).

## Import the presets first (`presets/`)
In Bambu Studio, choose **File → Import → Import Configs…** and select every `.json` file in `presets/`. They appear
under *User presets* and inherit from Bambu's stock `@BBL A1M` presets.

**Filament presets**
- **SUNLU PLA Matte @BBL A1M:**
  - Temperatures: 215 °C nozzle (220 °C first layer), 60 °C textured PEI.
  - 13 mm³/s max flow, flow ratio 0.98, fan 100 %.
  - Matte PLA is filled, so it runs a little hotter and slower than plain PLA.
- **AMOLEN PETG Transparent @BBL A1M:**
  - Temperatures: 245 °C nozzle, 75 °C bed.
  - 6 mm³/s max flow, so it's slow and clear; flow ratio 0.96.
  - Fan 10–35 %, 1 mm retraction, 0.4 mm z-hop.
  - **Dry the spool first (65 °C, 6 h).** Wet PETG strings and goes cloudy.

**Process presets**
- **Keypad Case Tilted 0.16mm** (new in v3):
  - Organic tree supports inside the shell only; the frame needs none.
  - 6 mm brim, because the part is 124 mm tall.
  - 4 walls for the screw bosses, aligned scarf seam, 20 % gyroid.
- **Keypad Case 0.16mm:** the same, for the upright print; 4 mm brim.
- **Keypad Glow Ring 0.16mm:**
  - Solid: 8 walls + 100 % infill, so it diffuses evenly.
  - Walls at 50/70 mm/s so the layers fuse clear; monotonic top and bottom.
- **Keypad Bottom 0.20mm** and **Keypad Inlay 0.12mm** are unchanged from v2.

## The case: pinky side up 30° on a snap-off frame
v3.1 change: the case used to print thumb side up 45°. In that slice, 5 % of the visible faces hung more than 30°, so the
slicer put supports on them and you saw surface problems. It now prints the other way round, pinky side up, tilted 30°.

`../tools/orient_case.py` scores every build direction on the case's visible surfaces (the sloped top plus the outer
walls). It now also rejects any direction where more than 1 % of those faces hang more than 30°:

| Orientation | Visible faces hanging > 30° | Visible surface with layer steps > 0.10 mm | Switch pockets from vertical |
|---|---|---|---|
| Upright | 0 % | 54 % | 2–23° |
| v2: back up 45° | 7.3 % | 46 % | 28–62° |
| v3: thumb side up 45° | 5.0 % | 41 % | 41–61° |
| Pinky side up 45° (first try at your request) | 13 % | 55 % | 29–52° |
| **v3.1: pinky side up 30°** | **0.1 %** | **51 %** | **15–36°** |

Notes on the choice:
- **45° in either direction** leaves visible wall faces hanging, and the slicer supports them.
- **30°** removes those overhangs, and the switch pockets end up much gentler than the 62° your tilted coupon (7b)
  passed. Its layer-step share is a little higher than at 45°, but those are fine steps on the gently curved top,
  not overhangs.
- **Thumb side up 30°** scores the same; pinky side up is your call.

`check_show_faces.py` reads the sliced G-code and counts support that touches a visible face:
- **Top surface:** 15 stray points.
- **Outer walls:** none.
- **Rim bottom edge:** about 1,000 points. That edge sits on the glow ring and is hidden.

**The frame** (green in `../renders/print_case_tilted_a.png` / `_b.png`) is a 1.4 mm wall that drops from the outer lip of the case's bottom rim to the bed:
- **Hidden contact:** the rim is the face that sits on the glow ring, so marks there are hidden.
- **Snap-off teeth:** it touches the rim only through 0.6 mm teeth, 3 mm on and 2 mm off.
- **Teardrop windows:** an egg-shaped lower part closes to a point with 55° flanks, so no window needs support. The
  drops get smaller as they go up, and alternate stacks are offset like rising bubbles.
- **Material:** the frame is about 17 cm³ (21 g).

Snap or twist the frame off, then sand any nubs off the rim so it sits flat on the ring.

The glow-ring groove splits the rim into two lips. The frame carries the outer one. At 30° the inner lip hangs too far
to print on its own, so tree supports carry it. It's on the hidden underside, so sand those nubs flat along with the
frame's.

## Switch pockets and supports
Each MX switch's clips catch on a 0.8 mm ledge under a 1.5 mm lip. Plates 1, 1b, 7 and 7b include a **support
blocker** over every switch pocket (a red part in Bambu Studio), so no support grows onto the ledges. Don't delete
the blockers.

`check_switch_pockets.py` reads the sliced G-code (it undoes the tilt for plate 1). For both case prints:
- **0** support points on any clip ledge, and **0** in any switch hole.
- Some tree branches pass through the open space below the pockets, as in v2. They come out with the rest of the
  support.

Results are in `../review/pocket_check_*.json`.

## Hardware
- **Case to ring to bottom:** 6 × M2.5 × 10 pan-head self-tapping screws. The pilot holes are 2.2 mm and 7 mm deep.
  - Drive each screw in once to cut the thread, back it out, then fit the parts.
  - Snug only; PLA strips if over-tightened.
- **OLED clamp:** 2 × M2.5 × 6 self-tapping screws. v3.1's clamp has arms that slope down to its bosses; it prints PCB-face down.
- **Heat-set option:** `../out_heatset/` has the case, bottom and ring for M3 heat-set inserts plus M3 × 8 screws, the
  same hardware as the boombox. See `../README.md` for how to slice that version.
- **Feet:** 3M bumpons (12.7 mm) go over the screw heads.
- **Weight pockets:** fill them with steel BBs and slow epoxy, about 71 g.

## Tips
- **Order:** print plate 3 (glow ring) and plate 2 (bottom) first, and check the tongue-and-groove fit before the
  8-hour case print.
- **AMOLEN PETG:**
  - Glue stick on the textured PEI isn't needed at 75 °C, but use it if the ring's thin loop lifts.
  - Let the bed cool before removing the ring; PETG can pull flakes off PEI.
- **SUNLU PLA Matte:** if the matte finish looks patchy, raise the nozzle to 220 °C; matte PLA evens out hotter.

## Rebuilding
Run `../run.sh print/prepare_print.py`. It re-exports the parts from `../out/`, lays the flat parts down, rebuilds the
tilted case and its frame (`tilted_case.py`), adds the pocket blockers, and re-slices every plate with the Bambu Studio
CLI. Scratch files go to `_build/`.
