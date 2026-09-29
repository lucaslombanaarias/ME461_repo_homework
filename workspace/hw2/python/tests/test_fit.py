"""Every string in data/story.json must fit the panels it is drawn in.

Measured with the game's own fonts and wrapping, so this catches overflow
before it shows up on the demo screen."""

import os
import sys
import unittest

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

import pygame  # noqa: E402

import ui  # noqa: E402
from scenes import dialogue, ending, simon  # noqa: E402
from story import Story  # noqa: E402


class Fit(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        pygame.init()
        pygame.display.set_mode((ui.W, ui.H))
        cls.story = Story.load()

    def lines(self, text, size, width):
        return ui.wrap(text, ui.font(size), width)

    def test_dialogue_text_fits(self):
        for nid, node in self.story.nodes.items():
            if "text" in node and Story.kind(node) != "ending":
                n = len(self.lines(node["text"], 22, dialogue.TEXT_WIDTH))
                self.assertLessEqual(n, dialogue.TEXT_MAX_LINES, f"{nid}: {n} lines")
                # Windows fonts are wider than the ones here: even at 24 px the text must still fit
                self.assertLessEqual(len(self.lines(node["text"], 24, dialogue.TEXT_WIDTH)), dialogue.TEXT_MAX_LINES,
                                     f"{nid}: too long for a wider font")

    def test_choice_labels_fit(self):
        for nid, node in self.story.nodes.items():
            for i, c in enumerate(node.get("choices", []), 1):
                n = len(self.lines(c["label"], 19, dialogue.LABEL_WIDTH))
                self.assertLessEqual(n, dialogue.LABEL_MAX_LINES, f"{nid} choice {i}: {n} lines")
                self.assertLessEqual(len(c["label"]), 60, f"{nid} choice {i}")

    def test_ending_text_fits(self):
        for nid, node in self.story.nodes.items():
            if Story.kind(node) == "ending":
                n = len(self.lines(node["text"], 21, ending.TEXT_RECT[2] - 48))
                self.assertLessEqual(n, ending.TEXT_MAX_LINES, f"{nid}: {n} lines")
                self.assertLessEqual(ui.font(56).size(node["title"])[0], ui.W - 160, f"{nid} title too wide")

    def test_minigame_intro_fits(self):
        for nid, node in self.story.nodes.items():
            if Story.kind(node) == "minigame":
                n = len(self.lines(node.get("intro", ""), 22, simon.INTRO_RECT[2] - 48))
                self.assertLessEqual(n, 3, f"{nid}: intro is {n} lines")

    def test_panels_are_inside_the_window_and_clear_of_the_mirror(self):
        mirror = ui.MIRROR_RECT
        for rect in [dialogue.PORTRAIT_RECT, dialogue.NAME_RECT, dialogue.TEXT_RECT, *dialogue.CHOICE_RECTS,
                     simon.INTRO_RECT, *simon.PAD_RECTS, ending.TEXT_RECT]:
            r = pygame.Rect(rect)
            self.assertTrue(pygame.Rect(0, 0, ui.W, ui.H).contains(r), rect)
            self.assertFalse(r.colliderect(mirror), f"{rect} overlaps the LED mirror")


if __name__ == "__main__":
    unittest.main()
