import os
import random
import sys
import unittest

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

import pygame  # noqa: E402

import leds  # noqa: E402
import ui  # noqa: E402
from engine import Scene, SceneManager  # noqa: E402
from scenes import simon  # noqa: E402
from scenes.simon import SimonScene  # noqa: E402
from state import GameState  # noqa: E402

NODE = {"minigame": "simon", "rounds": 3, "intro": "go",
        "on_win": {"next": "x"}, "on_lose": {"next": "y"}}


class Parent(Scene):
    def __init__(self):
        self.result = "unset"

    def resume(self, result):
        self.result = result


def make(seed=1, rounds=3):
    node = dict(NODE, rounds=rounds)
    m = SceneManager(GameState())
    parent = Parent()
    m.push(parent)
    s = SimonScene(node, m.state, rng=random.Random(seed))
    m.push(s)
    return m, s, parent


def run_until(s, phase, dt=0.05, limit=400):
    for _ in range(limit):
        if s.phase == phase:
            return True
        s.update(dt)
    return False


def start(s):
    s.update(0.5)
    s.on_button(1)          # leave the intro
    assert s.phase == "show"


class Flow(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        pygame.init()
        cls.screen = pygame.display.set_mode((ui.W, ui.H))

    def test_intro_ignores_early_press(self):
        m, s, p = make()
        s.on_button(1)
        self.assertEqual(s.phase, "intro")
        start(s)
        self.assertEqual(len(s.seq), 1)

    def test_round_starts_with_a_dark_lead_in(self):
        m, s, p = make()
        start(s)
        self.assertEqual(s.lit, 0)
        self.assertEqual(s.led_frame() & 0x7FFF & ~leds.row_mask(4), 0)
        s.update(simon.LEAD_IN - 0.05)
        self.assertEqual(s.lit, 0)
        s.update(0.1)
        self.assertEqual(s.lit, s.seq[0])

    def test_show_lights_each_step_then_waits_for_input(self):
        m, s, p = make()
        start(s)
        seen = []
        for _ in range(200):
            if s.phase != "show":
                break
            frame = s.led_frame() & 0x7FFF & ~leds.row_mask(4)
            row = next((r for r in range(4) if frame == leds.row_mask(r)), None)
            if row is not None and (not seen or seen[-1] != row + 1):
                seen.append(row + 1)
            s.update(0.02)
        self.assertEqual(s.phase, "input")
        self.assertEqual(seen, s.seq)

    def test_equal_consecutive_rows_have_a_dark_gap(self):
        m, s, p = make()
        start(s)
        s.update(simon.LEAD_IN + 0.01)
        s.seq = [2, 2]
        s.step = 0
        s._show_step()
        trace = []
        while s.phase == "show":
            trace.append(s.lit)
            s.update(0.1)                        # the main loop clamps dt to 0.1 s
        runs = [k for i, k in enumerate(trace) if i == 0 or trace[i - 1] != k]
        self.assertEqual(runs, [2, 0, 2, 0])

    def test_win_after_target_rounds(self):
        m, s, p = make(rounds=3)
        start(s)
        for round_no in (1, 2, 3):
            self.assertTrue(run_until(s, "input"))
            self.assertEqual(len(s.seq), round_no)
            for k in list(s.seq):
                s.on_button(k)
                s.update(0.05)
            self.assertEqual(s.phase, "round_ok")
            self.assertEqual(s.completed, round_no)
            if round_no < 3:
                self.assertTrue(run_until(s, "show"))
        s.update(simon.ROUND_OK_TIME + 0.1)
        self.assertIs(m.current, p)
        self.assertEqual(p.result, {"won": True, "rounds": 3})

    def test_wrong_press_fails_with_rounds_completed(self):
        m, s, p = make(rounds=5)
        start(s)
        self.assertTrue(run_until(s, "input"))
        for k in list(s.seq):                        # clear round 1
            s.on_button(k)
        self.assertTrue(run_until(s, "input"))       # round 2
        wrong = 1 if s.seq[0] != 1 else 2
        s.on_button(wrong)
        self.assertEqual(s.phase, "fail")
        self.assertEqual(s.fail_reason, "wrong")
        s.update(simon.FAIL_TIME + 0.1)
        self.assertEqual(p.result, {"won": False, "rounds": 1})

    def test_timeout_fails(self):
        m, s, p = make()
        start(s)
        self.assertTrue(run_until(s, "input"))
        s.update(simon.INPUT_TIMEOUT + 0.1)
        self.assertEqual(s.phase, "fail")
        self.assertEqual(s.fail_reason, "timeout")
        m.draw(self.screen)
        s.update(simon.FAIL_TIME + 0.1)
        self.assertEqual(p.result, {"won": False, "rounds": 0})

    def test_presses_ignored_while_showing(self):
        m, s, p = make()
        start(s)
        s.on_button(3)
        self.assertEqual(s.phase, "show")

    def test_pips_track_progress(self):
        m, s, p = make(rounds=4)
        self.assertEqual(s.pips(), 0)
        s.completed = 2
        self.assertEqual(s.pips(), leds.mask(0, 4) | leds.mask(1, 4))
        s.completed = 4
        self.assertEqual(s.pips(), leds.row_mask(4) | leds.LED16)

    def test_pips_light_one_per_round_for_five_rounds(self):
        m, s, p = make(rounds=5)
        counts = []
        for c in range(5):
            s.completed = c
            counts.append(bin(s.pips()).count("1"))
        self.assertEqual(counts, [0, 1, 2, 3, 4])
        self.assertTrue(s.pips() & leds.LED16)        # final round lights LED16

    def test_speed_up_but_not_below_min(self):
        m, s, p = make()
        s.round = 1
        self.assertAlmostEqual(s.on_seconds(), simon.ON_START)
        s.round = 50
        self.assertAlmostEqual(s.on_seconds(), simon.ON_MIN)

    def test_draw_every_phase(self):
        m, s, p = make()
        m.draw(self.screen)
        start(s)
        m.draw(self.screen)
        self.assertTrue(run_until(s, "input"))
        m.draw(self.screen)
        s.on_button(s.seq[0])
        m.draw(self.screen)                          # round_ok
        s._fail()
        m.draw(self.screen)
        for t in (0.0, 0.3, 0.7):
            s.t = s.phase_t + t
            self.assertLessEqual(s.led_frame(), 0xFFFF)


if __name__ == "__main__":
    unittest.main()
