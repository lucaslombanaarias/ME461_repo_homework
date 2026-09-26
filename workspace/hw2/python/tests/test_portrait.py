import json
import os
import sys
import tempfile
import unittest

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

import pygame  # noqa: E402

import portrait  # noqa: E402
import ui  # noqa: E402

FACES = ["neutral", "happy", "heart", "angry", "surprised", "sleepy", "question", "unknown-face"]


class Drawn(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        pygame.init()
        cls.screen = pygame.display.set_mode((ui.W, ui.H))

    def setUp(self):
        portrait.reset_cache()
        portrait.set_body("guy")

    def test_every_look_face_and_size(self):
        for look in portrait.LOOKS:
            portrait.set_body(look)
            for face in FACES:
                for rect in ((0, 0, 172, 220), (0, 0, 164, 214), (0, 0, 120, 120), (0, 0, 60, 60)):
                    for t in (0.0, 3.9):                     # open and blinking
                        portrait.draw_portrait(self.screen, rect, face, t)

    def test_toggle_cycles_looks(self):
        self.assertEqual(portrait.body, "guy")
        self.assertEqual(portrait.toggle_body(), "girl")
        self.assertEqual(portrait.toggle_body(), "guy")
        with self.assertRaises(ValueError):
            portrait.set_body("robot")

    def test_looks_render_differently(self):
        portrait.set_body("guy")
        a = pygame.image.tobytes(portrait.render_character("neutral", 0.0), "RGBA")
        portrait.set_body("girl")
        b = pygame.image.tobytes(portrait.render_character("neutral", 0.0), "RGBA")
        self.assertNotEqual(a, b)

    def test_photo_head_and_anchor_file(self):
        with tempfile.TemporaryDirectory() as d:
            photo = os.path.join(d, "board.png")
            surf = pygame.Surface((400, 300))
            surf.fill((120, 20, 30))
            pygame.image.save(surf, photo)
            anchors = os.path.join(d, "board_face.json")
            with open(anchors, "w") as f:
                json.dump({"eye_l": [0.3, 0.4], "eye_r": [0.7, 0.4], "mouth": [0.5, 0.7], "scale": 1.2}, f)
            old = portrait.PHOTO_PATH, portrait.FACE_PATH
            portrait.PHOTO_PATH, portrait.FACE_PATH = photo, anchors
            try:
                portrait.reset_cache()
                self.assertEqual(portrait.anchors()["scale"], 1.2)
                for face in FACES:
                    portrait.draw_portrait(self.screen, (60, 80, 172, 220), face, 0.0)
                self.assertEqual(portrait._head.get_size(), portrait.HEAD.size)
            finally:
                portrait.PHOTO_PATH, portrait.FACE_PATH = old
                portrait.reset_cache()

    def test_no_photo_uses_drawn_head(self):
        old = portrait.PHOTO_PATH
        portrait.PHOTO_PATH = os.path.join(tempfile.gettempdir(), "does-not-exist.png")
        try:
            portrait.reset_cache()
            portrait.draw_portrait(self.screen, (60, 80, 172, 220), "happy", 0.0)
            self.assertFalse(portrait._load_photo())
        finally:
            portrait.PHOTO_PATH = old
            portrait.reset_cache()

    def test_bad_anchor_file_is_ignored(self):
        with tempfile.TemporaryDirectory() as d:
            bad = os.path.join(d, "board_face.json")
            with open(bad, "w") as f:
                f.write("{not json")
            old = portrait.FACE_PATH
            portrait.FACE_PATH = bad
            try:
                portrait.reset_cache()
                self.assertEqual(portrait.anchors(), portrait.DEFAULT_ANCHORS)
            finally:
                portrait.FACE_PATH = old
                portrait.reset_cache()


if __name__ == "__main__":
    unittest.main()
