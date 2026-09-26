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

## 2. Play

```
python main.py --port COM8
python main.py --fake                    # no board
python main.py --fake --start sync       # jump to a story node while writing
```

Controls: physical buttons 1–4 (keys 1–4 always work as a backup),
`F12` saves `screenshot_N.png` next to `main.py` (for Gradescope), `Esc` quits.

While RED is typing, any button skips to the full line. Then buttons 1–4 pick
the reply with that number. Nodes marked "press any button" continue on any
button. Until Simon Says is built, its node shows a stub: 1 = win, 2 = lose.

## Writing story

`data/story.json` is the whole script; `python story.py` validates it and
lists unreachable nodes. Node kinds and fields are documented at the top of
`story.py`. Rules of thumb: every dialogue node has exactly 4 choices (one per
button), text fits ~4 lines, labels ≤ ~48 characters, `mood` is one of the
glyph names in `leds.py` (`heart neutral happy angry sleepy surprised question x`).

## Layout

```
python/
  main.py          entry point; main loop; keyboard backup; screenshots
  engine.py        Scene base class + SceneManager (a stack)
  state.py         GameState: affection, flags, history
  story.py         story.json loader + validator (also a CLI)
  ui.py            fonts, panels, choice cards, sync meter, RED's portrait
  leds.py          3x5 grid + LED16: masks, glyphs, meter, heartbeat
  ledmirror.py     draws the grid in pygame
  buttons.py       button levels -> press events, BUTTON_BITS mapping
  serial_link.py   COM port (background reader thread) + FakeLink
  scenes/          title.py, dialogue.py (+ MinigameStub), ending.py
  data/            story.json
  tools/           board_test.py, playthrough.py (headless smoke test)
  tests/           SDL_VIDEODRIVER=dummy python -m unittest discover -s tests
```
