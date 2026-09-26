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

    def test_every_face_at_every_size(self):
        for face in FACES:
            for rect in ((0, 0, 240, 240), (0, 0, 140, 140), (0, 0, 120, 120), (0, 0, 60, 60)):
                for t in (0.0, 3.9):                     # open and blinking
                    portrait.draw_portrait(self.screen, rect, face, t)

    def test_photo_overlay(self):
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
                    portrait.draw_portrait(self.screen, (60, 80, 240, 240), face, 0.0)
                    portrait.draw_portrait(self.screen, (60, 80, 120, 120), face, 0.0)
                self.assertIn((240, 240), portrait._scaled)
                scaled = portrait._scaled[(240, 240)]
                self.assertEqual(scaled.get_size(), (240, 180))   # aspect kept, fits width
            finally:
                portrait.PHOTO_PATH, portrait.FACE_PATH = old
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
