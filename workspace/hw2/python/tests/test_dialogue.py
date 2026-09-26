"""Headless tests of the dialogue flow (SDL dummy video driver)."""

import os
import sys
import unittest

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

import pygame  # noqa: E402

import leds  # noqa: E402
import ui  # noqa: E402
from engine import SceneManager  # noqa: E402
from scenes.dialogue import DialogueScene, MinigameStub  # noqa: E402
from scenes.ending import EndingScene  # noqa: E402
from scenes.title import TitleScene  # noqa: E402
from state import GameState  # noqa: E402
from story import Story  # noqa: E402

STORY = Story({
    "start": "a",
    "nodes": {
        "a": {"mood": "happy", "text": "hello there",
              "choices": [{"label": "up", "next": "c", "affection": 2, "sets": ["seen"]},
                          {"label": "down", "next": "c", "affection": -1},
                          {"label": "locked", "next": "end", "requires": "seen"},
                          {"label": "game", "next": "g"}]},
        "c": {"mood": "sleepy", "text": "continue", "next": "a"},
        "g": {"minigame": "simon", "intro": "go",
              "on_win": {"next": "end", "affection": 3}, "on_lose": {"next": "c", "affection": -2}},
        "end": {"ending": "good", "title": "T", "text": "bye"},
    },
})


def make(start=None):
    state = GameState()
    manager = SceneManager(state)
    ended = []
    scene = DialogueScene(STORY, restart=lambda: ended.append(True), start=start)
    manager.push(scene)
    return manager, scene, state, ended


def finish_text(scene):
    scene.update(100.0)


class Flow(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        pygame.init()
        cls.screen = pygame.display.set_mode((ui.W, ui.H))

    def test_first_press_skips_typewriter(self):
        m, s, st, _ = make()
        self.assertFalse(s.text_done)
        m.on_button(1)
        self.assertTrue(s.text_done)
        self.assertEqual(s.node_id, "a")            # did not pick a choice

    def test_choice_applies_affection_flags_and_moves(self):
        m, s, st, _ = make()
        finish_text(s)
        m.on_button(1)
        self.assertEqual(st.affection, 8)
        self.assertTrue(st.has("seen"))
        self.assertEqual(s.node_id, "c")
        self.assertEqual(st.history, ["a", "c"])

    def test_locked_choice_is_noop_until_flag_set(self):
        m, s, st, _ = make()
        finish_text(s)
        m.on_button(3)
        self.assertEqual(s.node_id, "a")
        self.assertEqual(s.flash[0], "nope")
        m.on_button(1)                     # sets "seen", goes to c
        finish_text(s)
        m.on_button(4)                     # continue node: any button -> a
        self.assertEqual(s.node_id, "a")
        finish_text(s)
        m.on_button(3)                     # now allowed
        self.assertIsInstance(m.current, EndingScene)

    def test_continue_node_any_button(self):
        m, s, st, _ = make(start="c")
        finish_text(s)
        m.on_button(2)
        self.assertEqual(s.node_id, "a")

    def test_minigame_stub_win_and_lose(self):
        m, s, st, _ = make()
        finish_text(s)
        m.on_button(4)
        self.assertIsInstance(m.current, MinigameStub)
        m.current.update(1.0)
        m.on_button(2)                     # lose
        self.assertIs(m.current, s)
        self.assertEqual(st.affection, 4)
        self.assertEqual(s.node_id, "c")
        self.assertEqual(st.last_result, {"won": False, "rounds": 0})

        finish_text(s)
        m.on_button(1)                     # -> a
        finish_text(s)
        m.on_button(4)                     # -> minigame again
        m.current.update(1.0)
        m.on_button(1)                     # win
        self.assertEqual(st.affection, 7)
        self.assertIsInstance(m.current, EndingScene)

    def test_ending_calls_restart(self):
        m, s, st, ended = make()
        finish_text(s)
        m.on_button(1); finish_text(s)     # a -> c
        m.on_button(1); finish_text(s)     # c -> a
        m.on_button(3)                     # locked choice now open -> end
        ending = m.current
        self.assertIsInstance(ending, EndingScene)
        ending.update(2.0)
        m.on_button(1)
        self.assertEqual(ended, [True])

    def test_led_meter_flash_then_mood(self):
        m, s, st, _ = make()
        finish_text(s)
        self.assertEqual(s.led_frame() & 0x7FFF, leds.GLYPHS["happy"])
        m.on_button(1)                     # +2 -> meter shows 8 for a moment
        self.assertEqual(s.led_frame(), leds.meter(8))
        s.update(5.0)
        self.assertEqual(s.led_frame() & 0x7FFF, leds.GLYPHS["sleepy"])

    def test_heartbeat_only_when_affection_high(self):
        m, s, st, _ = make()
        finish_text(s)
        s.update(5.0)
        st.affection = 12
        s.t = 0.05                          # inside the first pulse
        self.assertTrue(s.led_frame() & leds.LED16)
        st.affection = 11
        self.assertFalse(s.led_frame() & leds.LED16)

    def test_every_scene_draws_without_error(self):
        m, s, st, _ = make()
        for _ in range(3):
            m.update(0.05)
            m.draw(self.screen)
        finish_text(s)
        m.draw(self.screen)
        m.on_button(4)                     # stub
        m.draw(self.screen)
        m.current.update(1.0)
        m.on_button(1)                     # ending
        m.draw(self.screen)
        title = TitleScene(lambda: DialogueScene(STORY))
        m.replace(title)
        m.update(0.5)
        m.draw(self.screen)
        title.on_button(1)
        self.assertIsInstance(m.current, DialogueScene)
        m.draw(self.screen)

    def test_led_frames_are_16_bit(self):
        m, s, st, _ = make()
        for t in (0.0, 0.1, 0.3, 0.9):
            s.t = t
            self.assertLessEqual(s.led_frame(), 0xFFFF)
            self.assertLessEqual(TitleScene(None).led_frame(), 0xFFFF)


if __name__ == "__main__":
    unittest.main()
