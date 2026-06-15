import pygame
import random
import os
from PIL import Image, ImageDraw

pygame.init()

# --------------------
# SCREEN
# --------------------
screen = pygame.display.set_mode((0, 0), pygame.FULLSCREEN)
WIDTH, HEIGHT = screen.get_size()

clock = pygame.time.Clock()

# --------------------
# OPTIONAL SOUND
# --------------------
try:
    pygame.mixer.init()

    if os.path.exists("startup.wav"):
        pygame.mixer.music.load("startup.wav")
        pygame.mixer.music.play()
except:
    pass

# --------------------
# FONT
# --------------------
font = pygame.font.SysFont("consolas", 28)

# --------------------
# COLORS
# --------------------
colors = [
    (255, 0, 0),
    (0, 255, 0),
    (0, 0, 255),
    (255, 255, 0),
    (255, 128, 0),
    (255, 0, 255),
    (0, 255, 255),
    (255, 255, 255)
]

# --------------------
# PILLOW GLITCH IMAGE
# --------------------
def create_glitch_image():

    img = Image.new("RGB", (400, 250), "black")
    draw = ImageDraw.Draw(img)

    for _ in range(300):

        draw.line(
            (
                random.randint(0, 399),
                random.randint(0, 249),
                random.randint(0, 399),
                random.randint(0, 249)
            ),
            fill=(
                random.randint(0,255),
                random.randint(0,255),
                random.randint(0,255)
            ),
            width=random.randint(1, 4)
        )

    return pygame.image.fromstring(
        img.tobytes(),
        img.size,
        img.mode
    )

glitch_surface = create_glitch_image()

# --------------------
# FALLING SQUARES
# --------------------
squares = []

for _ in range(200):

    squares.append([
        random.randint(0, WIDTH),
        random.randint(-HEIGHT, 0),
        random.randint(4, 25),
        random.randint(2, 8)
    ])

messages = [
    "Loading effects...",
    "Generating visuals...",
    "Rendering glitches...",
    "Drawing artifacts...",
    "Visual demo active...",
    "Processing..."
]

running = True

while running:

    for event in pygame.event.get():

        if event.type == pygame.QUIT:
            running = False

        if event.type == pygame.KEYDOWN:

            if event.key == pygame.K_ESCAPE:
                running = False

    screen.fill((0, 0, 0))

    # Falling squares
    for sq in squares:

        pygame.draw.rect(
            screen,
            random.choice(colors),
            (sq[0], sq[1], sq[2], sq[2])
        )

        sq[1] += sq[3]

        if sq[1] > HEIGHT:
            sq[1] = -20
            sq[0] = random.randint(0, WIDTH)

    # Random glitch lines
    for _ in range(75):

        pygame.draw.line(
            screen,
            random.choice(colors),
            (random.randint(0, WIDTH), random.randint(0, HEIGHT)),
            (random.randint(0, WIDTH), random.randint(0, HEIGHT)),
            random.randint(1, 4)
        )

    # PIL image overlays
    for _ in range(3):

        x = random.randint(0, max(1, WIDTH - 400))
        y = random.randint(0, max(1, HEIGHT - 250))

        screen.blit(
            glitch_surface,
            (x, y)
        )

    # Status text
    text = font.render(
        random.choice(messages),
        True,
        random.choice(colors)
    )

    screen.blit(text, (20, 20))

    pygame.display.flip()
    clock.tick(60)

pygame.quit()