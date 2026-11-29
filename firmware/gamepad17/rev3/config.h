// GameKPD v8 case: rev2 key matrix + 0.91" 128x32 OLED + 74-LED FCOB strip (160 LED/m, ~462 mm, full ring path).
// OLED on I2C0 (SDA GP0, SCL GP1); strip data on GP2. Same wiring as the gamekpd bench test.
#pragma once

#define I2C_DRIVER I2CD0
#define I2C1_SDA_PIN GP0            // QMK names these I2C1_* whichever RP2040 I2C block is used
#define I2C1_SCL_PIN GP1
#define I2C1_CLOCK_SPEED 400000     // QMK default is 100 kHz; 400 kHz cuts OLED stalls on key scanning 4x

#define OLED_I2C_TIMEOUT 10         // QMK default 100 ms: a bus glitch would stall key scanning that long
                                    // (a 32-byte block takes <1 ms at 400 kHz)
#define OLED_DISPLAY_128X32
#define OLED_TIMEOUT 0              // the keymap blanks the screen itself (see OLED_IDLE_OFF_MS)

