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
from scenes import dialogue  # noqa: E402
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
        "gated": {"text": "pick", "choices": [{"label": "1", "next": "end_hi", "affection": 6},
                                             {"label": "2", "next": "end_hi"},
                                             {"label": "3", "next": "end_hi", "affection": -1},
                                             {"label": "4", "next": "end_hi", "affection": -6}]},
        "end_hi": {"ending": "good", "title": "G", "text": "good", "min_affection": 10, "else": "end_mid"},
        "end_mid": {"ending": "neutral", "title": "N", "text": "meh", "min_affection": 4, "else": "end"},
        "end": {"ending": "bad", "title": "T", "text": "bye"},
    },
})


def make(start=None, restart=True):
    state = GameState()
    manager = SceneManager(state)
    ended = []
    scene = DialogueScene(STORY, restart=(lambda: ended.append(True)) if restart else None, start=start)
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

    def test_typewriter_reveals_at_its_rate(self):
        m, s, st, _ = make()
        s.update(0.1)
        self.assertEqual(int(s.shown), int(dialogue.TYPE_CPS * 0.1))
        self.assertFalse(s.text_done)
        s.update(len(s.text) / dialogue.TYPE_CPS)
        self.assertTrue(s.text_done)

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
        m.on_button(3)                     # win (button 3 also wins)
        self.assertEqual(st.affection, 7)
        self.assertIs(m.current, s)        # the +3 flash plays out first...
        self.assertIsNotNone(s.pending)
        s.update(dialogue.METER_FLASH + 0.05)
        self.assertIsInstance(m.current, EndingScene)   # ...then the ending

    def test_stub_ignores_early_press(self):
        m, s, st, _ = make()
        finish_text(s)
        m.on_button(4)
        stub = m.current
        m.on_button(1)
        stub.update(0.29)
        m.on_button(1)
        self.assertIs(m.current, stub)
        stub.update(0.02)
        m.on_button(1)
        self.assertIsNot(m.current, stub)

    def test_transition_waits_for_meter_flash(self):
        m, s, st, _ = make()
        finish_text(s)
        s.on_button(1)                     # +2 -> c (a continue node: no wait)
        self.assertEqual(s.node_id, "c")
        self.assertIsNone(s.pending)
        finish_text(s)
        s.on_button(1)                     # -> a
        finish_text(s)
        s.on_button(2)                     # -1 -> c, again immediate
        finish_text(s)
        s.on_button(1)                     # -> a
        finish_text(s)
        st.flags.add("seen")
        choice = s.node["choices"][2]
        choice["affection"] = 1
        try:
            s.on_button(3)                 # +1 then ending: must wait for the flash
            self.assertIs(m.current, s)
            self.assertEqual(s.led_frame(), leds.meter(st.affection))
            s.on_button(1)                 # presses are ignored while pending
            self.assertIs(m.current, s)
            s.update(dialogue.METER_FLASH / 2)
            self.assertIs(m.current, s)
            s.update(dialogue.METER_FLASH / 2 + 0.01)
            self.assertIsInstance(m.current, EndingScene)
        finally:
            del choice["affection"]

    def test_affection_gated_endings(self):
        # start 6: +6 -> 12 good; 6 -> neutral; -1 -> 5 neutral; -6 -> 0 bad
        for button, expected in ((1, "G"), (2, "N"), (3, "N"), (4, "T")):
            m, s, st, _ = make(start="gated")
            finish_text(s)
            m.on_button(button)
            s.update(dialogue.METER_FLASH + 0.05)
            self.assertIsInstance(m.current, EndingScene, button)
            self.assertEqual(m.current.node["title"], expected, button)

    def test_ending_calls_restart(self):
        m, s, st, ended = make()
        finish_text(s)
        m.on_button(1); finish_text(s)     # a -> c
        m.on_button(1); finish_text(s)     # c -> a
        m.on_button(3)                     # locked choice now open -> end
        ending = m.current
        self.assertIsInstance(ending, EndingScene)
        m.on_button(1)                     # too early: ignored
        ending.update(1.0)
        m.on_button(1)                     # exactly 1.0 s: still ignored
        self.assertEqual(ended, [])
        ending.update(0.01)
        m.on_button(1)
        self.assertEqual(ended, [True])

    def test_ending_without_restart_quits(self):
        m, s, st, _ = make(start="c", restart=False)
        finish_text(s)
        m.on_button(1); finish_text(s)     # -> a
        st.flags.add("seen")
        m.on_button(3)                     # -> end
        self.assertIsInstance(m.current, EndingScene)
        m.current.update(1.5)
        m.on_button(1)
        self.assertTrue(m.quit_requested)

    def test_title_ignores_early_press(self):
        m = SceneManager(GameState())
        title = TitleScene(lambda: DialogueScene(STORY))
        m.push(title)
        m.on_button(1)
        m.update(0.3)
        m.on_button(1)
        self.assertIs(m.current, title)
        m.update(0.01)
        m.on_button(1)
        self.assertIsInstance(m.current, DialogueScene)

    def test_fresh_dialogue_does_not_resume_at_ending(self):
        m, s, st, _ = make(start="c")
        finish_text(s)
        m.on_button(1); finish_text(s)     # -> a
        st.flags.add("seen")
        m.on_button(3)                     # -> end
        self.assertEqual(st.node_id, "a")  # endings are not resumable points
        m.replace(DialogueScene(STORY))
        self.assertEqual(m.current.node_id, "a")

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

    def test_node_can_force_heartbeat(self):
        m, s, st, _ = make()
        finish_text(s)
        s.update(5.0)
        s.t = 0.05
        st.affection = 3
        self.assertFalse(s.led_frame() & leds.LED16)
        s.node["heartbeat"] = True
        try:
            self.assertTrue(s.led_frame() & leds.LED16)
        finally:
            del s.node["heartbeat"]

    def test_shipped_story_winner_never_gets_the_bad_ending(self):
        from scenes.simon import SimonScene
        story = Story.load()
        for button in (1, 2, 3, 4):
            state = GameState()
            state.affection = 0
            m = SceneManager(state)
            s = DialogueScene(story, minigames={"simon": lambda n, st: SimonScene(n, st)},
                              restart=lambda: None, start="test1")
            m.push(s)
            m.pop({"won": True, "rounds": 5})          # the Simon scene pops with a win
            self.assertEqual(s.node_id, "win1")
            finish_text(s)
            m.on_button(button)
            s.update(dialogue.METER_FLASH + 0.05)
            self.assertIs(m.current, s, button)         # act 2 continues, no ending yet
            self.assertIn(s.node_id, ("act2", "act2_cold"), button)
        for start, button in (("react_lose", 4), ("rally_lose", 4), ("final", 2)):
            state = GameState()
            state.affection = 0
            m = SceneManager(state)
            s = DialogueScene(story, restart=lambda: None, start=start)
            m.push(s)
            finish_text(s)
            m.on_button(button)                         # the "see you in lab" style replies
            self.assertEqual(m.current.node["title"], "Pending", start)

    def test_shipped_story_good_ending_is_reachable(self):
        story = Story.load()
        state = GameState()
        state.affection = 16
        m = SceneManager(state)
        s = DialogueScene(story, restart=lambda: None, start="final")
        m.push(s)
        finish_text(s)
        m.on_button(1)
        s.update(dialogue.METER_FLASH + 0.05)
        self.assertEqual(m.current.node["title"], "Committed")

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
        m.on_button(1)                     # win -> pending ending
        m.draw(self.screen)
        m.update(dialogue.METER_FLASH + 0.05)
        self.assertIsInstance(m.current, EndingScene)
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
