"""Turn the firmware's button *levels* into clean "just pressed" events.

The board reports "button is held right now" every 50 ms.  A game needs
"button was just pressed", otherwise one press would fire on every frame.
"""

import time

# Bit in the received word for button 1, 2, 3, 4 (in that order).
#
# The firmware sets bit 0 for GPIO4 ... bit 3 for GPIO7, and that is the
# order we use: button 1 = GPIO4 (top LED row), button 4 = GPIO7.  If
# tools/board_test.py lights the wrong row for a button, fix it here and
# nowhere else (e.g. [3, 2, 1, 0] mirrors it).
BUTTON_BITS = [0, 1, 2, 3]


def unpack(raw):
    """Raw word from the board -> 4-bit word where bit k-1 = button k."""
    out = 0
    for k, b in enumerate(BUTTON_BITS):
        if raw >> b & 1:
            out |= 1 << k
    return out


def pack(held):
    """Inverse of unpack: [b1, b2, b3, b4] bools -> raw word (used by FakeLink)."""
    raw = 0
    for k, b in enumerate(BUTTON_BITS):
        if held[k]:
            raw |= 1 << b
    return raw


class ButtonEvents:
    """Call poll(raw_word) once per frame; it returns the buttons pressed
    since the previous call as a list of numbers 1..4."""

    def __init__(self, lockout=0.03, clock=time.monotonic):
        self.lockout = lockout      # seconds; ignore re-presses faster than this
        self.clock = clock
        self.held = [False] * 4     # current level of each button
        self._prev = 0
        self._last_press = [-1.0] * 4

    def poll(self, raw):
        now = unpack(raw)
        rising = now & ~self._prev
        self._prev = now
        t = self.clock()
        pressed = []
        for k in range(4):
            self.held[k] = bool(now >> k & 1)
            if rising >> k & 1 and t - self._last_press[k] >= self.lockout:
                self._last_press[k] = t
                pressed.append(k + 1)
        return pressed

    def is_held(self, k):
        return self.held[k - 1]
