"""Record the headless playthrough as an animated GIF (needs Pillow).

    SDL_VIDEODRIVER=dummy python tools/record_demo.py [out.gif]

Captures every 3rd frame of the 30 Hz loop (10 fps) at half size.
"""

import os
import sys
import threading

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import pygame  # noqa: E402
from PIL import Image  # noqa: E402

import main  # noqa: E402
import playthrough  # noqa: E402

EVERY = 3
SCALE = 0.5
frames = []
_flip = pygame.display.flip
count = [0]


def capturing_flip():
    count[0] += 1
    if count[0] % EVERY == 0:
        surf = pygame.display.get_surface()
        w, h = surf.get_size()
        small = pygame.transform.smoothscale(surf, (int(w * SCALE), int(h * SCALE)))
        data = pygame.image.tobytes(small, "RGB")
        frames.append(Image.frombytes("RGB", small.get_size(), data))
    _flip()


if __name__ == "__main__":
    out = sys.argv[1] if len(sys.argv) > 1 else "demo.gif"
    pygame.display.flip = capturing_flip
    main.MINIGAMES["simon"] = playthrough.main.MINIGAMES["simon"] = (
        lambda node, state: playthrough.SimonScene(node, state, rng=playthrough.random.Random(playthrough.SEED)))
    threading.Thread(target=playthrough.driver, daemon=True).start()
    main.main(["--fake"])
    frames[0].save(out, save_all=True, append_images=frames[1:], duration=int(1000 * EVERY / main.FPS),
                   loop=0, optimize=True)
    print(f"{out}: {len(frames)} frames, {os.path.getsize(out) // 1024} KB")
