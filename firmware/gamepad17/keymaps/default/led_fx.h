// Glow-ring effects for the FCOB strip (rev3). Picked from the LED FX menu layer.
#pragma once
#include QMK_KEYBOARD_H

enum fx_mode { FX_COMET, FX_HEARTBEAT, FX_TRACER, FX_AURORA, FX_OFF, FX_COUNT };

#define FX_LEVELS 8 // steps for speed and brightness (brightness is a share of max_brightness)

typedef struct {
    uint8_t mode;   // enum fx_mode
    uint8_t speed;  // 1..FX_LEVELS
    uint8_t bright; // 1..FX_LEVELS
} fx_config_t;

extern fx_config_t fx;

void        fx_init(void);              // load saved settings, take over the strip
void        fx_task(void);              // call every loop; draws a frame every 20 ms
void        fx_on_key(bool reload);     // a key was pressed (reload = B tapped)
void        fx_step_mode(int8_t dir);
void        fx_step_speed(int8_t dir);
void        fx_step_bright(int8_t dir);
void        fx_save(void);              // write settings to EEPROM if they changed
const char *fx_mode_name(uint8_t mode);
