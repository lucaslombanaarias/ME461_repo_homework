"""Headless playthrough of main.py used as a smoke test and to render
screenshots without a display.

    SDL_VIDEODRIVER=dummy python tools/playthrough.py

Posts keyboard events on a timer: title -> boot -> flirt -> sync -> minigame
stub (win) -> win1 -> good ending -> restart, saving a screenshot at each
interesting point (screenshot_N.png next to main.py), then quits.
"""

import os
import sys
import threading
import time

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

import pygame  # noqa: E402

import main  # noqa: E402


def key(k, hold=0.12):
    pygame.event.post(pygame.event.Event(pygame.KEYDOWN, key=k, mod=0, unicode="", scancode=0))
    time.sleep(hold)
    pygame.event.post(pygame.event.Event(pygame.KEYUP, key=k, mod=0, unicode="", scancode=0))
    time.sleep(0.15)


def driver():
    time.sleep(0.8); key(pygame.K_F12)      # 1 title
    key(pygame.K_1)                          # title -> boot
    time.sleep(0.5); key(pygame.K_F12)      # 2 mid-typewriter
    key(pygame.K_1); key(pygame.K_F12)      # 3 boot with choices
    key(pygame.K_3)                          # flirt (+2)
    time.sleep(0.2); key(pygame.K_F12)      # 4 meter flash
    key(pygame.K_1); key(pygame.K_2)         # skip, "Gorgeous" -> sync (+2)
    key(pygame.K_1); key(pygame.K_1)         # skip, "Bring it" -> minigame stub
    time.sleep(0.4); key(pygame.K_F12)      # 5 stub
    key(pygame.K_1)                          # stub: win -> win1 (+3)
    key(pygame.K_1); key(pygame.K_3)         # skip, backpack -> end_good (+2)
    time.sleep(1.2); key(pygame.K_F12)      # 6 ending
    key(pygame.K_1)                          # restart -> title
    time.sleep(0.5); key(pygame.K_ESCAPE)


if __name__ == "__main__":
    threading.Thread(target=driver, daemon=True).start()
    main.main(["--fake"])
    print("playthrough OK")
