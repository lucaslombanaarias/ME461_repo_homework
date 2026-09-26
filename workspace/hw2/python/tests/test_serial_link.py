"""SerialLink against a pseudo-terminal (Linux/macOS only; skipped elsewhere)."""

import importlib.util
import os
import sys
import time
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

import serial_link  # noqa: E402

HAVE_PTY = hasattr(os, "openpty") and importlib.util.find_spec("serial") is not None
if HAVE_PTY:
    import pty


def wait_for(cond, timeout=2.0):
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        if cond():
            return True
        time.sleep(0.01)
    return cond()


@unittest.skipUnless(HAVE_PTY, "needs a pty and pyserial")
class Pty(unittest.TestCase):
    def setUp(self):
        self.master, slave = pty.openpty()
        os.set_blocking(self.master, False)
        self.link = serial_link.SerialLink(os.ttyname(slave))

    def tearDown(self):
        try:
            self.link.close()
        finally:
            os.close(self.master)

    def board_says(self, data):
        os.write(self.master, data)

    def python_sent(self, timeout=1.0):
        end = time.monotonic() + timeout
        out = b""
        while time.monotonic() < end and not out.endswith(b"\n"):
            try:
                out += os.read(self.master, 64)
            except BlockingIOError:
                time.sleep(0.01)
        return out

    def test_reads_button_words_and_skips_garbage(self):
        self.board_says(b"junk\r\n\r\n5\r\n")
        self.assertTrue(wait_for(lambda: self.link.button_word() == 5))
        self.assertEqual(self.link.rx_count, 1)
        self.board_says(b"8\r\n")
        self.assertTrue(wait_for(lambda: self.link.button_word() == 8))

    def test_led_words_are_text_lines(self):
        self.link.set_leds(0x0421)
        self.assertEqual(self.python_sent(), b"1057\r\n")
        self.link.set_leds(0xFFFF)
        self.assertEqual(self.python_sent(), b"65535\r\n")

    def test_unchanged_word_is_not_resent_immediately(self):
        self.link.set_leds(7)
        self.assertEqual(self.python_sent(), b"7\r\n")
        self.link.set_leds(7)
        self.assertEqual(self.python_sent(timeout=0.3), b"")

    def test_unchanged_word_is_refreshed_periodically(self):
        # so a board that resets mid-game gets its LEDs back
        self.link.set_leds(7)
        self.assertEqual(self.python_sent(), b"7\r\n")
        self.link._led_at -= serial_link.RESEND_SECONDS + 0.1
        self.link.set_leds(7)
        self.assertEqual(self.python_sent(), b"7\r\n")

    def test_short_press_between_polls_is_latched(self):
        self.board_says(b"0\r\n")
        self.assertTrue(wait_for(lambda: self.link.rx_count == 1))
        self.link.button_word()
        self.board_says(b"8\r\n0\r\n")          # pressed and released between two polls
        self.assertTrue(wait_for(lambda: self.link.rx_count == 3))
        self.assertEqual(self.link.button_word(), 8)   # seen once...
        self.assertEqual(self.link.button_word(), 0)   # ...then released

    def test_alive_tracks_incoming_lines(self):
        self.assertTrue(self.link.alive())              # grace period right after opening
        self.link.last_rx -= serial_link.STALE_SECONDS + 0.1
        self.assertFalse(self.link.alive())
        self.board_says(b"1\r\n")
        self.assertTrue(wait_for(lambda: self.link.alive()))

    def test_close_turns_leds_off(self):
        self.link.set_leds(0x00FF)
        self.python_sent()
        self.link.close()
        self.assertEqual(self.python_sent(), b"0\r\n")
        self.assertFalse(self.link.connected)


if __name__ == "__main__":
    unittest.main()
