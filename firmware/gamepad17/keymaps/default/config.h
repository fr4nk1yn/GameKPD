#pragma once

// B = tap for reload, hold for the _R2_LAYER "super" keys.
// HOLD_ON_OTHER_KEY_PRESS: pressing any key while B is down picks the layer
// immediately, so super keys fire on press instead of on release.
#define TAPPING_TERM 200
#define HOLD_ON_OTHER_KEY_PRESS
// CHORDAL_HOLD + get_chordal_hold() in keymap.c: only keys with their own R2 binding
// (Esc, 1-4) turn B into the layer key. W/A/S/D etc. settle B as a tap, so reload isn't lost.
#define CHORDAL_HOLD

// Double-tap RESET on the RP2040-Zero to enter the bootloader.
#define RP2040_BOOTLOADER_DOUBLE_TAP_RESET
#define RP2040_BOOTLOADER_DOUBLE_TAP_RESET_TIMEOUT 500U
