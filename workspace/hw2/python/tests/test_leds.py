import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

import leds  # noqa: E402


class GridMath(unittest.TestCase):
    def test_bit_matches_led_numbers(self):
        # LED at (col, row) is LED number 5*col + row + 1, bit = number - 1
        self.assertEqual(leds.bit(0, 0), 0)      # LED1
        self.assertEqual(leds.bit(0, 4), 4)      # LED5
        self.assertEqual(leds.bit(1, 0), 5)      # LED6
        self.assertEqual(leds.bit(2, 4), 14)     # LED15
        self.assertEqual(leds.LED16, 1 << 15)

    def test_off_grid_raises(self):
        with self.assertRaises(ValueError):
            leds.bit(3, 0)
        with self.assertRaises(ValueError):
            leds.bit(0, 5)

    def test_column_masks(self):
        self.assertEqual(leds.col_mask(0), 0x001F)
        self.assertEqual(leds.col_mask(1), 0x03E0)
        self.assertEqual(leds.col_mask(2), 0x7C00)

    def test_row_masks(self):
        self.assertEqual(leds.row_mask(0), 0x0421)          # LED1, 6, 11
        self.assertEqual(leds.row_mask(4) | leds.LED16, 0xC210)  # LED5, 10, 15, 16
        everything = leds.LED16
        for r in range(leds.ROWS):
            everything |= leds.row_mask(r)
        self.assertEqual(everything, 0xFFFF)

    def test_led_numbers(self):
        self.assertEqual(leds.led_numbers(0x0005), [1, 3])
        self.assertEqual(leds.led_numbers(leds.row_mask(0)), [1, 6, 11])


class Glyphs(unittest.TestCase):
    def test_glyph_builds_expected_bits(self):
        word = leds.glyph(["X..", "...", "...", "...", "..X"])
        self.assertEqual(word, leds.mask(0, 0) | leds.mask(2, 4))
        self.assertEqual(leds.led_numbers(word), [1, 15])

    def test_glyph_never_uses_led16(self):
        for name, word in leds.GLYPHS.items():
            self.assertFalse(word & leds.LED16, name)
            self.assertLessEqual(word, 0x7FFF, name)

    def test_glyph_shape_validation(self):
        with self.assertRaises(ValueError):
            leds.glyph(["XXX"])
        with self.assertRaises(ValueError):
            leds.glyph(["XXXX"] * 5)

    def test_to_grid_roundtrip(self):
        word = leds.GLYPHS["heart"] | leds.LED16
        rows, led16 = leds.to_grid(word)
        self.assertTrue(led16)
        rebuilt = leds.glyph(["".join("X" if v else "." for v in row) for row in rows])
        self.assertEqual(rebuilt | leds.LED16, word)


class Meter(unittest.TestCase):
    def test_bounds(self):
        self.assertEqual(leds.meter(0), 0)
        self.assertEqual(leds.meter(16), 0xFFFF)
        self.assertEqual(leds.meter(-3), 0)
        self.assertEqual(leds.meter(99), 0xFFFF)

    def test_monotonic_fill(self):
        prev = 0
        for n in range(17):
            word = leds.meter(n)
            self.assertEqual(bin(word).count("1"), n)
            self.assertEqual(word & prev, prev)   # never turns an LED off
            prev = word

    def test_bottom_row_first_led16_last(self):
        self.assertEqual(leds.meter(3), leds.row_mask(4))
        self.assertEqual(leds.meter(15), 0x7FFF)
        self.assertEqual(leds.meter(16), 0xFFFF)
        for n in range(16):
            self.assertFalse(leds.meter(n) & leds.LED16, n)


if __name__ == "__main__":
    unittest.main()
