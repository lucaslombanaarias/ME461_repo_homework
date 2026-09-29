import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

import buttons  # noqa: E402
from serial_link import FakeLink  # noqa: E402


class FakeClock:
    def __init__(self):
        self.t = 0.0

    def __call__(self):
        return self.t


class Mapping(unittest.TestCase):
    def test_bit_order(self):
        # button 1 = GPIO4 = bit 0 ... button 4 = GPIO7 = bit 3
        self.assertEqual(buttons.unpack(0b0001), 0b0001)
        self.assertEqual(buttons.unpack(0b1000), 0b1000)
        self.assertEqual(buttons.unpack(0b0110), 0b0110)
        for k, b in enumerate(buttons.BUTTON_BITS):
            self.assertEqual(buttons.unpack(1 << b), 1 << k)

    def test_ignores_high_bits(self):
        self.assertEqual(buttons.unpack(0xFFF0), 0)

    def test_pack_roundtrip(self):
        for raw in range(16):
            held = [bool(buttons.unpack(raw) >> k & 1) for k in range(4)]
            self.assertEqual(buttons.pack(held), raw)

    def test_fake_link_matches_board_format(self):
        link = FakeLink()
        link.set_button(1, True)
        self.assertEqual(link.button_word(), 1 << buttons.BUTTON_BITS[0])
        self.assertEqual(buttons.unpack(link.button_word()), 0b0001)


class Edges(unittest.TestCase):
    def setUp(self):
        self.clock = FakeClock()
        self.ev = buttons.ButtonEvents(lockout=0.03, clock=self.clock)

    def raw(self, *pressed):
        return buttons.pack([k in pressed for k in (1, 2, 3, 4)])

    def test_press_fires_once_while_held(self):
        self.assertEqual(self.ev.poll(self.raw(2)), [2])
        self.clock.t += 0.05
        self.assertEqual(self.ev.poll(self.raw(2)), [])   # still held: no repeat
        self.clock.t += 0.05
        self.assertEqual(self.ev.poll(self.raw()), [])    # release: nothing
        self.clock.t += 0.05
        self.assertEqual(self.ev.poll(self.raw(2)), [2])  # new press

    def test_held_levels_tracked(self):
        self.ev.poll(self.raw(1, 4))
        self.assertTrue(self.ev.is_held(1))
        self.assertFalse(self.ev.is_held(2))
        self.assertTrue(self.ev.is_held(4))

    def test_simultaneous_presses(self):
        self.assertEqual(self.ev.poll(self.raw(1, 3)), [1, 3])

    def test_lockout_swallows_bounce(self):
        self.assertEqual(self.ev.poll(self.raw(1)), [1])
        self.clock.t += 0.01
        self.ev.poll(self.raw())
        self.clock.t += 0.01
        self.assertEqual(self.ev.poll(self.raw(1)), [])   # 20 ms later: bounce
        self.clock.t += 0.05
        self.ev.poll(self.raw())
        self.clock.t += 0.05
        self.assertEqual(self.ev.poll(self.raw(1)), [1])  # real press later


if __name__ == "__main__":
    unittest.main()
