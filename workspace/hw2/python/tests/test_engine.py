import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

from engine import Scene, SceneManager  # noqa: E402
from state import GameState  # noqa: E402


class Recorder(Scene):
    def __init__(self, name, log):
        self.name, self.log = name, log
        self.result = None

    def enter(self, state):
        self.log.append(("enter", self.name))

    def exit(self):
        self.log.append(("exit", self.name))

    def resume(self, result):
        self.result = result
        self.log.append(("resume", self.name))

    def on_button(self, k):
        self.log.append(("button", self.name, k))

    def led_frame(self):
        return 0x1FFFF   # deliberately too wide; manager must mask it


class Stack(unittest.TestCase):
    def setUp(self):
        self.log = []
        self.m = SceneManager(GameState())

    def test_push_pop_resume(self):
        a, b = Recorder("a", self.log), Recorder("b", self.log)
        self.m.push(a)
        self.m.push(b)
        self.assertIs(self.m.current, b)
        self.assertIs(b.manager, self.m)
        self.m.on_button(3)
        self.m.pop({"won": True})
        self.assertIs(self.m.current, a)
        self.assertIsNone(b.manager)
        self.assertEqual(a.result, {"won": True})
        self.assertEqual(self.log, [("enter", "a"), ("enter", "b"), ("button", "b", 3),
                                    ("exit", "b"), ("resume", "a")])

    def test_replace(self):
        a, b = Recorder("a", self.log), Recorder("b", self.log)
        self.m.push(a)
        self.m.replace(b)
        self.assertEqual(self.m.stack, [b])
        self.assertEqual(self.log, [("enter", "a"), ("exit", "a"), ("enter", "b")])

    def test_empty_manager_is_safe(self):
        self.m.on_button(1)
        self.m.update(0.1)
        self.assertIsNone(self.m.current)
        self.assertEqual(self.m.led_frame(), 0)

    def test_led_frame_masked(self):
        self.m.push(Recorder("a", self.log))
        self.assertEqual(self.m.led_frame(), 0xFFFF)

    def test_pop_last_scene(self):
        self.m.push(Recorder("a", self.log))
        self.m.pop()
        self.assertIsNone(self.m.current)


class State(unittest.TestCase):
    def test_affection_clamped(self):
        s = GameState()
        self.assertEqual(s.add_affection(20), 10)
        self.assertEqual(s.affection, 16)
        self.assertEqual(s.add_affection(-100), -16)
        self.assertEqual(s.affection, 0)
        self.assertEqual(s.add_affection(0), 0)

    def test_reset(self):
        s = GameState()
        s.add_affection(3)
        s.set_flags(["x"])
        s.node_id = "n"
        s.history.append("n")
        s.reset()
        self.assertEqual((s.affection, s.flags, s.node_id, s.history), (6, set(), None, []))


if __name__ == "__main__":
    unittest.main()
