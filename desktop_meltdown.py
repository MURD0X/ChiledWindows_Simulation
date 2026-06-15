"""
desktop_meltdown.py  --  an audio-reactive desktop "screen meltdown" visualizer.

It snapshots your real desktop once at startup, then runs it through a timeline
of effect SECTIONS (flip / distort / spin / duplicate / dematerialize /
pixelize), layered with constant color distortion (negatives + tints), and a
full post-processing stack: feedback trails, bloom, vignette and beat-flash --
all synced to a fast-tempo soundtrack.

If you don't supply your own music, it SYNTHESIZES a 140 BPM track on first run
(written next to this script) so the visuals are always perfectly in time.

------------------------------------------------------------------
RUN:    python3 desktop_meltdown.py        (ESC / close to quit)

macOS:  grant "Screen Recording" permission to your terminal in
        System Settings > Privacy & Security > Screen Recording, or the
        capture is black and a generated fallback image is used instead.
------------------------------------------------------------------
"""

import os
import math
import random
import wave

import numpy as np
import pygame

# ==================================================================
# CONFIG  -- edit these
# ==================================================================
MUSIC_FILE      = ""        # your own track; "" -> auto-generate a synced track
BPM             = 140       # visuals lock to this (also the generated track tempo)
DURATION_SEC    = None      # total run length in seconds; None -> 180 (3 min)
WORK_SCALE      = 0.60      # processing resolution (lower = faster, softer)
SECTION_BARS    = 2         # bars per effect section (4 beats/bar) -> switch speed
BEAT_OFFSET     = 0.0       # nudge the beat grid (seconds) if it ever drifts

# Post-processing (turn off any that hurt your frame rate)
ENABLE_TRAILS   = True
ENABLE_BLOOM    = True
ENABLE_VIGNETTE = True
# ==================================================================

pygame.init()

try:
    DW, DH = pygame.display.get_desktop_sizes()[0]
except Exception:
    DW, DH = 1920, 1080

LUM = np.array([0.299, 0.587, 0.114], dtype=np.float32)

# ------------------------------------------------------------------
# CAPTURE + GRADE THE DESKTOP  (before opening our own window)
# ------------------------------------------------------------------
WORK_W = max(320, int(DW * WORK_SCALE))
WORK_H = max(240, int(DH * WORK_SCALE))

def grab_desktop(w, h):
    try:
        from PIL import Image, ImageGrab
        img = ImageGrab.grab()
        img = img.convert("RGB").resize((w, h), Image.LANCZOS)
        cap = np.asarray(img).astype(np.uint8)
        if cap.mean() < 4:
            raise RuntimeError("capture looks black (Screen Recording denied?)")
        return cap
    except Exception as e:
        print(f"[meltdown] desktop capture unavailable ({e}); using fallback.")
        return None

def fallback_image(w, h):
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    r = 128 + 127 * np.sin(xx / w * 6.0)
    g = 128 + 127 * np.sin(yy / h * 6.0 + 1.5)
    b = 128 + 127 * np.sin((xx + yy) / (w + h) * 10.0 + 3.0)
    img = np.dstack([r, g, b]).astype(np.uint8)
    img[::max(1, h // 18), :, :] = 255
    img[:, ::max(1, w // 28), :] = 255
    return img

def grade(arr):
    """Punch up the captured desktop: contrast + saturation."""
    a = arr.astype(np.float32)
    a = (a - 128.0) * 1.15 + 128.0                 # contrast
    lum = (a @ LUM)[..., None]
    a = lum + (a - lum) * 1.4                       # saturation
    return np.clip(a, 0, 255)

cap = grab_desktop(WORK_W, WORK_H)
BASE = grade(cap if cap is not None else fallback_image(WORK_W, WORK_H))

# ------------------------------------------------------------------
# OPEN FULLSCREEN WINDOW
# ------------------------------------------------------------------
screen = pygame.display.set_mode((0, 0), pygame.FULLSCREEN)
WIDTH, HEIGHT = screen.get_size()
pygame.display.set_caption("desktop meltdown")
pygame.mouse.set_visible(False)
clock = pygame.time.Clock()
BASE_FILL = max(WIDTH / WORK_W, HEIGHT / WORK_H)

TOTAL = float(DURATION_SEC) if DURATION_SEC else 180.0
BEAT = 60.0 / max(1, BPM)

# ==================================================================
# MUSIC  --  synthesize a driving track if the user didn't supply one
# ==================================================================
def synth_track(path, bpm, seconds, sr=44100):
    beat = 60.0 / bpm
    sixteenth = beat / 4.0
    n = int(seconds * sr)
    drums = np.zeros(n, dtype=np.float32)
    synth = np.zeros(n, dtype=np.float32)

    def hz(m):
        return 440.0 * 2.0 ** ((m - 69) / 12.0)

    def place(buf, start, samp):
        s = max(0, start)
        e = min(n, start + len(samp))
        if e > s:
            buf[s:e] += samp[:e - s]

    def kick():
        tt = np.arange(int(0.30 * sr)) / sr
        f = 45 + 95 * np.exp(-tt * 32)
        ph = 2 * np.pi * np.cumsum(f) / sr
        body = np.sin(ph) * np.exp(-tt * 7.5)
        click = np.random.uniform(-1, 1, len(tt)) * np.exp(-tt * 120) * 0.5
        return (body + click) * 0.95

    def clap():
        tt = np.arange(int(0.22 * sr)) / sr
        noise = np.random.uniform(-1, 1, len(tt)) * np.exp(-tt * 16)
        tone = np.sin(2 * np.pi * 180 * tt) * np.exp(-tt * 24) * 0.3
        return (noise * 0.7 + tone) * 0.6

    def hat(is_open):
        d = 0.14 if is_open else 0.045
        tt = np.arange(int(d * sr)) / sr
        noise = np.random.uniform(-1, 1, len(tt))
        return noise * np.exp(-tt * (16 if is_open else 45)) * 0.3

    def saw(freq, dur, amp):
        tt = np.arange(int(dur * sr)) / sr
        s = 2 * ((tt * freq) % 1.0) - 1.0
        env = np.exp(-tt * 3.0) * (1 - np.exp(-tt * 250))
        return s * env * amp

    roots = [45, 41, 48, 43]            # A2  F2  C3  G2  (one per bar)
    arp = [0, 7, 12, 7]                 # root / fifth / octave (always consonant)

    nbeats = int(seconds / beat)
    for i in range(nbeats):
        place(drums, int(i * beat * sr), kick())
        if i % 2 == 1:
            place(drums, int(i * beat * sr), clap())
    for i in range(int(seconds / (beat / 2))):
        place(drums, int(i * (beat / 2) * sr), hat(i % 2 == 1))
    for i in range(int(seconds / (beat / 2))):           # 8th-note bass
        bar = int((i * (beat / 2)) / (beat * 4)) % 4
        place(synth, int(i * (beat / 2) * sr), saw(hz(roots[bar]), beat / 2 * 0.9, 0.5))
    for i in range(int(seconds / sixteenth)):            # 16th-note arp
        bar = int((i * sixteenth) / (beat * 4)) % 4
        note = roots[bar] + 12 + arp[i % 4] + (12 if (i // 8) % 2 else 0)
        place(synth, int(i * sixteenth * sr), saw(hz(note), sixteenth * 0.95, 0.26))

    t = np.arange(n) / sr
    pump = 0.30 + 0.70 * np.sqrt((t % beat) / beat)      # sidechain pump
    mix = drums + synth * pump
    mix /= max(1e-6, np.abs(mix).max())
    mix = np.tanh(mix * 1.3) * 0.92                       # soft clip / glue
    stereo = (np.stack([mix, mix], axis=1) * 32767).astype(np.int16)
    with wave.open(path, "w") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes(stereo.tobytes())

have_music = False
try:
    pygame.mixer.init(frequency=44100)
    music_path = MUSIC_FILE
    if not music_path:
        music_path = f"meltdown_track_{BPM}bpm.wav"
        if not os.path.exists(music_path):
            print(f"[meltdown] synthesizing soundtrack -> {music_path} ...")
            synth_track(music_path, BPM, TOTAL + 4)
    if os.path.exists(music_path):
        pygame.mixer.music.load(music_path)
        pygame.mixer.music.set_volume(0.85)
        have_music = True
    else:
        print(f"[meltdown] '{music_path}' not found; running silent.")
except Exception as e:
    print(f"[meltdown] audio unavailable ({e}); running silent.")

# ==================================================================
# COLOR EFFECTS
# ==================================================================
SEPIA = np.array([[0.393, 0.769, 0.189],
                  [0.349, 0.686, 0.168],
                  [0.272, 0.534, 0.131]], dtype=np.float32).T

TINTS = {
    "tint_red":     np.array([1.5, 0.5, 0.5], dtype=np.float32),
    "tint_green":   np.array([0.5, 1.5, 0.5], dtype=np.float32),
    "tint_blue":    np.array([0.5, 0.5, 1.6], dtype=np.float32),
    "tint_cyan":    np.array([0.3, 1.3, 1.4], dtype=np.float32),
    "tint_magenta": np.array([1.5, 0.3, 1.5], dtype=np.float32),
    "tint_amber":   np.array([1.6, 1.0, 0.3], dtype=np.float32),
}

def hue_matrix(angle):
    c, s = math.cos(angle), math.sin(angle)
    return np.array([
        [0.213 + c * 0.787 - s * 0.213, 0.715 - c * 0.715 - s * 0.715, 0.072 - c * 0.072 + s * 0.928],
        [0.213 - c * 0.213 + s * 0.143, 0.715 + c * 0.285 + s * 0.140, 0.072 - c * 0.072 - s * 0.283],
        [0.213 - c * 0.213 - s * 0.787, 0.715 - c * 0.715 + s * 0.715, 0.072 + c * 0.928 + s * 0.072],
    ], dtype=np.float32).T

def apply_color(arr, mode, hue_phase):
    if mode == "none":
        return arr
    if mode == "invert":
        return 255.0 - arr
    if mode == "grayscale":
        g = arr @ LUM
        return np.dstack([g, g, g])
    if mode == "sepia":
        return np.clip(arr.reshape(-1, 3) @ SEPIA, 0, 255).reshape(arr.shape)
    if mode == "hue":
        return np.clip(arr.reshape(-1, 3) @ hue_matrix(hue_phase), 0, 255).reshape(arr.shape)
    if mode == "posterize":
        return (arr // 64) * 64 + 32
    if mode == "solarize":
        return np.where(arr < 128, arr, 255.0 - arr)
    if mode == "swapRBG":
        return arr[..., [0, 2, 1]]
    if mode == "swapBRG":
        return arr[..., [2, 0, 1]]
    if mode in TINTS:
        return np.clip(arr * TINTS[mode], 0, 255)
    return arr

# ==================================================================
# DISTORT EFFECTS
# ==================================================================
ROWS = np.arange(WORK_H)
COLS = np.arange(WORK_W)

def apply_distort(arr, mode, phase, intensity):
    if mode == "none" or intensity <= 0:
        return arr
    if mode == "hwave":
        amp = int(WORK_W * 0.05 * intensity)
        off = (amp * np.sin(ROWS / WORK_H * 14.0 + phase)).astype(int)
        idx = (COLS[None, :] - off[:, None]) % WORK_W
        return arr[ROWS[:, None], idx]
    if mode == "vwave":
        amp = int(WORK_H * 0.05 * intensity)
        off = (amp * np.sin(COLS / WORK_W * 14.0 + phase)).astype(int)
        idx = (ROWS[:, None] - off[None, :]) % WORK_H
        return arr[idx, COLS[None, :]]
    if mode == "slices":
        nb = 14
        band = WORK_H // nb
        off = np.zeros(WORK_H, dtype=int)
        rng = random.Random(int(phase * 7))
        for b in range(nb):
            off[b * band:(b + 1) * band] = int(rng.uniform(-1, 1) * WORK_W * 0.14 * intensity)
        idx = (COLS[None, :] - off[:, None]) % WORK_W
        return arr[ROWS[:, None], idx]
    if mode == "blocks":
        out = arr.copy()
        rng = random.Random(int(phase * 11))
        for _ in range(int(12 * intensity) + 2):
            bw = rng.randint(WORK_W // 12, WORK_W // 5)
            bh = rng.randint(WORK_H // 16, WORK_H // 6)
            sx = rng.randint(0, WORK_W - bw)
            sy = rng.randint(0, WORK_H - bh)
            dx = max(0, min(WORK_W - bw, sx + rng.randint(-bw, bw)))
            dy = max(0, min(WORK_H - bh, sy + rng.randint(-bh, bh)))
            out[dy:dy + bh, dx:dx + bw] = arr[sy:sy + bh, sx:sx + bw]
        return out
    return arr

def rgb_split(arr, d):
    if d == 0:
        return arr
    out = arr.copy()
    out[..., 0] = np.roll(arr[..., 0], d, axis=1)
    out[..., 2] = np.roll(arr[..., 2], -d, axis=1)
    return out

def pixelize(arr, block):
    if block <= 1:
        return arr
    h, w = arr.shape[:2]
    small = arr[::block, ::block]
    return np.repeat(np.repeat(small, block, axis=0), block, axis=1)[:h, :w]

_DB = 12
_dh = (WORK_H + _DB - 1) // _DB
_dw = (WORK_W + _DB - 1) // _DB
DEMAT_NOISE = np.random.default_rng(7).random((_dh, _dw))

def dematerialize(arr, amount):
    if amount <= 0:
        return arr
    keep = DEMAT_NOISE > amount
    mask = np.repeat(np.repeat(keep, _DB, axis=0), _DB, axis=1)[:WORK_H, :WORK_W]
    return arr * mask[..., None]

COLOR_MODES = ["invert", "sepia", "hue", "grayscale", "posterize",
               "solarize", "swapRBG", "swapBRG"] + list(TINTS.keys())
DISTORT_MODES = ["hwave", "vwave", "slices", "blocks"]
SECTION_ORDER = ["flip", "distort", "spin", "duplicate", "dematerialize", "pixelize"]

# ==================================================================
# EFFECT ENGINE
# ==================================================================
class Engine:
    def __init__(self):
        self.spin_angle = 0.0
        self.spin_speed = 0.0
        self.hue_phase = 0.0
        self.wave_phase = 0.0
        self.color_mode = "none"
        self.distort_mode = "none"
        self.flip_h = False
        self.flip_v = False
        self.zoom = 1.0
        self.shake_amp = 0.0
        self.split = 0
        self.last_beat = -1
        self.section = None
        self.dup_tiles = 1
        self.pixel_block = 1
        self.cur_block = 1
        self.demat_amount = 0.0
        self.beat_phase = 0.0
        # Post-processing state.
        self.trail_decay = 0.6
        self.scene_alpha = 255
        self.fb_zoom = 1.0
        self.fb_rot = 0.0
        self.flash = 0.0

    def phase_intensity(self, frac):
        if frac < 0.10:
            return 0.30
        if frac < 0.45:
            return 0.45 + (frac - 0.10) / 0.35 * 0.35
        if frac < 0.82:
            return 0.90 + 0.10 * math.sin(frac * 60)
        if frac < 0.95:
            return 1.0
        return max(0.0, (1.0 - frac) / 0.05) * 0.5

    def current_section(self, beat_i):
        bps = SECTION_BARS * 4
        return SECTION_ORDER[(beat_i // bps) % len(SECTION_ORDER)], beat_i % bps

    def enter_section(self, sec):
        self.section = sec
        self.color_mode = "none"
        self.distort_mode = "none"
        self.split = 0
        self.flip_h = self.flip_v = False
        self.spin_speed = 0.0
        self.spin_angle = 0.0
        self.dup_tiles = 1
        self.pixel_block = 1
        self.demat_amount = 0.0

    def on_beat(self, beat_i, frac):
        rng = random.Random(beat_i * 9973 + 17)
        I = self.phase_intensity(frac)
        sec, bis = self.current_section(beat_i)
        if sec != self.section:
            self.enter_section(sec)

        # Shared kick punch + beat flash.
        self.zoom = 1.0 + 0.16 * (0.4 + I)
        self.shake_amp = 18.0 * (0.4 + I)
        self.flash = 0.35 * I

        # Per-section trail / feedback defaults.
        self.trail_decay, self.scene_alpha, self.fb_zoom = 0.6, 255, 1.0

        if sec == "flip":
            (setattr(self, "flip_h", not self.flip_h) if bis % 2 == 0
             else setattr(self, "flip_v", not self.flip_v))
            self.trail_decay, self.scene_alpha = 0.78, 225

        elif sec == "distort":
            self.distort_mode = rng.choice(DISTORT_MODES)
            self.trail_decay, self.scene_alpha = 0.8, 215

        elif sec == "spin":
            if bis % 4 == 0 and rng.random() < 0.5:
                self.spin_angle += rng.choice([180, -180])
                self.spin_speed = 0.0
            else:
                self.spin_speed = rng.choice([-1, 1]) * rng.uniform(80, 220) * (0.6 + I)
            self.trail_decay, self.scene_alpha, self.fb_zoom = 0.9, 185, 1.018

        elif sec == "duplicate":
            self.dup_tiles = rng.choice([2, 2, 3, 4])
            self.trail_decay, self.scene_alpha = 0.85, 205

        elif sec == "dematerialize":
            self.trail_decay, self.scene_alpha = 0.93, 205   # ghost the vanished bits
            self.flash = 0.6 * I

        elif sec == "pixelize":
            self.pixel_block = rng.choice([8, 12, 18, 28])
            self.trail_decay, self.scene_alpha = 0.55, 255

        # COLOR DISTORTION over every section, swapped each beat.
        cr = rng.random()
        if cr < 0.40:
            self.color_mode = "invert"
        elif cr < 0.85:
            self.color_mode = rng.choice(COLOR_MODES)
        else:
            self.color_mode = "none"
        if sec == "distort":
            self.split = int(4 + 8 * I) if rng.random() < 0.6 else 0
        else:
            self.split = int(rng.uniform(0, 12) * (0.4 + I)) if rng.random() < 0.45 else 0

    def update(self, dt, t, frac):
        beat_f = (t - BEAT_OFFSET) / BEAT
        beat_i = int(beat_f)
        self.beat_phase = beat_f - math.floor(beat_f)
        if beat_i != self.last_beat and beat_i >= 0:
            self.last_beat = beat_i
            self.on_beat(beat_i, frac)

        self.hue_phase += dt * 2.2
        self.wave_phase += dt * 7.0
        self.spin_angle += self.spin_speed * dt
        self.fb_rot = max(-2.5, min(2.5, self.spin_speed * 0.012)) if self.section == "spin" else 0.0

        if self.section == "dematerialize":
            self.demat_amount = 0.85 * math.sin(self.beat_phase * math.pi) ** 2
        if self.section == "pixelize":
            self.cur_block = int(1 + (self.pixel_block - 1) * (1.0 - self.beat_phase))

        self.zoom += (1.0 - self.zoom) * min(1.0, dt * 7.0)
        self.shake_amp *= math.pow(0.02, dt)
        self.flash *= math.pow(0.015, dt)
        return beat_i

engine = Engine()

# ==================================================================
# RENDER
# ==================================================================
def build_frame(eng, frac):
    arr = BASE
    I = eng.phase_intensity(frac)
    if eng.color_mode != "none":
        arr = apply_color(arr, eng.color_mode, eng.hue_phase)
    if eng.distort_mode != "none":
        arr = apply_distort(arr, eng.distort_mode, eng.wave_phase, I)
    if eng.section == "pixelize":
        arr = pixelize(arr, eng.cur_block)
    if eng.section == "dematerialize":
        arr = dematerialize(arr, eng.demat_amount)
    if eng.split:
        arr = rgb_split(arr, eng.split)
    arr = np.clip(arr, 0, 255).astype(np.uint8)
    return pygame.surfarray.make_surface(np.transpose(arr, (1, 0, 2)))

def render_scene(target, surf, eng):
    """Draw the geometric stage (flip/spin/zoom/shake/duplicate) onto target."""
    if eng.flip_h or eng.flip_v:
        surf = pygame.transform.flip(surf, eng.flip_h, eng.flip_v)

    if eng.section == "duplicate" and eng.dup_tiles > 1:
        n = eng.dup_tiles
        tw, th = math.ceil(WIDTH / n), math.ceil(HEIGHT / n)
        tile = pygame.transform.smoothscale(surf, (tw, th))
        tile_m = pygame.transform.flip(tile, True, False)
        target.fill((0, 0, 0))
        for r in range(n):
            for c in range(n):
                target.blit(tile_m if (r + c) % 2 else tile, (c * tw, r * th))
        return

    angle = eng.spin_angle
    rad = math.radians(angle)
    cover = BASE_FILL * (abs(math.cos(rad)) + abs(math.sin(rad))) * eng.zoom
    final = pygame.transform.rotozoom(surf, angle, cover)
    sx = random.uniform(-1, 1) * eng.shake_amp
    sy = random.uniform(-1, 1) * eng.shake_amp
    target.fill((0, 0, 0))
    target.blit(final, final.get_rect(center=(WIDTH / 2 + sx, HEIGHT / 2 + sy)))

def build_vignette():
    yy, xx = np.mgrid[0:HEIGHT, 0:WIDTH]
    cx, cy = WIDTH / 2, HEIGHT / 2
    d = np.hypot(xx - cx, yy - cy) / math.hypot(cx, cy)
    a = (np.clip((d - 0.55) / 0.45, 0, 1) ** 1.6) * 190
    rgba = np.zeros((HEIGHT, WIDTH, 4), dtype=np.uint8)
    rgba[..., 3] = a.astype(np.uint8)
    return pygame.image.frombuffer(rgba.tobytes(), (WIDTH, HEIGHT), "RGBA").convert_alpha()

VIGNETTE = build_vignette() if ENABLE_VIGNETTE else None

def bloom(surf, amount=0.55):
    small = pygame.transform.smoothscale(surf, (max(1, WIDTH // 8), max(1, HEIGHT // 8)))
    blur = pygame.transform.smoothscale(small, (WIDTH, HEIGHT))
    k = int(amount * 255)
    blur.fill((k, k, k), special_flags=pygame.BLEND_RGB_MULT)
    surf.blit(blur, (0, 0), special_flags=pygame.BLEND_RGB_ADD)

def feedback(accum, scene, eng):
    """Video-feedback trails: zoom/rotate the accumulator, fade, blend new."""
    fb = pygame.transform.rotozoom(accum, eng.fb_rot, eng.fb_zoom)
    accum.fill((0, 0, 0))
    accum.blit(fb, fb.get_rect(center=(WIDTH / 2, HEIGHT / 2)))
    d = int(eng.trail_decay * 255)
    accum.fill((d, d, d), special_flags=pygame.BLEND_RGB_MULT)
    scene.set_alpha(eng.scene_alpha)
    accum.blit(scene, (0, 0))

# ==================================================================
# MAIN LOOP
# ==================================================================
def main():
    scene_surf = pygame.Surface((WIDTH, HEIGHT))
    accum = pygame.Surface((WIDTH, HEIGHT))
    if have_music:
        pygame.mixer.music.play()
    start = prev = pygame.time.get_ticks()
    running = True
    while running:
        now = pygame.time.get_ticks()
        dt = (now - prev) / 1000.0
        prev = now
        t = (now - start) / 1000.0
        frac = t / TOTAL

        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False
            if event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
                running = False
        if t >= TOTAL:
            running = False

        engine.update(dt, t, frac)
        render_scene(scene_surf, build_frame(engine, frac), engine)

        if ENABLE_TRAILS:
            feedback(accum, scene_surf, engine)
            screen.blit(accum, (0, 0))
        else:
            screen.blit(scene_surf, (0, 0))

        if ENABLE_BLOOM:
            bloom(screen)
        if engine.flash > 0.01:
            flash = pygame.Surface((WIDTH, HEIGHT))
            flash.fill((255, 255, 255))
            flash.set_alpha(int(min(1.0, engine.flash) * 255))
            screen.blit(flash, (0, 0))
        if VIGNETTE is not None:
            screen.blit(VIGNETTE, (0, 0))

        pygame.display.flip()
        clock.tick(60)

    if have_music:
        pygame.mixer.music.fadeout(500)
    pygame.quit()

if __name__ == "__main__":
    main()
