"""Stickman weapon-escalation animation for a 128x32 SSD1306 OLED.

Outputs (into the directory given as argv[1], default ./out):
  preview.gif        - 4x scaled, OLED-styled preview
  preview_1x.gif     - true-size 1-bit GIF
  stickman_guns.c    - QMK-ready frames + player (oled_write_raw_P format)
"""
import math, os, random, sys
from PIL import Image, ImageDraw

W, H = 128, 32
GROUND = 31
OUT = sys.argv[1] if len(sys.argv) > 1 else "out"
os.makedirs(OUT, exist_ok=True)
random.seed(7)

frames = []  # list of (Image mode "1", duration_ms)


# --------------------------------------------------------------- world state
class World:
    def __init__(self):
        self.bullets = []   # [x, y, len, speed]
        self.casings = []   # [x, y, vx, vy]
        self.floor = []     # casings lying on the ground (x)
        self.smoke = []     # [x, y, r, life]
        self.booms = []     # [x, y, t, size]
        self.rockets = []   # [x, y, speed]
        self.debris = []    # [x, y, vx, vy]

    def step(self):
        for b in self.bullets:
            b[0] += b[3]
        self.bullets = [b for b in self.bullets if b[0] < W + 4]
        nc = []
        for c in self.casings:
            c[0] += c[2]; c[1] += c[3]; c[3] += 0.6
            if c[1] >= GROUND:
                if 0 <= c[0] < W:
                    self.floor.append(int(c[0]))
            else:
                nc.append(c)
        self.casings = nc
        ns = []
        for s in self.smoke:
            s[1] -= 0.4; s[0] -= 0.3; s[3] -= 1
            if s[3] > 0:
                ns.append(s)
        self.smoke = ns
        for r in self.rockets:
            r[0] += r[2]; r[2] = min(r[2] + 0.6, 9)
            self.smoke.append([r[0] - 2, r[1] + random.choice((-1, 0, 1)), 1, 5])
        hit = [r for r in self.rockets if r[0] >= 112]
        for r in hit:
            self.boom(116, r[1], 2)
        self.rockets = [r for r in self.rockets if r[0] < 112]
        for bm in self.booms:
            bm[2] += 1
        self.booms = [bm for bm in self.booms if bm[2] < 6 + bm[3] * 2]
        nd = []
        for d in self.debris:
            d[0] += d[2]; d[1] += d[3]; d[3] += 0.5
            if d[1] < GROUND and -2 < d[0] < W + 2:
                nd.append(d)
        self.debris = nd

    def boom(self, x, y, size):
        self.booms.append([x, y, 0, size])
        for _ in range(4 + size * 3):
            a = random.uniform(math.pi, 2 * math.pi)
            sp = random.uniform(1.5, 2.5 + size)
            self.debris.append([x, y, math.cos(a) * sp, math.sin(a) * sp])

    def draw(self, d):
        for x in self.floor:
            d.point((x, GROUND), 1)
        for b in self.bullets:
            d.line((b[0], b[1], b[0] + b[2], b[1]), 1)
        for c in self.casings:
            d.point((int(c[0]), int(c[1])), 1)
        for s in self.smoke:
            r = s[2] + (5 - s[3]) * 0.4
            d.ellipse((s[0] - r, s[1] - r, s[0] + r, s[1] + r), outline=1)
        for r in self.rockets:
            x, y = int(r[0]), int(r[1])
            d.line((x, y, x + 5, y), 1)
            d.point((x + 6, y), 1)
            d.line((x, y - 1, x + 3, y - 1), 1)
            d.line((x, y + 1, x + 3, y + 1), 1)
            d.point((x - 1, y - 2), 1); d.point((x - 1, y + 2), 1)
        for bm in self.booms:
            x, y, t, size = bm
            r = t * (1.5 + size * 0.6)
            if t < 3:
                d.ellipse((x - r, y - r, x + r, y + r), fill=1)
            else:
                d.ellipse((x - r, y - r, x + r, y + r), outline=1)
                r2 = r - 3
                if r2 > 1 and t < 5:
                    d.ellipse((x - r2, y - r2, x + r2, y + r2), outline=1)
        for p in self.debris:
            d.point((int(p[0]), int(p[1])), 1)


# --------------------------------------------------------------- drawing
def stick(d, x0, arms, legs="stand", lean=0):
    """Draw stickman. x0 = body x. arms: list of hand points. lean shifts head."""
    hx = x0 + lean
    d.ellipse((hx - 3, 2, hx + 3, 8), outline=1)
    d.line((hx, 9, x0, 20), 1)
    if legs == "stand":
        d.line((x0, 20, x0 - 4, 30), 1)
        d.line((x0, 20, x0 + 4, 30), 1)
    elif legs == "brace":
        d.line((x0, 20, x0 - 6, 30), 1)
        d.line((x0, 20, x0 + 4, 30), 1)
    elif legs == "fly":
        d.line((x0, 20, x0 + 6, 27), 1)
        d.line((x0, 20, x0 + 8, 24), 1)
    sx, sy = x0 + lean // 2, 12
    for (ax, ay) in arms:
        d.line((sx, sy, ax, ay), 1)


def flash(d, x, y, size):
    d.line((x, y, x + 2 + size * 2, y), 1)
    d.line((x, y, x + 1 + size, y - 1 - size), 1)
    d.line((x, y, x + 1 + size, y + 1 + size), 1)
    if size >= 2:
        d.line((x, y - 1, x + size * 2, y - 1), 1)
        d.line((x, y + 1, x + size * 2, y + 1), 1)


def emit(img, dur, shake=0):
    if shake:
        dx, dy = random.choice([(-1, 0), (1, 0), (0, 1), (0, -1), (1, 1), (-1, -1)])
        dx *= shake; dy *= shake
        out = Image.new("1", (W, H), 0)
        out.paste(img, (dx, dy))
        img = out
    frames.append((img, dur))


X0 = 14
world = World()


def render(weapon_fn, recoil=0, fire=False, shake=0, dur=70, **kw):
    img = Image.new("1", (W, H), 0)
    d = ImageDraw.Draw(img)
    world.draw(d)
    weapon_fn(d, recoil, fire, **kw)
    emit(img, dur, shake)


# ---- weapons: each draws stickman + gun; returns muzzle position via attr
def pistol(d, r, fire, **_):
    hx, hy = X0 + 9 - r, 13 - r
    stick(d, X0 - r // 2, [(hx, hy), (X0 + 2, 20)], lean=-r)
    d.line((hx, hy - 1, hx + 4, hy - 1), 1)        # slide
    d.line((hx, hy, hx, hy + 1), 1)                # grip
    if fire:
        flash(d, hx + 5, hy - 1, 0)
pistol.muzzle = (X0 + 14, 12)


def rifle(d, r, fire, **_):
    x = X0 - r
    stick(d, x, [(x + 2, 15), (x + 8, 15)], lean=-r)
    d.rectangle((x - 2, 13, x + 9, 14), fill=1)    # receiver
    d.line((x + 10, 13, x + 16, 13), 1)            # barrel
    d.line((x - 4, 14, x - 4, 16), 1)              # stock
    d.line((x - 3, 15, x - 1, 15), 1)
    d.line((x + 4, 15, x + 5, 18), 1)              # mag
    d.line((x + 2, 12, x + 5, 12), 1)              # sight
    if fire:
        flash(d, x + 17, 13, 1)
rifle.muzzle = (X0 + 18, 13)


def minigun(d, r, fire, spin=0, **_):
    x = X0 - r
    stick(d, x, [(x + 3, 16), (x + 7, 16)], legs="brace", lean=-1 - r)
    d.rectangle((x - 1, 16, x + 9, 21), outline=1)  # body
    d.line((x + 2, 15, x + 6, 15), 1)               # handle
    d.line((x + 10, 17, x + 10, 20), 1)
    for i, yy in enumerate((17, 18, 19, 20)):
        if (i + spin) % 2 == 0:
            d.line((x + 11, yy, x + 22, yy), 1)
        else:
            d.line((x + 11, yy, x + 14, yy), 1)
            d.line((x + 17, yy, x + 22, yy), 1)
    d.line((x + 21, 16, x + 21, 21), 1)              # barrel clamp
    # ammo belt drooping to the ground
    for i in range(6):
        d.point((x + 1 - i % 2, 22 + i * 1.5), 1)
    if fire:
        flash(d, x + 23, 18 + (spin % 2), 2)
minigun.muzzle = (X0 + 24, 18)


def launcher(d, r, fire, loaded=True, **_):
    x = X0 - r
    stick(d, x, [(x + 3, 14), (x + 7, 14)], legs="brace", lean=-r)
    d.rectangle((x - 9, 9, x + 12, 12), outline=1)   # tube
    d.line((x - 10, 8, x - 10, 13), 1)               # rear bell
    d.line((x + 13, 8, x + 13, 13), 1)               # front bell
    d.line((x + 4, 13, x + 4, 15), 1)                # grip
    d.rectangle((x + 1, 7, x + 3, 8), outline=1)     # sight
    if loaded:
        d.line((x + 14, 10, x + 16, 10), 1)
        d.line((x + 14, 11, x + 16, 11), 1)
        d.point((x + 17, 10), 1); d.point((x + 17, 11), 1)
    if fire:
        d.line((x - 11, 10, x - 15, 8), 1)           # backblast
        d.line((x - 11, 11, x - 16, 11), 1)
        d.line((x - 11, 12, x - 15, 14), 1)
launcher.muzzle = (X0 + 14, 10)


def cannon(d, r, fire, charge=0, x_off=0, legs="brace", **_):
    x = X0 - r + x_off
    # carriage wheel + barrel
    d.ellipse((x + 4, 20, x + 14, 30), outline=1)
    d.point((x + 9, 25), 1)
    # tapered barrel: rear y 8..24, muzzle y 11..21
    d.polygon([(x - 2, 8), (x + 70, 11), (x + 70, 21), (x - 2, 24)], outline=1)
    for bx in (x + 10, x + 30, x + 50):
        t = (bx - x) / 72
        top = 8 + 3 * t; bot = 24 - 3 * t
        d.line((bx, top, bx, bot), 1)
        d.line((bx + 1, top, bx + 1, bot), 1)
    d.rectangle((x + 70, 9, x + 74, 23), outline=1)   # muzzle ring
    d.ellipse((x - 6, 13, x - 2, 19), outline=1)      # cascabel
    # stickman hanging on the rear handle
    stick(d, x - 10, [(x - 5, 15), (x - 5, 17)], legs=legs, lean=-1)
    if charge:
        cx, cy = x + 76, 16
        for i in range(charge * 2):
            a = i * math.pi / max(1, charge) + charge
            rr = 10 - charge
            d.point((cx + math.cos(a) * rr, cy + math.sin(a) * rr), 1)
        d.ellipse((cx - charge // 2, cy - charge // 2, cx + charge // 2, cy + charge // 2), fill=1)


def idle(fn, n, dur=90, **kw):
    for _ in range(n):
        world.step()
        render(fn, dur=dur, **kw)


def eject(x, y, vx=-0.8):
    world.casings.append([x, y, vx + random.uniform(-0.4, 0.4), -2.5 - random.uniform(0, 1)])


def swap(old_fn, new_fn):
    """Toss old weapon over shoulder, new one appears."""
    def empty(d, r, fire, **_):
        stick(d, X0, [(X0 + 3, 20), (X0 - 3, 20)])
    def look(d, r, fire, **_):
        stick(d, X0, [(X0 + 5, 9), (X0 - 3, 20)])
        d.line((X0 + 5, 8, X0 + 7, 6), 1)          # thumb-over-shoulder toss
    world.step(); render(look, dur=120)
    for _ in range(3):
        world.step(); render(empty, dur=90)
    world.step(); render(new_fn, dur=150)


# ================================================================ SEQUENCE
# 1) Pistol: pop pop pop
idle(pistol, 4, dur=110)
for _ in range(3):
    mx, my = pistol.muzzle
    world.bullets.append([mx, my, 1, 9])
    eject(X0 + 9, 11, -0.5)
    render(pistol, recoil=2, fire=True, dur=60)
    world.step(); render(pistol, recoil=1, dur=60)
    for _ in range(3):
        world.step(); render(pistol, dur=70)
idle(pistol, 4, dur=110)
swap(pistol, rifle)

# 2) Rifle: three 3-round bursts
idle(rifle, 3, dur=100)
for _burst in range(3):
    for _ in range(3):
        mx, my = rifle.muzzle
        world.bullets.append([mx, my, 3, 11])
        eject(X0 + 5, 12)
        render(rifle, recoil=1, fire=True, dur=50)
        world.step(); render(rifle, dur=40)
        world.step()
    for _ in range(4):
        world.step(); render(rifle, dur=70)
idle(rifle, 3, dur=100)
swap(rifle, minigun)

# 3) Minigun: spin up, BRRRT, spin down
for i in range(6):
    world.step(); render(minigun, spin=i, dur=110 - i * 12)
for i in range(28):
    mx, my = minigun.muzzle
    world.bullets.append([mx, my + (i % 2), 4, 12])
    if i % 2 == 0:
        eject(X0 + 4, 16, -1.2)
    world.step()
    render(minigun, recoil=i % 2, fire=True, spin=i, shake=1 if i % 3 == 0 else 0, dur=40)
for i in range(6):
    world.step(); render(minigun, spin=i, dur=50 + i * 15)
idle(minigun, 4, dur=110)
swap(minigun, launcher)

# 4) Rocket launcher: aim, FWOOSH, boom
idle(launcher, 5, dur=110)
world.rockets.append([X0 + 14, 10, 2])
render(launcher, recoil=2, fire=True, loaded=False, dur=60)
world.smoke += [[X0 - 14, 10, 2, 6], [X0 - 16, 12, 1, 5]]
for i in range(16):
    world.step()
    boomed = any(b[2] < 2 for b in world.booms)
    render(launcher, recoil=1 if i < 2 else 0, loaded=False,
           shake=2 if boomed else 0, dur=60)
idle(launcher, 6, dur=100, loaded=False)
swap(launcher, cannon)

# 5) THE CANNON
idle(cannon, 5, dur=120)
for c in range(1, 8):                       # charge up
    world.step(); render(cannon, charge=c, dur=110 - c * 6, shake=1 if c > 4 else 0)

# white-out frame
emit(Image.new("1", (W, H), 1), 60)

# blast beam + recoil flinging cannon + stickman off left
x_off = 0
vx = -3
for i in range(14):
    img = Image.new("1", (W, H), 0)
    d = ImageDraw.Draw(img)
    beam_x = X0 + 75 + x_off
    half = max(1, 12 - i)
    d.rectangle((beam_x, 16 - half, W, 16 + half), fill=1)
    if half > 3:
        d.rectangle((beam_x + 2, 16 - half + 3, W, 16 + half - 3), fill=0)
    world.floor = [f for f in world.floor if random.random() > 0.3]
    cannon(d, 0, False, x_off=x_off, legs="fly")
    emit(img, 50, shake=2 if i < 8 else 1)
    x_off += vx; vx -= 1

# whole screen right side explodes
world.bullets.clear(); world.casings.clear()
for bx in (100, 70, 115, 85):
    world.boom(bx, random.randint(12, 22), 3)
    for _ in range(2):
        world.step()
        img = Image.new("1", (W, H), 0)
        world.draw(ImageDraw.Draw(img))
        emit(img, 70, shake=2)
for _ in range(10):
    world.step()
    img = Image.new("1", (W, H), 0)
    world.draw(ImageDraw.Draw(img))
    emit(img, 70)

# smoke drifting over scorched, empty screen
world.floor = []
smoke = [[random.randint(60, 124), random.randint(14, 28), random.randint(1, 3)] for _ in range(10)]
for i in range(14):
    img = Image.new("1", (W, H), 0)
    d = ImageDraw.Draw(img)
    for s in smoke:
        s[1] -= 0.8; s[0] += random.choice((-1, 0, 1)); s[2] += 0.25
        if i < 12:
            r = s[2]
            d.ellipse((s[0] - r, s[1] - r, s[0] + r, s[1] + r), outline=1)
    d.line((60, GROUND, 127, GROUND), 1)
    emit(img, 90)

# stickman walks back in, dusts himself off, pulls out the pistol again
for step in range(10):
    img = Image.new("1", (W, H), 0)
    d = ImageDraw.Draw(img)
    x = -6 + step * 2
    leg = 3 if step % 2 else -3
    d.ellipse((x - 3, 2, x + 3, 8), outline=1)
    d.line((x, 9, x, 20), 1)
    d.line((x, 20, x - leg, 30), 1); d.line((x, 20, x + leg, 30), 1)
    d.line((x, 12, x + leg, 19), 1); d.line((x, 12, x - leg, 19), 1)
    emit(img, 110)
world = World()
idle(pistol, 2, dur=200)


# ================================================================ OUTPUT
print(f"{len(frames)} frames, total {sum(d for _, d in frames) / 1000:.1f}s")

# --- previews
def oled_style(img, scale=4):
    big = Image.new("RGB", (W * scale, H * scale), (8, 10, 14))
    px = img.load()
    d = ImageDraw.Draw(big)
    for y in range(H):
        for x in range(W):
            if px[x, y]:
                d.rectangle((x * scale, y * scale, x * scale + scale - 2, y * scale + scale - 2),
                            fill=(170, 225, 255))
    pad = Image.new("RGB", (W * scale + 24, H * scale + 24), (30, 30, 34))
    pad.paste(big, (12, 12))
    return pad

styled = [oled_style(f) for f, _ in frames]
styled[0].save(os.path.join(OUT, "preview.gif"), save_all=True, append_images=styled[1:],
               duration=[d for _, d in frames], loop=0, optimize=False, disposal=1)
raw = [f.convert("L") for f, _ in frames]
raw[0].save(os.path.join(OUT, "preview_1x.gif"), save_all=True, append_images=raw[1:],
            duration=[d for _, d in frames], loop=0)

# --- QMK export: SSD1306 page format (4 pages x 128 cols, LSB = top pixel)
def to_pages(img):
    px = img.load()
    out = bytearray()
    for page in range(H // 8):
        for x in range(W):
            b = 0
            for bit in range(8):
                if px[x, page * 8 + bit]:
                    b |= 1 << bit
            out.append(b)
    return bytes(out)

uniq, index, seq = [], {}, []
for img, dur in frames:
    data = to_pages(img)
    if data not in index:
        index[data] = len(uniq); uniq.append(data)
    seq.append((index[data], dur))

lines = []
lines.append("// Stickman weapon escalation for 128x32 SSD1306 OLED (QMK)")
lines.append(f"// {len(uniq)} unique frames ({len(uniq) * 512 // 1024} KB), {len(seq)} steps, "
             f"{sum(d for _, d in seq) / 1000:.1f}s loop. Generated by make_anim.py")
lines.append("#include QMK_KEYBOARD_H\n")
lines.append(f"#define SG_FRAME_COUNT {len(uniq)}")
lines.append(f"#define SG_SEQ_LEN {len(seq)}\n")
lines.append("static const char PROGMEM sg_frames[SG_FRAME_COUNT][512] = {")
for data in uniq:
    hexes = [f"0x{b:02X}" for b in data]
    rows = [", ".join(hexes[i:i + 16]) for i in range(0, 512, 16)]
    lines.append("    {\n        " + ",\n        ".join(rows) + "\n    },")
lines.append("};\n")
lines.append("static const uint8_t PROGMEM sg_seq_frame[SG_SEQ_LEN] = {")
for i in range(0, len(seq), 20):
    lines.append("    " + ", ".join(str(f) for f, _ in seq[i:i + 20]) + ",")
lines.append("};\n")
lines.append("// frame durations in ms")
lines.append("static const uint16_t PROGMEM sg_seq_ms[SG_SEQ_LEN] = {")
for i in range(0, len(seq), 20):
    lines.append("    " + ", ".join(str(d) for _, d in seq[i:i + 20]) + ",")
lines.append("};\n")
lines.append("""// Call this from oled_task_user(). Returns after drawing; cheap when no frame is due.
void render_stickman_guns(void) {
    static uint32_t frame_timer = 0;
    static uint16_t step = 0;
    static bool     first = true;

    if (first || timer_elapsed32(frame_timer) >= pgm_read_word(&sg_seq_ms[step])) {
        if (!first) step = (step + 1) % SG_SEQ_LEN;
        first       = false;
        frame_timer = timer_read32();
        oled_write_raw_P(sg_frames[pgm_read_byte(&sg_seq_frame[step])], 512);
    }
}

#ifndef SG_NO_DEFAULT_TASK
bool oled_task_user(void) {
    // Blank the screen after 60 s without typing to avoid OLED burn-in.
    if (last_input_activity_elapsed() > 60000) {
        oled_off();
        return false;
    }
    oled_on();
    render_stickman_guns();
    return false;
}
#endif
""")
with open(os.path.join(OUT, "stickman_guns.c"), "w") as f:
    f.write("\n".join(lines))
print(f"unique frames: {len(uniq)} ({len(uniq) * 512} bytes)")
