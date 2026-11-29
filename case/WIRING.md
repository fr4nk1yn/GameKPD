# GameKPD v3: hand-wiring

Everything is hand-wired with 1N4148 diodes and silicone wire to a Waveshare RP2040-Zero (no headers).
The firmware matrix is in [`../firmware/gamepad17/rev3/keyboard.json`](../firmware/gamepad17/rev3/keyboard.json) (diode direction COL2ROW).

## Parts
- 17 × Cherry MX (or MX-compatible) switches
- 17 × 1N4148 diodes (through-hole)
- Silicone wire: 28 AWG for rows and columns, 26 AWG for the LED strip's 5 V and GND
- RP2040-Zero, 0.91" 128×32 SSD1306 I²C OLED, 5 × 2.7 mm FCOB addressable strip, 74 LEDs (~462 mm) cut from your reel
- 220–470 µF electrolytic capacitor (strip power), optional 330 Ω resistor in the strip data line
- Kapton tape for under the MCU and over solder joints near the bottom plate

## Matrix (4 rows × 5 columns)
Same pins and matrix as your current `gamepad17/rev2` firmware, so its keymap
(`LAYOUT_split_3x5_2`) works on v3 unchanged.

| | C0 GP28 | C1 GP27 | C2 GP26 | C3 GP6 | C4 GP3 |
|---|---|---|---|---|---|
| **R0 GP4** (top row) | K11 pinky | K21 ring | K31 middle | K41 index | K51 inner index |
| **R1 GP5** (home row) | K12 | K22 | K32 (homing) | K42 | K52 |
| **R2 GP15** (bottom row) | K13 | K23 | K33 | K43 | — |
| **R3 GP7** (thumbs) | — | — | T1 | T2 | T3 |

Every pin above sits on the RP2040-Zero's two long edges, so nothing needs the pads on the far
end. The bay still leaves 10 mm free past the far end, in case you want those pins later.

Other connections:

| Signal | RP2040-Zero pad |
|---|---|
| OLED SDA | GP0 |
| OLED SCL | GP1 |
| OLED VCC / GND | 3V3 / GND |
| LED strip DIN | GP2 (optional 330 Ω in series, at the MCU end) |
| LED strip 5 V / GND | 5V / GND (capacitor across them at the strip's input end) |

Check each pad name against the silkscreen on your board before soldering.

## Diodes
- One diode per switch, soldered to the switch's **left pin** (seen from below). The diode's
  **cathode (black band)** points to the row wire (COL2ROW: column → switch → diode → row).
- Bend the diode body flat against the switch housing, so it stays inside the 3.5 mm gap under the
  lowest switch (K13 / the thumb keys are the tightest).
- Join each row's diode cathodes with one wire. Strip short windows in the insulation where it
  meets each diode leg ("window stripping"), so a row is one unbroken wire.

## Columns
- One wire per column, connected to the **other** pin of every switch in that column.
- C2, C3 and C4 also pick up T1, T2 and T3. Run each thumb branch from that column's bottom key
  (K33, K43 and K52 respectively). They're short runs across the gap above the thumb cluster.

## Order of work
1. Fit all switches into the case (they snap in from the top), with caps off.
2. Solder the diodes, then the rows, then the columns. Test each switch for continuity row↔column
   with the diode in the forward direction.
3. Solder ~120 mm leads to the RP2040-Zero **before** fitting it: GP3–GP7, GP15, GP26–GP28,
   GP0–GP2, 3V3, 5V and GND. The board goes in **face down** (BOOT/RESET buttons toward the bottom plate),
   USB-C first into the back-wall opening, then push it up against the shelf. The two corner stops at
   the far end take the cable's push; the bottom plate's keepers hold it up from below.
4. OLED: wire 4 leads, drop the module into its pocket glass-first (smoked window already in), then
   fit the printed clamp with 2 × M2.5 × 6 self-tapping screws. Snug only. The clamp presses on the
   PCB, not the glass.
5. LED strip: peel and stick it to the inside of the glow ring. Start at the **thumb side of the USB
   opening** and run **clockwise seen from above** (down the right side first). It goes all the
   way round and ends at the other side of the USB opening: cut it at 74 LEDs (~462 mm; the path
   is 467 mm). Keep the arrows pointing away from the start.
6. Close up: ring onto the case tongue, bottom plate on, 6 × M2.5 × 10 self-tapping screws, then
   the bumpons over the screw heads.

## Firmware notes
- `gamepad17/rev3/keyboard.json` holds the matrix, layout and LED strip; `rev3/config.h` sets up the OLED.
  Build and flash as described in [`../firmware/README.md`](../firmware/README.md).
- `RGBLIGHT_LED_COUNT`: count the strip's LEDs after cutting (74 for the full ring, 6.25 mm per LED).
- Bootloader: hold K11 (top-left, bootmagic) while plugging in, or keep `QK_BOOT` on a layer.
