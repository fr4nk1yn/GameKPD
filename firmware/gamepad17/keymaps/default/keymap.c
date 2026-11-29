#include QMK_KEYBOARD_H
#include "led_fx.h"

enum layers {
    _BASE,
    _R2_LAYER,
    _FX         // LED FX menu (rev3): hold the top-left key to open it
};

enum custom_keycodes {
    FX_MENU = SAFE_RANGE, // base: hold 0.6 s to open the menu. In the menu: tap to close
    FX_PREV,              // previous / next effect
    FX_NEXT,
    FX_SPDD,              // speed down / up
    FX_SPDU,
    FX_BRTD,              // brightness down / up
    FX_BRTU
};

const uint16_t PROGMEM keymaps[][MATRIX_ROWS][MATRIX_COLS] = {
    [_BASE] = LAYOUT_split_3x5_2(
        FX_MENU, KC_Q,    KC_X,    KC_E,    KC_R,
        KC_LSFT, KC_A,    KC_W,    KC_D,    KC_F,
        KC_LCTL, KC_Z,    KC_S,    KC_C,
                          KC_V,    KC_SPC,  LT(_R2_LAYER, KC_B)
    ),

    [_R2_LAYER] = LAYOUT_split_3x5_2(
        KC_ESC,  KC_TRNS, KC_TRNS, KC_1,    KC_2,
        KC_TRNS, KC_TRNS, KC_TRNS, KC_TRNS, KC_3,
        KC_TRNS, KC_TRNS, KC_TRNS, KC_4,
                          KC_NO,   KC_NO,   LT(_R2_LAYER, KC_B)
    ),

    // W/S pick the effect, A/D speed, Q/E brightness; top-left key or Space closes.
    // Every other key is blocked so nothing reaches the game while the menu is open.
    [_FX] = LAYOUT_split_3x5_2(
        FX_MENU, FX_BRTD, KC_NO,   FX_BRTU, KC_NO,
        KC_NO,   FX_SPDD, FX_PREV, FX_SPDU, KC_NO,
        KC_NO,   KC_NO,   FX_NEXT, KC_NO,
                          KC_NO,   FX_MENU, KC_NO
    )
};

#ifdef RGBLIGHT_ENABLE
#    define MENU_HOLD_MS 600     // hold the top-left key this long to open the menu
#    define MENU_IDLE_MS 20000   // the menu closes itself after 20 s without a press

static bool     menu_key_down;
static uint32_t menu_key_time, menu_last_press;

static void menu_close(void) {
    layer_off(_FX);
    fx_save();
}
#endif

// ---- B: tap = reload, hold = super layer, without ever losing the reload ----
// A "super key" is one whose R2 entry does something (Esc, 1-4). KC_TRNS keys
// (W/A/S/D...) and KC_NO keys don't count: pressing them never needs the layer.
static bool is_super_key(keypos_t key) {
    uint16_t kc = keymap_key_to_keycode(_R2_LAYER, key);
    return kc != KC_TRNS && kc != KC_NO && !IS_QK_LAYER_TAP(kc);
}

// Inside the tapping term: B becomes the layer key only when the other key is a super key.
// Anything else settles B as a tap right away, so B goes out before that key.
bool get_chordal_hold(uint16_t tap_hold_keycode, keyrecord_t *tap_hold_record,
                      uint16_t other_keycode, keyrecord_t *other_record) {
    return is_super_key(other_record->event.key);
}

// Past the tapping term B is held as the layer. If no super key was used before
// B is let go, B is still sent on release (held for B_LATE_TAP_MS so every game sees it).
#define B_LATE_TAP_MS 30
static bool     r2_used, b_late_down;
static uint32_t b_late_time;

void keyboard_post_init_user(void) {
    // Always start in NKRO mode (works regardless of QMK version / saved EEPROM state).
    keymap_config.nkro = true;
#ifdef RGBLIGHT_ENABLE
    fx_init();
#endif
}

bool process_record_user(uint16_t keycode, keyrecord_t *record) {
    bool pressed = record->event.pressed;
    (void)pressed;                        // unused on boards without the LED strip
    if (pressed && layer_state_is(_R2_LAYER) && is_super_key(record->event.key)) r2_used = true;
    if (keycode == LT(_R2_LAYER, KC_B) && !record->tap.count) { // B settled as the layer key
        if (pressed) {
            r2_used = false;
        } else if (!r2_used) {
            register_code(KC_B);          // released in housekeeping_task_user
            b_late_down = true;
            b_late_time = timer_read32();
#ifdef RGBLIGHT_ENABLE
            fx_on_key(true);
#endif
        }
    }
#ifdef RGBLIGHT_ENABLE
    if (layer_state_is(_FX)) {
        if (pressed) menu_last_press = timer_read32();
    } else if (pressed && keycode != KC_NO && keycode < SAFE_RANGE) {
        if (IS_QK_LAYER_TAP(keycode)) {
            if (record->tap.count) fx_on_key(true); // B tapped: reload
        } else {
            fx_on_key(false);
        }
    }
#endif
    switch (keycode) {
        case FX_MENU:
#ifdef RGBLIGHT_ENABLE
            if (pressed && layer_state_is(_FX)) {
                menu_close();
            } else {
                menu_key_down = pressed;
                menu_key_time = timer_read32();
            }
#endif
            return false;
#ifdef RGBLIGHT_ENABLE
        case FX_PREV: if (pressed) fx_step_mode(-1);   return false;
        case FX_NEXT: if (pressed) fx_step_mode(1);    return false;
        case FX_SPDD: if (pressed) fx_step_speed(-1);  return false;
        case FX_SPDU: if (pressed) fx_step_speed(1);   return false;
        case FX_BRTD: if (pressed) fx_step_bright(-1); return false;
        case FX_BRTU: if (pressed) fx_step_bright(1);  return false;
#endif
    }
    return true;
}

void housekeeping_task_user(void) {
    if (b_late_down && timer_elapsed32(b_late_time) >= B_LATE_TAP_MS) {
        unregister_code(KC_B);
        b_late_down = false;
    }
#ifdef RGBLIGHT_ENABLE
    if (menu_key_down && timer_elapsed32(menu_key_time) >= MENU_HOLD_MS) {
        menu_key_down   = false;
        menu_last_press = timer_read32();
        layer_on(_FX);
    }
    if (layer_state_is(_FX) && timer_elapsed32(menu_last_press) >= MENU_IDLE_MS) menu_close();
    fx_task();
#endif
}


#ifdef OLED_ENABLE
// OLED loop: GameKPD v8 logo for SPLASH_MS, then one run of the stickman animation, repeat.
// While the LED FX menu is open, the screen shows the menu instead.
#    include <string.h>
#    define SG_NO_DEFAULT_TASK          // use the player below, not the one in stickman_guns.c
#    include "stickman_guns.c"          // frames generated by make_anim.py
#    include "gamekpd_logo.h"

#    ifndef SPLASH_MS
#        define SPLASH_MS 2500
#    endif
#    ifndef OLED_IDLE_OFF_MS
#        define OLED_IDLE_OFF_MS 60000  // blank after 60 s without input (burn-in)
#    endif

// The case mounts the OLED upside down. 180 degrees is done by the display itself
// (segment/COM remap), so the raw logo and animation frames need no changes.
oled_rotation_t oled_init_user(oled_rotation_t rotation) {
    return OLED_ROTATION_180;
}

static bool     showing_logo = true;
static bool     needs_draw   = true;   // draw the current logo/frame on the next pass
static bool     menu_shown;
static uint16_t anim_step;
static uint32_t phase_timer;

#    ifdef RGBLIGHT_ENABLE
static void write_bar(uint8_t level) {
    for (uint8_t i = 1; i <= FX_LEVELS; i++) oled_write_char(i <= level ? '#' : '-', false);
}

// Rows stay under 21 characters: a full row wraps the cursor onto the next page.
static void render_fx_menu(void) {
    char count[4] = {'0' + fx.mode + 1, '/', '0' + FX_COUNT, 0};
    oled_set_cursor(0, 0);
    oled_write_P(PSTR("LED FX "), false);
    oled_write(count, false);
    oled_write_P(PSTR("  ESC:EXIT"), false);
    oled_advance_page(true);

    const char *name = fx_mode_name(fx.mode);
    oled_write_P(PSTR("W/S "), false);
    oled_write_char(' ', true);
    oled_write(name, true);
    for (uint8_t n = strlen(name); n < 12; n++) oled_write_char(' ', true);
    oled_advance_page(true);

    oled_write_P(PSTR("A/D SPEED  "), false);
    write_bar(fx.speed);
    oled_advance_page(true);

    oled_write_P(PSTR("Q/E BRIGHT "), false);
    write_bar(fx.bright);
    oled_advance_page(true);
}
#    endif

bool oled_task_user(void) {
    if (last_input_activity_elapsed() > OLED_IDLE_OFF_MS) {
        if (is_oled_on()) {
            oled_off();
            showing_logo = true;        // wake up on the logo
            needs_draw   = true;
        }
        return false;
    }
    oled_on();

#    ifdef RGBLIGHT_ENABLE
    if (layer_state_is(_FX)) {
        if (!menu_shown) {
            oled_clear();
            menu_shown = true;
        }
        render_fx_menu();               // only changed characters are sent to the screen
        return false;
    }
#    endif
    if (menu_shown) {                   // menu just closed: restart the loop on the logo
        menu_shown   = false;
        showing_logo = true;
        needs_draw   = true;
    }

    if (showing_logo) {
        if (needs_draw) {
            oled_write_raw_P(gamekpd_logo, sizeof(gamekpd_logo));
            needs_draw  = false;
            phase_timer = timer_read32();
        } else if (timer_elapsed32(phase_timer) >= SPLASH_MS) {
            showing_logo = false;
            anim_step    = 0;
            needs_draw   = true;
        }
    }
    if (!showing_logo) {
        if (!needs_draw && timer_elapsed32(phase_timer) >= pgm_read_word(&sg_seq_ms[anim_step])) {
            if (++anim_step >= SG_SEQ_LEN) {
                showing_logo = true;    // animation finished: back to the logo
                needs_draw   = true;
                return false;
            }
            needs_draw = true;
        }
        if (needs_draw) {
            oled_write_raw_P(sg_frames[pgm_read_byte(&sg_seq_frame[anim_step])], 512);
            needs_draw  = false;
            phase_timer = timer_read32();
        }
    }
    return false;
}
#endif
