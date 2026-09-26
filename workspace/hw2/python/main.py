"""Baud to Love - ME461 HW2.

    python main.py --port COM8          # with the RedBoard
    python main.py --fake               # keyboard only (keys 1-4 = buttons)

Keys always work as a backup for the physical buttons.  P or F12 saves a
screenshot next to this file (for Gradescope).  M mutes everything, N turns
just the music off.  Esc quits.
"""

import argparse
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import pygame  # noqa: E402

import buttons  # noqa: E402
import portrait  # noqa: E402
import ui  # noqa: E402
from audio import Audio, audio  # noqa: E402
from engine import SceneManager  # noqa: E402
from ledmirror import draw_led_mirror  # noqa: E402
from scenes.dialogue import DialogueScene  # noqa: E402
from scenes.pong import PongScene  # noqa: E402
from scenes.reaction import ReactionScene  # noqa: E402
from scenes.simon import SimonScene  # noqa: E402
from scenes.title import TitleScene  # noqa: E402
from serial_link import FakeLink, open_link  # noqa: E402
from state import GameState  # noqa: E402
from story import Story, StoryError  # noqa: E402

FPS = 30
MAX_DT = 0.1            # a stalled frame (window drag, screenshot save) counts as 100 ms, not seconds
KEY_TO_BUTTON = {pygame.K_1: 1, pygame.K_2: 2, pygame.K_3: 3, pygame.K_4: 4,
                 pygame.K_KP1: 1, pygame.K_KP2: 2, pygame.K_KP3: 3, pygame.K_KP4: 4}
SCREENSHOT_KEYS = (pygame.K_F12, pygame.K_p)
MINIGAMES = {
    "simon": lambda node, state: SimonScene(node, state),
    "reaction": lambda node, state: ReactionScene(node, state),
    "pong": lambda node, state: PongScene(node, state),
}
TOAST_MS = 1800


def parse_args(argv=None):
    ap = argparse.ArgumentParser(description="Baud to Love")
    ap.add_argument("--port", default=None, help="COM8, /dev/cu.usbserial-XXXX ...")
    ap.add_argument("--fake", action="store_true", help="run without the board")
    ap.add_argument("--story", default=None, help="path to a story .json")
    ap.add_argument("--start", default=None, help="node id to start at (skips the title)")
    ap.add_argument("--look", default=None, choices=portrait.LOOKS, help="RED's look (also key B on the title)")
    return ap.parse_args(argv)


def load_story(args):
    """Exit with a one-line message instead of a traceback on a bad story."""
    try:
        story = Story.load(args.story) if args.story else Story.load()
    except StoryError as e:
        sys.exit(f"story error: {e}")
    if args.start and args.start not in story.nodes:
        sys.exit(f"no node called {args.start!r}; options: {', '.join(sorted(story.nodes))}")
    return story


def connect(args):
    """Returns (link, status text).  Falls back to FakeLink with the error shown."""
    if args.fake or not args.port:
        return FakeLink(), "no board: keys 1-4 are the buttons"
    try:
        return open_link(args.port), f"board on {args.port}"
    except Exception as e:
        print(f"could not open {args.port}: {e}")
        return FakeLink(), f"no board on {args.port} ({type(e).__name__}); keys 1-4 are the buttons"


def link_warning(link):
    if link.is_fake:
        return None
    if not link.connected:
        return "board disconnected: reconnect the USB cable and restart"
    if not link.alive():
        return "no data from the board: wrong COM port? press RESET on the board"
    return None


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
    story = load_story(args)
    if args.look:
        portrait.set_body(args.look)
    link, status = connect(args)
    print(status)

    try:
        Audio.pre_init()
        pygame.init()
        audio.init()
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
        keys_tapped = [False] * 4             # key presses since the last poll (see SerialLink._seen)
        toast = None                          # (text, expires_at_ms)
        running = True
        while running and manager.current and not manager.quit_requested:
            dt = min(clock.tick(FPS) / 1000.0, MAX_DT)
            for ev in pygame.event.get():
                if ev.type == pygame.QUIT:
                    running = False
                elif ev.type in (pygame.KEYDOWN, pygame.KEYUP):
                    down = ev.type == pygame.KEYDOWN
                    if ev.key in KEY_TO_BUTTON:
                        i = KEY_TO_BUTTON[ev.key] - 1
                        keys_held[i] = down
                        keys_tapped[i] |= down
                    elif down and ev.key == pygame.K_ESCAPE:
                        running = False
                    elif down and ev.key in SCREENSHOT_KEYS:
                        toast = ("saved " + os.path.basename(save_screenshot(screen)),
                                 pygame.time.get_ticks() + TOAST_MS)
                    elif down and ev.key == pygame.K_m:
                        toast = ("muted" if audio.toggle_mute() else "sound on", pygame.time.get_ticks() + TOAST_MS)
                    elif down and ev.key == pygame.K_n:
                        toast = ("music on" if audio.toggle_music() else "music off", pygame.time.get_ticks() + TOAST_MS)
                    elif down and ev.key == pygame.K_b and isinstance(manager.current, TitleScene):
                        toast = ("look: " + manager.current.toggle_look(), pygame.time.get_ticks() + TOAST_MS)
                elif ev.type == pygame.WINDOWFOCUSLOST:
                    keys_held = [False] * 4   # never leave a key "held" after alt-tab

            # A key tapped and released inside one frame still counts as one press.
            raw = link.button_word() | buttons.pack(keys_held) | buttons.pack(keys_tapped)
            keys_tapped = [False] * 4
            for k in events.poll(raw):
                manager.on_button(k)
            manager.held = list(events.held)
            manager.update(dt)

            manager.draw(screen)
            frame = manager.led_frame()
            link.set_leds(frame)
            draw_led_mirror(screen, frame, ui.MIRROR_RECT.x + 24, ui.MIRROR_RECT.y, size=22, gap=10)
            screen.blit(ui.font(12, mono=True).render("board LEDs (live)", True, ui.DIM),
                        (ui.MIRROR_RECT.x, ui.MIRROR_RECT.bottom - 20))
            screen.blit(ui.font(12, mono=True).render(status, True, ui.DIM), (40, 44))
            warning = link_warning(link)
            if warning:
                screen.blit(ui.font(12, mono=True).render(warning, True, ui.ACCENT), (40, 58))
            if toast and pygame.time.get_ticks() < toast[1]:
                img = ui.font(14, mono=True).render(toast[0], True, ui.ACCENT)
                screen.blit(img, img.get_rect(topright=(ui.W - 40, 44)))
            pygame.display.flip()
    except KeyboardInterrupt:
        pass
    finally:
        link.close()                          # leaves the board dark, frees the COM port
        pygame.quit()


if __name__ == "__main__":
    main()
