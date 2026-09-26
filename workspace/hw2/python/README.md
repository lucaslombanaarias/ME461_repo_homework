# Baud to Love — ME461 HW2

A dating sim where you date your RedBoard. The Python window is the chat;
the 16 LEDs on the board are RED's face and mood; the 4 push-buttons pick
your replies and play the minigames. Design notes: `../ARCHITECTURE.md`.

## Setup

```
pip install -r requirements.txt
```

Flash the unmodified `HW2code` project to the board, find its COM port
(Device Manager → Ports → XDS100 Class USB Serial Port, or `ls /dev/cu.*`).

## 1. Test the board first

```
python tools/board_test.py --port COM8
python tools/board_test.py --fake        # no board: keys 1-4 are the buttons
```

Hold button k → row k−1 of the grid lights on the board and in the window, and
the counter for button k goes up by one per press. If the wrong row lights,
edit `BUTTON_BITS` in `buttons.py`. Press `G` to cycle glyphs and hold the
board so they read correctly (buzzer above the LED block).

## Layout

```
python/
  serial_link.py   COM port (background reader thread) + FakeLink
  buttons.py       button levels -> press events, BUTTON_BITS mapping
  leds.py          3x5 grid + LED16: masks, glyphs, meter
  ledmirror.py     draws the grid in pygame
  tools/           board_test.py
  tests/           python -m unittest discover tests
```
