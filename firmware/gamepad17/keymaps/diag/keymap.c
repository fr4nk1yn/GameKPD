// Diagnostic firmware for gamepad17. Sends no keystrokes.
// Drives each candidate pin low in turn and reads all the others. Every closed
// switch shows up as "GPa->GPb": driving GPa low pulls GPb low, i.e. current
// flows from GPb (pulled-up, diode anode side) through the switch to GPa
// (cathode side). Output goes to `qmk console`.
// A raw HID packet whose first byte is 0xB0 jumps to the bootloader.
#include QMK_KEYBOARD_H
#include "print.h"
#include "raw_hid.h"
#include "matrix.h"

static const pin_t   pins[]  = {GP3, GP4, GP5, GP6, GP7, GP8, GP15, GP26, GP27, GP28, GP29};
static const uint8_t names[] = {3,   4,   5,   6,   7,   8,   15,   26,   27,   28,   29};
#define NP (sizeof(pins) / sizeof(pins[0]))

const uint16_t PROGMEM keymaps[][MATRIX_ROWS][MATRIX_COLS] = {
    [0] = LAYOUT_split_3x5_2(
        KC_NO, KC_NO, KC_NO, KC_NO, KC_NO,
        KC_NO, KC_NO, KC_NO, KC_NO, KC_NO,
        KC_NO, KC_NO, KC_NO, KC_NO,
                      KC_NO, KC_NO, KC_NO
    )
};

void matrix_init_custom(void) {
    for (uint8_t i = 0; i < NP; i++) gpio_set_pin_input_high(pins[i]);
}

static uint16_t state[NP];  // state[d] bit s = driving pin d low pulls pin s low
static uint16_t idle_low;
static uint32_t last_beat;

bool matrix_scan_custom(matrix_row_t current_matrix[]) {
    uint16_t now[NP];
    uint16_t idle = 0;
    for (uint8_t i = 0; i < NP; i++) if (!gpio_read_pin(pins[i])) idle |= 1u << i;
    for (uint8_t d = 0; d < NP; d++) {
        gpio_set_pin_output(pins[d]);
        gpio_write_pin_low(pins[d]);
        wait_us(30);
        now[d] = 0;
        for (uint8_t s = 0; s < NP; s++)
            if (s != d && !gpio_read_pin(pins[s])) now[d] |= 1u << s;
        gpio_set_pin_input_high(pins[d]);
        wait_us(30);
    }
    bool changed = idle != idle_low;
    for (uint8_t d = 0; d < NP; d++) if (now[d] != state[d]) changed = true;
    if (changed) {
        print("closed:");
        bool any = false;
        for (uint8_t d = 0; d < NP; d++)
            for (uint8_t s = 0; s < NP; s++)
                if (now[d] & (1u << s)) { uprintf(" GP%u->GP%u", names[d], names[s]); any = true; }
        if (!any) print(" none");
        if (idle) {
            print("  | low while idle:");
            for (uint8_t i = 0; i < NP; i++) if (idle & (1u << i)) uprintf(" GP%u", names[i]);
        }
        print("\n");
        for (uint8_t d = 0; d < NP; d++) state[d] = now[d];
        idle_low = idle;
    }
    if (timer_elapsed32(last_beat) > 10000) { last_beat = timer_read32(); print("diag alive\n"); }
    return false;
}

void raw_hid_receive(uint8_t *data, uint8_t length) {
    if (data[0] == 0xB0) bootloader_jump();
}
