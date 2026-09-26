"""LED grid helpers for the ME461 RedBoard.

The 16 LEDs form a 3-column x 5-row grid plus LED16 hanging off the end of
the bottom row (board held with the buzzer above the LED block):

    col:      0      1      2
    row 0   LED1   LED6   LED11
    row 1   LED2   LED7   LED12
    row 2   LED3   LED8   LED13
    row 3   LED4   LED9   LED14
    row 4   LED5   LED10  LED15   LED16

Everything here is pure Python and returns 16-bit words where bit n-1 = LED n,
which is exactly what the firmware expects (see HW2code.c).
"""

COLS = 3
ROWS = 5
ALL = 0xFFFF
LED16 = 1 << 15


def bit(col, row):
    """Bit index of the LED at (col, row).  LED number is 5*col + row + 1."""
    if not (0 <= col < COLS and 0 <= row < ROWS):
        raise ValueError(f"({col}, {row}) is off the LED grid")
    return 5 * col + row


def mask(col, row):
    return 1 << bit(col, row)


def row_mask(row):
    """The 3 LEDs in one row (LED16 is not part of any row)."""
    word = 0
    for c in range(COLS):
        word |= mask(c, row)
    return word


def col_mask(col):
    word = 0
    for r in range(ROWS):
        word |= mask(col, r)
    return word


def blend(*words):
    out = 0
    for w in words:
        out |= w
    return out & ALL


def glyph(rows):
    """Build a word from 5 strings of 3 characters.  'X' or '#' = LED on.

    glyph(["X.X",
           "XXX",
           "XXX",
           ".X.",
           "..."])  -> heart
    """
    if len(rows) != ROWS or any(len(r) != COLS for r in rows):
        raise ValueError("a glyph needs exactly 5 rows of 3 characters")
    word = 0
    for r, line in enumerate(rows):
        for c, ch in enumerate(line):
            if ch in "X#":
                word |= mask(c, r)
    return word


# Fill order for meter(): bottom row first, then row by row upwards, and
# LED16 last so it stays free for the heartbeat until the meter is full.
METER_ORDER = [mask(0, 4), mask(1, 4), mask(2, 4)] + [
    mask(c, r) for r in range(ROWS - 2, -1, -1) for c in range(COLS)
] + [LED16]
assert len(METER_ORDER) == 16


def meter(n):
    """Bar-graph word for a value 0..16 (clamped)."""
    n = max(0, min(16, int(n)))
    word = 0
    for m in METER_ORDER[:n]:
        word |= m
    return word


def heartbeat(t, period=1.0):
    """LED16 as a lub-dub heartbeat: on for two short pulses each period."""
    phase = t % period
    if phase < 0.12 or 0.24 < phase < 0.36:
        return LED16
    return 0


def to_grid(word):
    """Split a word into (rows, led16) for drawing.

    rows[r][c] is True when the LED at (c, r) is on; led16 is the extra LED.
    """
    rows = [[bool(word >> bit(c, r) & 1) for c in range(COLS)] for r in range(ROWS)]
    return rows, bool(word & LED16)


def led_numbers(word):
    """Sorted list of LED numbers (1..16) that are on.  Handy for debugging."""
    return [n for n in range(1, 17) if word >> (n - 1) & 1]


# 3x5 pixel glyphs.  RED's moods plus a digit font.
GLYPHS = {
    "heart": glyph(["X.X",
                    "XXX",
                    "XXX",
                    ".X.",
                    "..."]),
    "neutral": glyph(["...",
                      "X.X",
                      "...",
                      "XXX",
                      "..."]),
    "happy": glyph(["...",
                    "X.X",
                    "...",
                    "X.X",
                    ".X."]),
    "angry": glyph(["...",
                    "X.X",
                    "...",
                    ".X.",
                    "X.X"]),
    "sleepy": glyph(["...",
                     "XXX",
                     "...",
                     ".X.",
                     "..."]),
    "surprised": glyph([".X.",
                        ".X.",
                        ".X.",
                        "...",
                        ".X."]),
    "question": glyph(["XXX",
                       "..X",
                       ".XX",
                       "...",
                       ".X."]),
    "x": glyph(["X.X",
                "X.X",
                ".X.",
                "X.X",
                "X.X"]),
    "0": glyph(["XXX", "X.X", "X.X", "X.X", "XXX"]),
    "1": glyph([".X.", "XX.", ".X.", ".X.", "XXX"]),
    "2": glyph(["XXX", "..X", "XXX", "X..", "XXX"]),
    "3": glyph(["XXX", "..X", "XXX", "..X", "XXX"]),
    "4": glyph(["X.X", "X.X", "XXX", "..X", "..X"]),
    "5": glyph(["XXX", "X..", "XXX", "..X", "XXX"]),
    "6": glyph(["XXX", "X..", "XXX", "X.X", "XXX"]),
    "7": glyph(["XXX", "..X", "..X", "..X", "..X"]),
    "8": glyph(["XXX", "X.X", "XXX", "X.X", "XXX"]),
    "9": glyph(["XXX", "X.X", "XXX", "..X", "XXX"]),
}
