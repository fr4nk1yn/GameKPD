// Glow-ring effects for the FCOB strip (rev3).
//
//   COMET CHASE  two rainbow comets with fading tails run around the ring over dark LEDs
//   HEARTBEAT    lub-dub pulses ripple out from LED 0; the heart rate follows how fast you
//                are pressing keys (55 bpm idle, up to 180 bpm), and the colour runs
//                red -> white-hot as it climbs
//   TRACER FIRE  every key press fires a tracer round around the ring; tapping B (reload)
//                sweeps a fresh magazine in. Dim amber rounds sit in the ring at rest
//   AURORA       slow green/blue/violet curtains drift through each other, with dark gaps
//   OFF
//
// Every effect draws into a small RGB buffer, then pushes it to the strip once per frame.
#include "led_fx.h"

#ifdef RGBLIGHT_ENABLE
#    include <string.h>

#    define N RGBLIGHT_LED_COUNT
#    define FRAME_MS 20
#    define FX_MAGIC 0xA5

fx_config_t fx = {FX_COMET, 6, FX_LEVELS};

static uint32_t saved_word;
static uint8_t  buf_r[N], buf_g[N], buf_b[N];
static uint16_t frame;
static uint16_t activity; // 0..1000: rises with each key press, decays over a few seconds

// ------------------------------------------------------------------ helpers
static uint8_t tri8(uint8_t x) { // triangle wave 0..254..0
    return x < 128 ? x * 2 : (255 - x) * 2;
}

static uint8_t sat8(uint16_t v) {
    return v > 255 ? 255 : v;
}

// v is 0-255 "effect brightness"; it is scaled to the brightness setting and max_brightness.
static void add_hsv(uint8_t i, uint8_t h, uint8_t s, uint8_t v) {
    uint8_t scaled = (uint32_t)v * RGBLIGHT_LIMIT_VAL * fx.bright / (255u * FX_LEVELS);
    if (!scaled) return;
    rgb_t c  = hsv_to_rgb((hsv_t){.h = h, .s = s, .v = scaled});
    buf_r[i] = sat8(buf_r[i] + c.r);
    buf_g[i] = sat8(buf_g[i] + c.g);
    buf_b[i] = sat8(buf_b[i] + c.b);
}

static uint8_t ring_dist(uint8_t a, uint8_t b) { // shortest way round the ring
    uint8_t d = a > b ? a - b : b - a;
    return d > N / 2 ? N - d : d;
}

// ------------------------------------------------------------------ COMET CHASE
static void fx_comet(void) {
    static uint16_t pos; // 8.8 fixed point
    const uint8_t   tail = 14, spacing = N / 2;
    pos          = (pos + 40 + fx.speed * 25) % (N * 256);
    uint8_t head = pos >> 8;
    for (uint8_t i = 0; i < N; i++) {
        uint8_t behind = ((head + N - i) % N) % spacing;
        if (behind >= tail) continue;
        uint8_t fade = tail - behind;
        add_hsv(i, (uint8_t)(frame - behind * 4), 255, (uint16_t)255 * fade * fade / (tail * tail));
    }
}

// ------------------------------------------------------------------ HEARTBEAT
#    define MAX_WAVES 6
typedef struct {
    uint16_t dist; // 8.8 fixed point, LEDs from the origin
    uint8_t  amp;
} wave_t;
static wave_t   waves[MAX_WAVES];
static uint32_t next_beat, dub_at;

static void spawn_wave(uint8_t amp) {
    uint8_t slot = 0;
    for (uint8_t w = 1; w < MAX_WAVES; w++)
        if (waves[w].amp < waves[slot].amp) slot = w;
    waves[slot] = (wave_t){0, amp};
}

static void fx_heartbeat(void) {
    uint32_t now = timer_read32();
    uint16_t bpm = 55 + activity / 8; // 55..180
    if (timer_expired32(now, next_beat)) {
        spawn_wave(255);              // lub
        dub_at    = now + 170;
        next_beat = now + 60000UL / bpm;
    }
    if (dub_at && timer_expired32(now, dub_at)) {
        spawn_wave(150);              // dub
        dub_at = 0;
    }
    uint8_t  heat = activity / 4;     // 0..250
    uint16_t adv  = 120 + fx.speed * 30;
    for (uint8_t w = 0; w < MAX_WAVES; w++) {
        if (!waves[w].amp) continue;
        waves[w].dist += adv;
        waves[w].amp = (uint16_t)waves[w].amp * 240 / 256;
        if ((waves[w].dist >> 8) > N / 2 + 3) waves[w].amp = 0;
    }
    for (uint8_t i = 0; i < N; i++) {
        uint16_t d = (uint16_t)ring_dist(i, 0) << 8;
        uint16_t v = 12;              // faint resting glow
        for (uint8_t w = 0; w < MAX_WAVES; w++) {
            if (!waves[w].amp) continue;
            uint16_t diff = d > waves[w].dist ? d - waves[w].dist : waves[w].dist - d;
            if (diff < 768) v += (uint32_t)waves[w].amp * (768 - diff) / 768;
        }
        add_hsv(i, heat / 10, 255 - heat / 2, sat8(v));
    }
}

// ------------------------------------------------------------------ TRACER FIRE
#    define MAX_TRACERS 8
typedef struct {
    uint16_t pos; // 8.8 fixed point
    uint8_t  life;
} tracer_t;
static tracer_t tracers[MAX_TRACERS];
static bool     reloading;
static uint16_t reload_pos;

static void fx_tracer(void) {
    uint16_t adv = 256 + fx.speed * 48; // 1.2..2.5 LEDs per frame
    for (uint8_t i = 0; i < N; i += 4) add_hsv(i, 28, 255, 40); // rounds in the magazine

    if (reloading) {
        reload_pos += adv / 2;
        uint8_t r = reload_pos >> 8;
        if (r >= N + 8) {
            reloading = false;
        } else {
            for (uint8_t i = 0; i < N && i <= r; i++) {
                uint8_t behind = r - i;
                add_hsv(i, 128, 200, behind < 8 ? 255 - behind * 28 : 30);
            }
        }
    }
    for (uint8_t t = 0; t < MAX_TRACERS; t++) {
        tracer_t *tr = &tracers[t];
        if (!tr->life) continue;
        tr->pos      = (tr->pos + adv) % (N * 256);
        tr->life     = tr->life > 6 ? tr->life - 6 : 0;
        uint8_t head = tr->pos >> 8;
        add_hsv(head, 40, 60, tr->life); // white-hot tip
        for (uint8_t k = 1; k <= 5; k++) add_hsv((head + N - k) % N, 16, 255, tr->life * (6 - k) / 7);
    }
}

// ------------------------------------------------------------------ AURORA
static void fx_aurora(void) {
    static uint16_t t;
    t += fx.speed + 1;
    for (uint8_t i = 0; i < N; i++) {
        uint8_t x = (uint16_t)i * 256 / N;
        uint8_t a = tri8((uint8_t)(x * 2 + (t >> 1)));
        uint8_t b = tri8((uint8_t)(x * 3 - (t >> 2) + 64));
        uint8_t v = (uint16_t)a * b >> 8;
        v         = (uint16_t)v * v >> 8; // deepen the dark gaps
        add_hsv(i, 96 + (tri8((uint8_t)(x + (t >> 3))) >> 1), 255, v);
    }
}

// ------------------------------------------------------------------ public
static uint32_t pack(void) {
    return (uint32_t)FX_MAGIC << 24 | (uint32_t)fx.bright << 16 | (uint32_t)fx.speed << 8 | fx.mode;
}

void fx_init(void) {
    uint32_t w = eeconfig_read_user();
    if ((w >> 24) == FX_MAGIC) {
        uint8_t mode = w & 0xFF, speed = (w >> 8) & 0xFF, bright = (w >> 16) & 0xFF;
        if (mode < FX_COUNT) fx.mode = mode;
        if (speed >= 1 && speed <= FX_LEVELS) fx.speed = speed;
        if (bright >= 1 && bright <= FX_LEVELS) fx.bright = bright;
    }
    saved_word = pack();
    // Static mode, so rgblight's own effects never overwrite these frames.
    rgblight_enable_noeeprom();
    rgblight_sethsv_noeeprom(0, 0, 0);
    rgblight_mode_noeeprom(RGBLIGHT_MODE_STATIC_LIGHT);
}

void fx_save(void) {
    uint32_t w = pack();
    if (w != saved_word) {
        eeconfig_update_user(w);
        saved_word = w;
    }
}

void fx_on_key(bool reload) {
    activity = activity + 45 > 1000 ? 1000 : activity + 45;
    if (reload) {
        reloading  = true;
        reload_pos = 0;
        return;
    }
    uint8_t slot = 0;
    for (uint8_t t = 1; t < MAX_TRACERS; t++)
        if (tracers[t].life < tracers[slot].life) slot = t;
    tracers[slot] = (tracer_t){0, 255};
}

void fx_step_mode(int8_t dir) {
    fx.mode = (fx.mode + FX_COUNT + dir) % FX_COUNT;
}

static uint8_t clamp_level(int8_t v) {
    return v < 1 ? 1 : v > FX_LEVELS ? FX_LEVELS : v;
}
void fx_step_speed(int8_t dir) {
    fx.speed = clamp_level(fx.speed + dir);
}
void fx_step_bright(int8_t dir) {
    fx.bright = clamp_level(fx.bright + dir);
}

const char *fx_mode_name(uint8_t mode) {
    switch (mode) {
        case FX_COMET:     return "COMET CHASE";
        case FX_HEARTBEAT: return "HEARTBEAT";
        case FX_TRACER:    return "TRACER FIRE";
        case FX_AURORA:    return "AURORA";
        default:           return "OFF";
    }
}

void fx_task(void) {
    static uint32_t timer;
    static bool     blank_sent;
    if (!rgblight_is_enabled() || timer_elapsed32(timer) < FRAME_MS) return;
    timer = timer_read32();
    frame++;
    if (activity) activity -= activity / 200 + 1;

    if (fx.mode == FX_OFF && blank_sent) return;
    memset(buf_r, 0, N);
    memset(buf_g, 0, N);
    memset(buf_b, 0, N);
    switch (fx.mode) {
        case FX_COMET:     fx_comet(); break;
        case FX_HEARTBEAT: fx_heartbeat(); break;
        case FX_TRACER:    fx_tracer(); break;
        case FX_AURORA:    fx_aurora(); break;
        default:           break;
    }
    blank_sent = fx.mode == FX_OFF;
    for (uint8_t i = 0; i < N; i++) rgblight_driver.set_color(i, buf_r[i], buf_g[i], buf_b[i]);
    rgblight_set();
}
#endif
