"""Reaction test and rally (pong) scenes, driven headless."""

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
from scenes import pong, reaction  # noqa: E402
from scenes.pong import PongScene  # noqa: E402
from scenes.reaction import ReactionScene  # noqa: E402
from state import GameState  # noqa: E402


class Parent(Scene):
    def __init__(self):
        self.result = "unset"

    def resume(self, result):
        self.result = result


def make(cls, seed=1, **node):
    node = {"minigame": "x", "on_win": {"next": "a"}, "on_lose": {"next": "b"}, **node}
    m = SceneManager(GameState())
    p = Parent()
    m.push(p)
    s = cls(node, m.state, rng=random.Random(seed))
    m.push(s)
    return m, s, p


def run_until(s, phase, dt=0.02, limit=2000):
    for _ in range(limit):
        if s.phase == phase:
            return True
        s.update(dt)
    return False


class Reaction(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        pygame.init()
        cls.screen = pygame.display.set_mode((ui.W, ui.H))

    def start(self, s):
        s.update(0.5)
        s.on_button(1)
        self.assertEqual(s.phase, "wait")

    def test_hits_win(self):
        m, s, p = make(ReactionScene, rounds=3)
        self.start(s)
        for r in range(3):
            self.assertTrue(run_until(s, "lit"))
            self.assertEqual(s.led_frame() & 0x7FFF & ~leds.row_mask(4), leds.row_mask(s.row - 1))
            s.update(0.25)
            s.on_button(s.row)
            self.assertEqual(s.last, "hit")
            self.assertAlmostEqual(s.last_time, 0.25, places=2)
            m.draw(self.screen)
            if r < 2:
                self.assertTrue(run_until(s, "wait"))
        self.assertTrue(run_until(s, "done"))
        s.update(reaction.DONE_TIME + 0.1)
        self.assertIs(m.current, p)
        self.assertTrue(p.result["won"])
        self.assertEqual(p.result["rounds"], 3)
        self.assertAlmostEqual(p.result["avg"], 0.25, places=2)

    def test_early_wrong_and_slow_are_misses(self):
        m, s, p = make(ReactionScene, rounds=4)
        self.start(s)
        s.on_button(2)                                   # early
        self.assertEqual((s.last, s.misses), ("early", 1))
        self.assertTrue(run_until(s, "lit"))
        s.on_button(5 - s.row if s.row != 5 - s.row else 1)   # some other row
        self.assertEqual((s.last, s.misses), ("wrong", 2))
        self.assertTrue(run_until(s, "lit"))
        s.update(reaction.LIMIT + 0.05)
        self.assertEqual((s.last, s.misses), ("slow", 3))
        self.assertTrue(run_until(s, "lit"))
        s.on_button(s.row)
        self.assertTrue(run_until(s, "done"))
        self.assertFalse(s.won())
        s.update(reaction.DONE_TIME + 0.1)
        self.assertEqual(p.result["won"], False)
        self.assertEqual(p.result["rounds"], 1)

    def test_one_miss_still_wins(self):
        m, s, p = make(ReactionScene, rounds=2)
        self.start(s)
        s.on_button(1)                                   # early miss
        self.assertTrue(run_until(s, "lit"))
        s.on_button(s.row)
        self.assertTrue(run_until(s, "done"))
        self.assertTrue(s.won())

    def test_intro_and_frames(self):
        m, s, p = make(ReactionScene)
        s.on_button(1)
        self.assertEqual(s.phase, "intro")
        m.draw(self.screen)
        self.start(s)
        for _ in range(60):
            s.update(0.05)
            self.assertLessEqual(s.led_frame(), 0xFFFF)
            m.draw(self.screen)


class Pong(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        pygame.init()
        cls.screen = pygame.display.set_mode((ui.W, ui.H))

    def start(self, s):
        s.update(0.5)
        s.on_button(1)
        self.assertEqual(s.phase, "serve")
        s.on_button(4)
        self.assertEqual(s.phase, "play")

    def follow(self, s):
        """Keep the paddle under the ball until it reaches the bottom row."""
        guard = 0
        while s.phase == "play" and guard < 500:
            s.paddle = s.col if s.row >= 3 else s.paddle
            s.update(0.01)
            guard += 1

    def test_returning_balls_wins(self):
        m, s, p = make(PongScene, rounds=3)
        self.start(s)
        for r in range(1, 4):
            self.follow(s)
            self.assertEqual(s.returns, r)
            self.assertIn(s.phase, ("point", "done"))
            m.draw(self.screen)
            if s.phase == "point":
                s.update(pong.POINT_TIME + 0.01)
        self.assertEqual(s.phase, "done")
        s.update(pong.DONE_TIME + 0.1)
        self.assertEqual(p.result, {"won": True, "rounds": 3})

    def test_three_misses_lose(self):
        m, s, p = make(PongScene, rounds=8)
        self.start(s)
        for miss in range(1, 4):
            guard = 0
            while s.phase == "play" and guard < 500:
                s.paddle = (s.col + 1) % 3 if s.row >= 3 else s.paddle    # never under the ball
                s.update(0.01)
                guard += 1
            self.assertEqual(s.misses, miss)
            if miss < 3:
                self.assertEqual(s.phase, "miss")
                s.update(pong.POINT_TIME + 0.01)
                self.assertEqual(s.phase, "serve")
                s.on_button(4)
        self.assertEqual(s.phase, "done")
        s.update(pong.DONE_TIME + 0.1)
        self.assertEqual(p.result, {"won": False, "rounds": 0})

    def test_ball_falls_straight(self):
        m, s, p = make(PongScene, rounds=5)
        self.start(s)
        col = s.col
        while s.phase == "play" and s.row < 4:
            s.update(0.01)
            self.assertEqual(s.col, col)                 # no sideways drift

    def test_ball_stays_on_grid_and_speeds_up(self):
        m, s, p = make(PongScene, rounds=20)
        self.start(s)
        t0 = s.tick()
        for _ in range(3000):
            s.paddle = s.col if s.row >= 3 else s.paddle
            s.update(0.01)
            self.assertTrue(0 <= s.col <= 2 and 0 <= s.row <= 4, (s.col, s.row))
            self.assertLessEqual(s.led_frame(), 0xFFFF)
            if s.phase == "point":
                s.update(pong.POINT_TIME + 0.01)
            if s.phase == "done":
                break
        self.assertGreater(s.returns, 3)
        self.assertLess(s.tick(), t0)
        self.assertGreaterEqual(s.tick(), pong.TICK_MIN)

    def test_paddle_buttons_and_frames(self):
        m, s, p = make(PongScene)
        m.draw(self.screen)
        self.start(s)
        s.on_button(3)
        self.assertEqual(s.paddle, 2)
        self.assertTrue(s.led_frame() & leds.mask(2, 4))
        s.on_button(1)
        self.assertEqual(s.paddle, 0)
        m.draw(self.screen)


if __name__ == "__main__":
    unittest.main()
