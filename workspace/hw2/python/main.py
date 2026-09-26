"""Baud to Love - ME461 HW2.

    python main.py --port COM8          # with the RedBoard
    python main.py --fake               # keyboard only (keys 1-4 = buttons)

Keys always work as a backup for the physical buttons.  F12 saves a
screenshot next to this file (for Gradescope).  Esc quits.
"""

import argparse
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import pygame  # noqa: E402

import buttons  # noqa: E402
import ui  # noqa: E402
from engine import SceneManager  # noqa: E402
from ledmirror import draw_led_mirror  # noqa: E402
from scenes.dialogue import DialogueScene  # noqa: E402
from scenes.title import TitleScene  # noqa: E402
from serial_link import FakeLink, open_link  # noqa: E402
from state import GameState  # noqa: E402
from story import Story  # noqa: E402

FPS = 30
KEY_TO_BUTTON = {pygame.K_1: 1, pygame.K_2: 2, pygame.K_3: 3, pygame.K_4: 4,
                 pygame.K_KP1: 1, pygame.K_KP2: 2, pygame.K_KP3: 3, pygame.K_KP4: 4}
MINIGAMES = {}          # name -> factory(node, state); Simon Says plugs in here


def parse_args(argv=None):
    ap = argparse.ArgumentParser(description="Baud to Love")
    ap.add_argument("--port", default=None, help="COM8, /dev/cu.usbserial-XXXX ...")
    ap.add_argument("--fake", action="store_true", help="run without the board")
    ap.add_argument("--story", default=None, help="path to a story .json")
    ap.add_argument("--start", default=None, help="node id to start at (skips the title)")
    return ap.parse_args(argv)


def connect(args):
    """Returns (link, status text).  Falls back to FakeLink with the error shown."""
    if args.fake or not args.port:
        return FakeLink(), "no board: keys 1-4 are the buttons"
    try:
        return open_link(args.port), f"board on {args.port}"
    except Exception as e:
        return FakeLink(), f"could not open {args.port} ({e}); using keys 1-4"


def save_screenshot(screen):
    n = 1
    while os.path.exists(os.path.join(HERE, f"screenshot_{n}.png")):
        n += 1
    path = os.path.join(HERE, f"screenshot_{n}.png")
    pygame.image.save(screen, path)
    print("saved", path)
    return path


def main(argv=None):
    args = parse_args(argv)
    story = Story.load(args.story) if args.story else Story.load()
    link, status = connect(args)
    print(status)

    pygame.init()
    screen = pygame.display.set_mode((ui.W, ui.H))
    pygame.display.set_caption("Baud to Love")
    clock = pygame.time.Clock()

    state = GameState()
    manager = SceneManager(state)

    def make_dialogue():
        return DialogueScene(story, minigames=MINIGAMES, restart=restart)

    def restart():
        state.reset()
        manager.replace(TitleScene(make_dialogue))

    if args.start:
        manager.push(DialogueScene(story, minigames=MINIGAMES, restart=restart, start=args.start))
    else:
        manager.push(TitleScene(make_dialogue))

    events = buttons.ButtonEvents()
    keys_held = [False] * 4
    running = True
    while running and manager.current and not manager.quit_requested:
        dt = clock.tick(FPS) / 1000.0
        for ev in pygame.event.get():
            if ev.type == pygame.QUIT:
                running = False
            elif ev.type in (pygame.KEYDOWN, pygame.KEYUP):
                down = ev.type == pygame.KEYDOWN
                if ev.key in KEY_TO_BUTTON:
                    keys_held[KEY_TO_BUTTON[ev.key] - 1] = down
                elif down and ev.key == pygame.K_ESCAPE:
                    running = False
                elif down and ev.key == pygame.K_F12:
                    save_screenshot(screen)

        raw = link.button_word() | buttons.pack(keys_held)
        for k in events.poll(raw):
            manager.on_button(k)
        manager.held = list(events.held)
        manager.update(dt)

        manager.draw(screen)
        frame = manager.led_frame()
        link.set_leds(frame)
        draw_led_mirror(screen, frame, 790, 88, size=22, gap=10)
        screen.blit(ui.font(12, mono=True).render("board LEDs (live)", True, ui.DIM), (766, 258))
        screen.blit(ui.font(12, mono=True).render(status, True, ui.DIM), (40, 44))
        if not link.connected:
            screen.blit(ui.font(12, mono=True).render("board disconnected", True, ui.ACCENT), (40, 58))
        pygame.display.flip()

    link.close()
    pygame.quit()


if __name__ == "__main__":
    main()
