"""Headless playthrough of main.py used as a smoke test and to render
screenshots without a display.

    SDL_VIDEODRIVER=dummy python tools/playthrough.py

Posts keyboard events on a timer: title -> boot -> flirt -> sync -> Simon
Says (played for real, with a seeded pattern) -> win1 -> good ending ->
restart, saving a screenshot at each interesting point (screenshot_N.png next
to main.py), then quits.
"""

import os
import random
import sys
import threading
import time

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

import pygame  # noqa: E402

import main  # noqa: E402
from scenes import simon  # noqa: E402
from scenes.dialogue import MinigameStub  # noqa: E402
from scenes.simon import SimonScene  # noqa: E402

SEED = 7
ROUNDS = 5
KEYS = {1: pygame.K_1, 2: pygame.K_2, 3: pygame.K_3, 4: pygame.K_4}
failed = []


def key(k, hold=0.12):
    try:
        pygame.event.post(pygame.event.Event(pygame.KEYDOWN, key=k, mod=0, unicode="", scancode=0))
        time.sleep(hold)
        pygame.event.post(pygame.event.Event(pygame.KEYUP, key=k, mod=0, unicode="", scancode=0))
    except pygame.error:            # the window already closed (after Esc)
        return
    time.sleep(0.15)


def show_time(round_no):
    on = max(simon.ON_MIN, simon.ON_START - simon.ON_STEP * (round_no - 1))
    return simon.LEAD_IN + round_no * (on + simon.GAP)


def play_simon():
    seq = []
    rng = random.Random(SEED)                # same seed as the scene: same pattern
    for _ in range(ROUNDS):
        seq.append(rng.randint(1, 4))
    time.sleep(0.6)
    key(pygame.K_1)                          # leave the intro
    for r in range(1, ROUNDS + 1):
        time.sleep(show_time(r) + 0.45)      # wait out the "watch" phase
        if r == 2:
            key(pygame.K_F12)                # screenshot mid-game
        for k in seq[:r]:
            key(KEYS[k])
        time.sleep(simon.ROUND_OK_TIME + 0.15)


def driver():
    try:
        time.sleep(0.8); key(pygame.K_F12)      # 1 title
        key(pygame.K_1)                          # title -> boot
        time.sleep(0.5); key(pygame.K_F12)      # 2 mid-typewriter
        key(pygame.K_1); key(pygame.K_F12)      # 3 boot with choices
        key(pygame.K_3)                          # flirt (+2)
        time.sleep(0.2); key(pygame.K_F12)      # 4 meter flash
        key(pygame.K_1); key(pygame.K_2)         # skip, "Gorgeous" -> sync (+2)
        key(pygame.K_1); key(pygame.K_1)         # skip, "Bring it" -> Simon intro
        time.sleep(0.3); key(pygame.K_F12)      # 5 Simon intro
        play_simon()                             # 6 screenshot during round 2; win (+4)
        time.sleep(1.4); key(pygame.K_F12)      # 7 win1
        key(pygame.K_1); key(pygame.K_3)         # skip, backpack (+2) -> act2 after the flash
        time.sleep(1.2); key(pygame.K_1); key(pygame.K_1)   # act2 (continue) -> quiz
        key(pygame.K_1); key(pygame.K_2)         # skip, 115200 (+2) -> quiz_right
        time.sleep(1.2); key(pygame.K_1); key(pygame.K_1)   # -> reflex_intro
        key(pygame.K_1); key(pygame.K_1)         # "Go." -> reaction test (stubbed: 1 = win)
        time.sleep(0.5); key(pygame.K_1)
        time.sleep(1.2); key(pygame.K_1); key(pygame.K_F12); key(pygame.K_3)   # 8 react_win, "stalling" (+2) -> rally_intro
        time.sleep(1.2); key(pygame.K_1); key(pygame.K_1)   # "Serve it." -> rally (stubbed: 1 = win)
        time.sleep(0.5); key(pygame.K_1)
        time.sleep(1.2); key(pygame.K_1); key(pygame.K_2)   # rally_win, "same time tomorrow" (+2) -> final
        time.sleep(1.2); key(pygame.K_1); key(pygame.K_1)   # final: "coming back" (+2) -> good ending
        time.sleep(2.2); key(pygame.K_F12)      # 9 ending
        key(pygame.K_1)                          # restart -> title
        time.sleep(0.5)
    except Exception as e:                       # noqa: BLE001
        failed.append(e)
    finally:
        key(pygame.K_ESCAPE)


if __name__ == "__main__":
    main.MINIGAMES["simon"] = lambda node, state: SimonScene(node, state, rng=random.Random(SEED))
    main.MINIGAMES["reaction"] = main.MINIGAMES["pong"] = MinigameStub   # timing-based; unit tests cover them
    threading.Thread(target=driver, daemon=True).start()
    main.main(["--fake"])
    if failed:
        raise SystemExit(f"driver failed: {failed[0]}")
    print("playthrough OK")
