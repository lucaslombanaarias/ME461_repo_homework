"""Draw the 16-LED grid on a pygame surface, mirroring what the board shows."""

import pygame

from leds import COLS, ROWS, to_grid

ON = (255, 72, 60)
ON_GLOW = (120, 30, 25)
OFF = (58, 34, 34)
RIM = (95, 45, 45)
LABEL = (150, 140, 140)


def draw_led_mirror(surface, word, x, y, size=22, gap=8, labels=False, font=None):
    """Draw the grid with its top-left at (x, y).  Returns the covered Rect."""
    rows, led16 = to_grid(word)
    pitch = size + gap

    def dot(col, row, on, number):
        cx = x + col * pitch + size // 2
        cy = y + row * pitch + size // 2
        if on:
            pygame.draw.circle(surface, ON_GLOW, (cx, cy), size // 2 + 3)
        pygame.draw.circle(surface, ON if on else OFF, (cx, cy), size // 2)
        pygame.draw.circle(surface, RIM, (cx, cy), size // 2, 1)
        if labels and font is not None:
            img = font.render(str(number), True, LABEL)
            surface.blit(img, img.get_rect(center=(cx, cy + size // 2 + 7)))

    for r in range(ROWS):
        for c in range(COLS):
            dot(c, r, rows[r][c], 5 * c + r + 1)
    dot(COLS, ROWS - 1, led16, 16)

    return pygame.Rect(x, y, (COLS + 1) * pitch - gap, ROWS * pitch - gap)
