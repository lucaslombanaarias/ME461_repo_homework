"""Milestone-1 hardware check.  Run this before anything else on a new board.

    python tools/board_test.py --port COM8      # real board
    python tools/board_test.py --fake           # no board, keys 1-4 are the buttons

What to check:
  * Hold physical button k  -> row k-1 of the LED grid lights (3 LEDs), the
    on-screen mirror shows the same row, and the "pressed" counter for button
    k goes up by exactly one per press.  Wrong row?  Edit BUTTON_BITS in
    buttons.py.
  * Press G repeatedly -> glyphs should read correctly on the board when it is
    held with the buzzer above the LED block.  Upside down?  Turn the board.

Keys: 1-4 simulate buttons, G next glyph, M meter sweep, A all on, 0 all off,
Esc quit.
"""

import argparse
import os
import sys
import time

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

import pygame  # noqa: E402

import leds  # noqa: E402
from buttons import ButtonEvents, unpack  # noqa: E402
from ledmirror import draw_led_mirror  # noqa: E402
from serial_link import FakeLink, open_link  # noqa: E402

KEY_TO_BUTTON = {pygame.K_1: 1, pygame.K_2: 2, pygame.K_3: 3, pygame.K_4: 4}
GLYPH_NAMES = list(leds.GLYPHS)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", default=None, help="e.g. COM8 or /dev/cu.usbserial-XXXX")
    ap.add_argument("--fake", action="store_true", help="run without the board")
    args = ap.parse_args()

    error = None
    if args.fake or not args.port:
        link = FakeLink()
    else:
        try:
            link = open_link(args.port)
        except Exception as e:  # port missing / busy: keep the window usable
            error = f"{args.port}: {e}"
            link = FakeLink()

    pygame.init()
    screen = pygame.display.set_mode((680, 440))
    pygame.display.set_caption("Baud to Love - board test")
    font = pygame.font.SysFont("consolas,menlo,monospace", 18)
    small = pygame.font.SysFont("consolas,menlo,monospace", 13)
    clock = pygame.time.Clock()

    events = ButtonEvents()
    counts = [0, 0, 0, 0]
    keys_held = [False] * 4          # keyboard 1-4, also works with a real board
    mode = "buttons"                 # "buttons" | "glyph" | "meter" | "all" | "off"
    glyph_i = 0
    meter_t0 = 0.0

    running = True
    while running:
        for ev in pygame.event.get():
            if ev.type == pygame.QUIT:
                running = False
            elif ev.type in (pygame.KEYDOWN, pygame.KEYUP):
                down = ev.type == pygame.KEYDOWN
                if ev.key in KEY_TO_BUTTON:
                    keys_held[KEY_TO_BUTTON[ev.key] - 1] = down
                    if link.is_fake:
                        link.set_button(KEY_TO_BUTTON[ev.key], down)
                elif down and ev.key == pygame.K_ESCAPE:
                    running = False
                elif down and ev.key == pygame.K_g:
                    mode = "glyph"
                    glyph_i = (glyph_i + 1) % len(GLYPH_NAMES)
                elif down and ev.key == pygame.K_m:
                    mode, meter_t0 = "meter", time.monotonic()
                elif down and ev.key == pygame.K_a:
                    mode = "all"
                elif down and ev.key == pygame.K_0:
                    mode = "buttons"

        raw = link.button_word()
        for k in events.poll(raw):
            counts[k - 1] += 1
            mode = "buttons"         # any real press goes back to button mode

        # Build this frame's LED word.
        if mode == "glyph":
            frame = leds.GLYPHS[GLYPH_NAMES[glyph_i]]
        elif mode == "meter":
            n = int((time.monotonic() - meter_t0) * 6) % 17
            frame = leds.meter(n)
        elif mode == "all":
            frame = leds.ALL
        else:
            frame = 0
            for k in range(4):
                if events.held[k] or keys_held[k]:
                    frame |= leds.row_mask(k)
        link.set_leds(frame)

        # Draw.
        screen.fill((24, 18, 20))
        draw_led_mirror(screen, frame, 40, 40, size=34, gap=16, labels=True, font=small)

        lines = [
            f"link     : {'FAKE (keys 1-4)' if link.is_fake else link.port}",
            f"rx lines : {link.rx_count}",
            f"raw word : {raw:016b}  ({raw})",
            f"unpacked : {unpack(raw):04b}   (bit k-1 = button k)",
            "",
            "button   held  pressed",
        ]
        for k in range(4):
            lines.append(f"   {k + 1}      {'#' if events.held[k] else '.'}     {counts[k]}")
        lines += [
            "",
            f"mode     : {mode}" + (f"  [{GLYPH_NAMES[glyph_i]}]" if mode == "glyph" else ""),
            f"led word : {frame:016b}  ({frame})",
            f"on       : {leds.led_numbers(frame)}",
            "",
            "G glyph  M meter  A all  0 off  Esc quit",
        ]
        if error:
            lines.append("")
            lines.append("PORT ERROR (using fake): " + error)
        for i, text in enumerate(lines):
            screen.blit(font.render(text, True, (220, 210, 205)), (270, 36 + i * 22))

        pygame.display.flip()
        clock.tick(30)

    link.close()
    pygame.quit()


if __name__ == "__main__":
    main()
