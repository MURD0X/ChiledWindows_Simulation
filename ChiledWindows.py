import pygame
import random
import os
import math

pygame.init()

# --------------------
# SCREEN
# --------------------
screen = pygame.display.set_mode((0, 0), pygame.FULLSCREEN)
WIDTH, HEIGHT = screen.get_size()
pygame.display.set_caption("Chilled Windows")
pygame.mouse.set_visible(False)

clock = pygame.time.Clock()

HORIZON = int(HEIGHT * 0.55)   # sky / grid boundary; the sun sits here

# --------------------
# OPTIONAL SOUND (looping chilled track if startup.wav is present)
# --------------------
try:
    pygame.mixer.init()
    if os.path.exists("startup.wav"):
        pygame.mixer.music.load("startup.wav")
        pygame.mixer.music.set_volume(0.6)
        pygame.mixer.music.play(-1)
except Exception:
    pass

# --------------------
# FONTS (Segoe UI is the Windows 10 system font; fall back gracefully)
# --------------------
def seg(size, bold=False):
    return pygame.font.SysFont("segoeui,tahoma,arial", size, bold=bold)

title_font = seg(15)
menu_font = seg(13)
body_font = seg(13)
clock_font = seg(13)
date_font = seg(11)

# --------------------
# HELPERS
# --------------------
def lerp_color(a, b, t):
    return (int(a[0] + (b[0] - a[0]) * t),
            int(a[1] + (b[1] - a[1]) * t),
            int(a[2] + (b[2] - a[2]) * t))

def clamp(v, lo, hi):
    return max(lo, min(hi, v))

# --------------------
# FLAT WINDOWS 10 WALLPAPER (the "before" state)
# --------------------
def build_win10_wallpaper():
    bg = pygame.Surface((WIDTH, HEIGHT))
    top = (8, 32, 74)
    bottom = (16, 78, 150)
    for y in range(HEIGHT):
        pygame.draw.line(bg, lerp_color(top, bottom, y / HEIGHT), (0, y), (WIDTH, y))
    # Faint Windows-style four-pane logo, centered.
    cx, cy = WIDTH // 2, int(HEIGHT * 0.42)
    s = int(HEIGHT * 0.07)
    gap = max(4, s // 12)
    logo_col = (60, 130, 210)
    for dx in (-1, 1):
        for dy in (-1, 1):
            rx = cx + gap if dx > 0 else cx - s - gap
            ry = cy + gap if dy > 0 else cy - s - gap
            pygame.draw.rect(bg, logo_col, (rx, ry, s, s))
    return bg

# --------------------
# VAPORWAVE BACKDROP (the "after" state): sky + pixelated vector sun + shapes
# --------------------
def build_vapor_backdrop():
    bg = pygame.Surface((WIDTH, HEIGHT))
    sky_top = (26, 12, 54)
    sky_mid = (120, 36, 120)
    sky_low = (255, 110, 90)
    for y in range(HORIZON):
        t = y / max(1, HORIZON)
        col = lerp_color(sky_top, sky_mid, t / 0.6) if t < 0.6 \
            else lerp_color(sky_mid, sky_low, (t - 0.6) / 0.4)
        pygame.draw.line(bg, col, (0, y), (WIDTH, y))
    pygame.draw.rect(bg, (16, 8, 34), (0, HORIZON, WIDTH, HEIGHT - HORIZON))

    # Soft geometric gradient shapes (translucent triangles in the sky).
    shapes = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
    pygame.draw.polygon(shapes, (0, 200, 255, 28),
                        [(0, 0), (WIDTH * 0.32, 0), (0, HEIGHT * 0.4)])
    pygame.draw.polygon(shapes, (255, 40, 160, 26),
                        [(WIDTH, 0), (WIDTH * 0.7, 0), (WIDTH, HEIGHT * 0.38)])
    bg.blit(shapes, (0, 0))

    # Pixelated vector sun: draw small, scale up with nearest-neighbour.
    small = 56
    sun = pygame.Surface((small, small), pygame.SRCALPHA)
    sun_top, sun_bot = (255, 240, 120), (255, 70, 150)
    for sy in range(small):
        pygame.draw.line(sun, lerp_color(sun_top, sun_bot, sy / small),
                         (0, sy), (small, sy))
    mask = pygame.Surface((small, small), pygame.SRCALPHA)
    pygame.draw.circle(mask, (255, 255, 255, 255),
                       (small // 2, small // 2), small // 2)
    sun.blit(mask, (0, 0), special_flags=pygame.BLEND_RGBA_MULT)
    # Horizontal slits across the lower half.
    y = small // 2
    g = 3
    while y < small:
        pygame.draw.rect(sun, (0, 0, 0, 0), (0, y, small, g))
        g += 1
        y += g + 3
    sun_px = int(HEIGHT * 0.42)
    sun = pygame.transform.scale(sun, (sun_px, sun_px))
    bg.blit(sun, (WIDTH // 2 - sun_px // 2, HORIZON - sun_px))
    return bg

win10_bg = build_win10_wallpaper()
vapor_bg = build_vapor_backdrop()

# --------------------
# PULSING NEON GRID
# --------------------
def draw_grid(surface, phase, pulse, alpha):
    if alpha <= 2:
        return
    layer = pygame.Surface((WIDTH, HEIGHT - HORIZON), pygame.SRCALPHA)
    pink = (int(255 * pulse), int(40 * pulse), int(160 * pulse))
    cyan = (int(40 * pulse), int(230 * pulse), int(230 * pulse))
    vanish_x = WIDTH // 2
    depth = HEIGHT - HORIZON
    spacing = WIDTH // 14
    for i in range(-14, 15):
        pygame.draw.line(layer, pink, (vanish_x, 0),
                         (vanish_x + i * spacing, depth), 1)
    num = 16
    for i in range(num):
        frac = ((i + phase) % num) / num
        y = depth * (frac * frac)
        pygame.draw.line(layer, cyan, (0, int(y)), (WIDTH, int(y)), 1)
    layer.set_alpha(alpha)
    surface.blit(layer, (0, HORIZON))

# --------------------
# MODERN FLAT WINDOWS 10 WINDOW (keeps its crisp UI even when bg goes retro)
# --------------------
class ModernWindow:
    def __init__(self, kind):
        self.kind = kind
        self.w = random.randint(360, 440)
        self.h = random.randint(240, 300)
        self.x = float(random.randint(60, max(61, WIDTH - self.w - 60)))
        self.y = float(random.randint(60, max(61, HEIGHT - self.h - 120)))
        self.vx = 0.0
        self.vy = 0.0
        self.moving = False

    def release(self):
        # "Snaps free" — perfect screensaver-style physics.
        if not self.moving:
            angle = random.uniform(0, math.tau)
            speed = random.uniform(1.6, 2.4)
            self.vx = math.cos(angle) * speed
            self.vy = math.sin(angle) * speed
            self.moving = True

    def update(self):
        if not self.moving:
            return
        self.x += self.vx
        self.y += self.vy
        # Inverted reflection off the exact interior borders.
        if self.x <= 0:
            self.x, self.vx = 0, abs(self.vx)
        elif self.x + self.w >= WIDTH:
            self.x, self.vx = WIDTH - self.w, -abs(self.vx)
        if self.y <= 0:
            self.y, self.vy = 0, abs(self.vy)
        elif self.y + self.h >= HEIGHT:
            self.y, self.vy = HEIGHT - self.h, -abs(self.vy)

    def render(self):
        """Render the window to its own surface (so we can add CA fringing)."""
        w, h = self.w, self.h
        surf = pygame.Surface((w, h), pygame.SRCALPHA)
        bar = 34

        surf.fill((255, 255, 255))                 # flat white body
        pygame.draw.rect(surf, (220, 220, 220), (0, 0, w, h), 1)  # sharp 1px border

        # Title bar text + icon.
        if self.kind == "explorer":
            title, icon = "File Explorer", (255, 196, 0)
        else:
            title, icon = "Untitled - Notepad", (90, 160, 230)
        pygame.draw.rect(surf, icon, (10, bar // 2 - 7, 14, 14))
        surf.blit(title_font.render(title, True, (20, 20, 20)),
                  (32, bar // 2 - title_font.get_height() // 2))

        # Flat caption buttons: minimize, maximize, close.
        bw = 46
        cx = w - bw
        # close hover-red block
        pygame.draw.rect(surf, (232, 17, 35), (cx, 0, bw, bar))
        pygame.draw.line(surf, (255, 255, 255),
                         (cx + bw // 2 - 5, bar // 2 - 5),
                         (cx + bw // 2 + 5, bar // 2 + 5), 1)
        pygame.draw.line(surf, (255, 255, 255),
                         (cx + bw // 2 + 5, bar // 2 - 5),
                         (cx + bw // 2 - 5, bar // 2 + 5), 1)
        mx = w - bw * 2
        pygame.draw.rect(surf, (40, 40, 40), (mx + bw // 2 - 5, bar // 2 - 5, 10, 10), 1)
        nx = w - bw * 3
        pygame.draw.line(surf, (40, 40, 40),
                         (nx + bw // 2 - 5, bar // 2), (nx + bw // 2 + 5, bar // 2), 1)

        # Body content.
        if self.kind == "explorer":
            pygame.draw.rect(surf, (243, 243, 243), (0, bar, w, 30))     # ribbon
            for i, m in enumerate(("File", "Home", "Share", "View")):
                surf.blit(menu_font.render(m, True, (40, 40, 40)),
                          (12 + i * 56, bar + 8))
            pygame.draw.rect(surf, (250, 250, 250), (0, bar + 30, 120, h - bar - 30))
            for i, item in enumerate(("Quick access", "Desktop", "Downloads",
                                      "Documents", "Pictures")):
                surf.blit(body_font.render(item, True, (70, 70, 70)),
                          (10, bar + 42 + i * 22))
            for i in range(4):
                pygame.draw.rect(surf, (255, 213, 79),
                                 (138 + (i % 3) * 90, bar + 46 + (i // 3) * 70, 28, 22))
                surf.blit(body_font.render("Folder %d" % (i + 1), True, (60, 60, 60)),
                          (138 + (i % 3) * 90, bar + 72 + (i // 3) * 70))
        else:
            for i, m in enumerate(("File", "Edit", "Format", "View", "Help")):
                surf.blit(menu_font.render(m, True, (40, 40, 40)),
                          (10 + i * 46, bar + 6))
            lines = ["the windows would not stay still.",
                     "they drifted across the screen,",
                     "bouncing softly off every edge,",
                     "while the desktop dreamed in neon."]
            for i, ln in enumerate(lines):
                surf.blit(body_font.render(ln, True, (20, 20, 20)),
                          (12, bar + 32 + i * 20))
        return surf

# --------------------
# CHROMATIC ABERRATION: blit red/blue silhouettes offset behind the crisp window
# --------------------
def blit_with_ca(surface, win_surf, pos, shift):
    if shift > 0:
        red = win_surf.copy()
        red.fill((255, 0, 60), special_flags=pygame.BLEND_RGB_MULT)
        blue = win_surf.copy()
        blue.fill((0, 180, 255), special_flags=pygame.BLEND_RGB_MULT)
        surface.blit(red, (pos[0] - shift, pos[1]))
        surface.blit(blue, (pos[0] + shift, pos[1]))
    surface.blit(win_surf, pos)

windows = [ModernWindow("explorer"), ModernWindow("notepad")]

# --------------------
# WINDOWS 10 FLAT TRANSLUCENT TASKBAR
# --------------------
def draw_taskbar(surface):
    bh = 40
    ty = HEIGHT - bh
    bar = pygame.Surface((WIDTH, bh), pygame.SRCALPHA)
    bar.fill((28, 28, 28, 205))
    surface.blit(bar, (0, ty))

    # Start (Windows 10 four-pane logo).
    s = 7
    g = 2
    bx, by = 16, ty + bh // 2 - s - g // 2
    for dx in (0, 1):
        for dy in (0, 1):
            pygame.draw.rect(surface, (120, 200, 255),
                             (bx + dx * (s + g), by + dy * (s + g), s, s))
    # Search pill.
    pygame.draw.rect(surface, (255, 255, 255), (50, ty + 8, 220, bh - 16), border_radius=2)
    surface.blit(date_font.render("Type here to search", True, (110, 110, 110)),
                 (62, ty + bh // 2 - date_font.get_height() // 2))

    # Clock + date, right-aligned.
    t = pygame.time.get_ticks() // 1000
    tm = clock_font.render("%02d:%02d" % ((t // 60) % 12 + 1, t % 60), True, (240, 240, 240))
    dt = date_font.render("6/15/2026", True, (210, 210, 210))
    surface.blit(tm, (WIDTH - 78, ty + 5))
    surface.blit(dt, (WIDTH - 78, ty + 21))

# --------------------
# VERTICAL ANALOG SCANLINES (faint, softly rippling)
# --------------------
def build_vscanlines():
    s = pygame.Surface((WIDTH + 4, HEIGHT), pygame.SRCALPHA)
    for x in range(0, WIDTH + 4, 3):
        pygame.draw.line(s, (0, 0, 0, 32), (x, 0), (x, HEIGHT))
    return s

vscan = build_vscanlines()

# --------------------
# RHYTHMIC FULL-SCREEN GLITCH (flash + skew + RGB-split ghosting)
# --------------------
def fullscreen_glitch(surface, intensity):
    # Horizontal slice skew.
    for _ in range(int(4 * intensity) + 1):
        sh = random.randint(8, 36)
        sy = random.randint(0, HEIGHT - sh)
        off = random.randint(-30, 30)
        strip = surface.subsurface((0, sy, WIDTH, sh)).copy()
        surface.blit(strip, (off, sy))
    # RGB-split colour ghosts.
    frame = surface.copy()
    red = frame.copy(); red.fill((255, 0, 70), special_flags=pygame.BLEND_RGB_MULT)
    cyan = frame.copy(); cyan.fill((0, 220, 255), special_flags=pygame.BLEND_RGB_MULT)
    red.set_alpha(110); cyan.set_alpha(110)
    sh = int(10 * intensity) + 3
    surface.blit(red, (-sh, 0), special_flags=pygame.BLEND_RGB_ADD)
    surface.blit(cyan, (sh, 0), special_flags=pygame.BLEND_RGB_ADD)
    # Brief white flash.
    if random.random() < 0.5:
        flash = pygame.Surface((WIDTH, HEIGHT))
        flash.fill((255, 255, 255))
        flash.set_alpha(int(40 * intensity))
        surface.blit(flash, (0, 0))

# --------------------
# TIMELINE
# --------------------
WARP_START = 2500     # ms before the desktop warps
WARP_DUR = 1800       # ms warp crossfade
GLITCH_PERIOD = 2800  # ms between rhythmic glitches
GLITCH_LEN = 220      # ms each glitch lasts

running = True
phase = 0.0
released = False

while running:
    now = pygame.time.get_ticks()

    for event in pygame.event.get():
        if event.type == pygame.QUIT:
            running = False
        if event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
            running = False

    warp = clamp((now - WARP_START) / WARP_DUR, 0.0, 1.0)

    # Release the windows the instant the warp begins.
    if warp > 0 and not released:
        for w in windows:
            w.release()
        released = True

    # Background crossfade: flat Win10 -> vaporwave.
    screen.blit(win10_bg, (0, 0))
    if warp > 0:
        vapor_bg.set_alpha(int(255 * warp))
        screen.blit(vapor_bg, (0, 0))
        phase = (phase + 0.05) % 16
        pulse = 0.65 + 0.35 * math.sin(now * 0.004)   # grid pulse
        draw_grid(screen, phase, pulse, int(255 * warp))

    # Floating windows with chromatic-aberration borders.
    ca = int(2 + 2 * warp)
    for w in windows:
        w.update()
        blit_with_ca(screen, w.render(), (int(w.x), int(w.y)), ca)

    draw_taskbar(screen)

    # Rhythmic full-screen glitch.
    if warp >= 1.0 and (now % GLITCH_PERIOD) < GLITCH_LEN:
        intensity = 1.0 - (now % GLITCH_PERIOD) / GLITCH_LEN
        fullscreen_glitch(screen, intensity)

    # Faint vertical scanlines, softly rippling.
    ripple = int(2 * math.sin(now * 0.002))
    screen.blit(vscan, (ripple - 2, 0))

    pygame.display.flip()
    clock.tick(60)

pygame.quit()
