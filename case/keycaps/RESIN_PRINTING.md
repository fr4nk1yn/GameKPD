# Keycaps: resin printing (Anycubic Photon Mono 2, SUNLU ABS-like resin)

Low-profile MX caps in the KLP Lame family (an original shape, sized for this keypad):

| Cap | Count | Shape |
|---|---|---|
| `cap_saddle.stl` | 13 (+1 spare) | Shallow cylindrical dish across the key; front and back edges roll off so the finger glides along the curled column |
| `cap_homing.stl` | 1 | Saddle + a soft raised dash (K32, middle-finger home) |
| `cap_thumb.stl` | 3 (+1 spare) | The saddle turned 90°, so the thumb glides sideways along the arc |

They're 18 × 18 mm and 5.4 mm tall, with 2.4 mm corner radii to echo the case's 3 mm rim. When pressed, the nearest caps are 1.24 mm apart and 3.2 mm from the case.

## Files (`out/`)
- `resin_plate_mono2.stl`: all 19 caps (17 + 2 spares), tilted 55°, 5 mm above the plate, laid out within the 143 × 89 mm Photon Mono 2 plate (128 × 67 mm footprint). Import it without moving anything, then add supports.
- `stem_fit_test.stl`: four short stems with cross clearances of −0.02, +0.02, +0.06 and +0.10 mm (1–4 notches). Print it first with the settings below, then try each stem on a switch. The right one pushes on firmly and pulls off without cracking. If that isn't notch 2 (the default `STEM_TOL = 0.04` sits between notches 2 and 3), set `STEM_TOL` in `keycaps.py` and run `../run.sh keycaps/keycaps.py`.
- `cap_*.stl`: single caps, upright.

## Supports (Photon Workshop, Lychee or Chitubox)
- Tilt is already 55° about the cap's glide axis, so the stem cavity is open to the side and doesn't cup resin.
- Light-to-medium supports, about 0.3 mm tips, **only on the skirt edge and the underside**. Keep supports off the top (dished) surface: tip marks there show and are felt.
- No hollowing or drain holes. The caps are already thin shells, open at the bottom.

## Starting settings (SUNLU ABS-like on the Mono 2)
These are starting points from SUNLU / Anycubic guidance for ABS-like resin on this 4K mono printer. Calibrate exposure with a resin test print (or the stem test) on your vat before printing the plate.

| Setting | Value |
|---|---|
| Layer height | 0.05 mm |
| Normal exposure | 2.4–2.5 s (start at 2.5 s) |
| Bottom exposure | 25–30 s |
| Bottom layers | 5 |
| Transition layers | 4–6 |
| Light-off delay | 0.5–1.0 s |
| Lift distance | 6 mm |
| Lift / retract speed | 2 / 3 mm/s (ABS-like resin is thicker than standard; slow peels are gentler on the thin skirts) |
| Room / resin temperature | 22–25 °C. Below 20 °C, add ~30 % exposure and slow the lift. |

Tuning against the stem fit:
- **Stems too tight** (crack or won't seat): the resin is overexposed. Drop 0.2 s, or move up one notch.
- **Stems loose:** underexposed, or the cross is too big. Raise 0.2 s, or move down one notch.

## Post-processing
1. Wash for 5–6 min in ≥ 95 % IPA (or a wash station). Flush the stem crosses with a syringe of clean IPA so no resin cures inside them.
2. Let the caps dry fully (30 min) before curing. Wet IPA under UV gives a white haze.
3. Cut supports off **before** curing, while the resin is still slightly flexible. Sand the skirt-edge nubs with 400 → 800 grit wet.
4. Cure for 3–5 min at 405 nm, turning the caps halfway. Don't over-cure: ABS-like resin gets brittle, and the stem is the part that flexes.
5. Optional: a light matte clear coat evens out the sheen and hides layer lines on the dish.

Resin needed: about 12 ml for the plate, supports included.
