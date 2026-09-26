# Baud to Love — ME461 HW2

A dating sim where you date your RedBoard. The Python window is the chat;
the 16 LEDs on the board are RED's face, mood and affection meter; the 4
push-buttons pick your replies and play Simon Says. Design notes:
`../ARCHITECTURE.md`.

## Setup

```
pip install -r requirements.txt
```

Flash the unmodified `HW2code` project to the board and find its COM port
(Device Manager → Ports → XDS100 Class USB Serial Port; on a Mac `ls /dev/cu.*`).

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

| Key | Does |
|---|---|
| board buttons 1–4 | pick reply 1–4 / Simon rows 1–4 / any button to continue |
| keys `1`–`4` | same thing, as a backup if the board misbehaves |
| `P` or `F12` | save `screenshot_N.png` next to `main.py` (for Gradescope) |
| `M` | mute everything |
| `N` | music off/on (sound effects stay) |
| `B` | on the title screen: switch RED's look (guy / girl) |
| `Esc` | quit (LEDs are switched off and the port released) |

While RED is typing, any button skips to the full line. Then buttons 1–4 pick
the reply with that number. The status line under the title says whether the
board is talking (`board on COM8`), was never found (`no board on COM8 …`), or
opened but is silent (wrong port, or press RESET on the board).

### What the LEDs do

- Title: breathing bar, LED16 heartbeat.
- Dialogue: RED's mood as a 3×5 glyph (neutral / happy / heart / angry / `?` /
  `!` / `X` / sleepy). After a reply that changes affection the SYNC meter
  (0–16 LEDs) flashes for a second. LED16 beats once affection ≥ 12.
- Simon Says: button k ↔ LED row k−1 (3 LEDs). Bottom row + LED16 are the 4
  progress pips. Round clear = fill sweep; fail = blinking X.
- Endings: heart + heartbeat (good), blinking `?` (neutral), LEDs going out one
  by one (bad).

### The three minigames

- **Simon Says** (act 1): RED lights a row, then a longer pattern each round;
  press the matching buttons back. 3 seconds of silence or a wrong button ends
  the round. Win 5 rounds.
- **Reaction test** (act 2): the board goes dark, then a random row lights;
  press its button as fast as you can. Pressing early, the wrong row, or
  slower than 1.2 s is a miss. 5 rounds, at most one miss.
- **Rally** (act 2): one-LED pong. The ball drops from RED's row to yours,
  drifting sideways; buttons 1/2/3 put your paddle in the left/middle/right
  column of the bottom row, 4 serves. Return 8 balls before missing 3.

Winning gives +4 / +3 / +3 sync, losing −2 and a colder branch. Affection
decides the ending: ≥ 13 *Committed*, ≥ 4 *Pending*, otherwise *Watchdog
Timeout*. The story is 33 nodes over two acts with three endings.

### Sound

Everything is synthesized at startup (no files needed) and plays on the
laptop; the board's buzzer is not reachable through the HW2 firmware. To
replace a sound, drop `data/assets/sfx/<name>.wav` or
`data/assets/music/<track>.ogg` (names in `audio.py`).

### RED's character

The board photo (`data/assets/board.png`) is the head on an anime-style
body sprite (`data/assets/body_guy.png`, `body_girl.png`; the sprite's own
head is blank and the board covers it). Pick a look on the title screen with
`B`, or start with `--look guy` / `--look girl`. Without a sprite file a
simple drawn body is used. The expression is drawn over the board; if the
eyes/mouth land in the wrong place on a new photo, adjust
`data/assets/board_face.json`:

```json
{"eye_l": [0.40, 0.44], "eye_r": [0.60, 0.44], "mouth": [0.50, 0.66], "scale": 0.85}
```

(fractions of the head width/height). Without a photo a drawn PCB is used as
the head.

## Writing story

`data/story.json` is the whole script; `python story.py` validates it and
lists unreachable nodes. Node kinds and fields are documented at the top of
`story.py`. Rules of thumb: every dialogue node has exactly 4 choices (one per
button), text fits 4 lines, labels ≤ 2 lines, `mood` is a glyph name from
`leds.py`. Endings can be gated: `"min_affection": 11, "else": "end_neutral"`.
`tests/test_fit.py` measures every string with the real fonts.

## Demo checklist (TA)

1. `python tools/board_test.py --port COMx`: buttons light rows, glyphs read right.
2. `python main.py --port COMx`: title → a few replies (LED mood changes, SYNC
   flash) → "Bring it." → Simon Says on the LEDs → ending.
3. Press `P` on the dialogue screen for the Gradescope screenshot.

## Layout

```
python/
  main.py          entry point; main loop; keyboard backup; screenshots; status
  engine.py        Scene base class + SceneManager (a stack)
  state.py         GameState: affection, flags, history
  story.py         story.json loader + validator (also a CLI)
  ui.py            fonts, panels, choice cards, sync meter
  portrait.py      RED's face: board photo + expression overlay, drawn fallback
  audio.py         synthesized SFX and music loops
  leds.py          3x5 grid + LED16: masks, glyphs, meter, heartbeat
  ledmirror.py     draws the grid in pygame
  buttons.py       button levels -> press events, BUTTON_BITS mapping
  serial_link.py   COM port (background reader thread) + FakeLink
  scenes/          title.py, dialogue.py (+ MinigameStub), simon.py, reaction.py, pong.py, ending.py
  data/            story.json (+ optional assets/)
  tools/           board_test.py, playthrough.py (headless smoke test)
  tests/           SDL_VIDEODRIVER=dummy python -m unittest discover -s tests
```
