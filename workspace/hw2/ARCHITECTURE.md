# HW2 — "Baud to Love": date your RedBoard

Design doc. ✅ = decided, ❓ = open.

## 1. Concept

It's 2 a.m. in the lab. You're trying to finish HW2 and your RedBoard starts
talking to you over the serial port. **The RedBoard is the character.** The
Python window is the "chat" (portrait, dialogue text, four replies). The 16
LEDs on the physical board are literally the board's *face and mood*, so the
hardware is the character, not a peripheral.

The 4 push-buttons pick reply A/B/C/D. At key moments the board tests you with
a minigame (Simon Says: "if you can't follow 4 bits, how will you follow my
heart?"). Win/lose changes affection and routes you to a warmer or colder
branch. Three endings.

Requirement check (HW2 PDF):

| Requirement | How it is met |
|---|---|
| ≥15 LEDs meaningfully used | 16/16: mood glyphs (3×5 pixel face), affection meter, Simon Says patterns, ending animations |
| All 4 push-buttons | A/B/C/D in dialogue; the 4 Simon inputs; "any button" on title/ending |
| Functional Python UI | pygame window: portrait, name, text box, 4 reply cards, live LED mirror |
| Beyond on/off toggles | LEDs are always a display driven by game state |

## 2. Hardware facts (verified from `HW2code.c`, `HW2.py`, and the Eagle files)

### Serial protocol (unchangeable)

- Port: XDS100 USB serial, **115200 baud**, text lines.
- Python → board: decimal integer + `\r\n`, e.g. `b"5\r\n"`. Board parses it
  with `sscanf("%d")` when it sees `\n`. Bit `n-1` = LED `n`, 1 = on.
- Board → Python: `"%d\r\n"` of the button word, sent **every 50 ms**
  (CPU timer2 at 5 ms × 10). Only the low 4 bits matter. A button reads 1
  while *held* (active-low GPIO with pull-up, inverted on the board).
- Consequence: button resolution is 50 ms; any tap shorter than that can be
  missed. Fine for dialogue and Simon Says.

### Physical LED grid (from `ME461_F28379D.brd` placements)

3 columns × 5 rows, plus LED16 stuck on the end of the bottom row. Shown with
the board oriented so the buzzer is above the LED block:

```
col:      0      1      2
row 0   LED1   LED6   LED11
row 1   LED2   LED7   LED12
row 2   LED3   LED8   LED13
row 3   LED4   LED9   LED14
row 4   LED5   LED10  LED15   LED16
```

(Turn the board 90° and you get the 5-wide × 3-tall view other people use.
Same LEDs; only the constants in `leds.py` care.)

Bit math: LED at `(col, row)` is `LED(5*col + row + 1)` → **bit `5*col + row`**.
LED16 is bit 15.

| Mask | Value | LEDs |
|---|---|---|
| column 0 | `0x001F` | 1–5 |
| column 1 | `0x03E0` | 6–10 |
| column 2 | `0x7C00` | 11–15 |
| row r (r = 0..4) | `(1<<r) \| (1<<(5+r)) \| (1<<(10+r))` | e.g. row 0 = `0x0421` |
| row 4 + LED16 | `0xC210` | 5, 10, 15, 16 |
| everything | `0xFFFF` | |

GPIO per LED (for reference only; the C code owns this): LED1–6 → GPIO
22, 94, 95, 97, 111, 130 (IC1); LED7–12 → 131, 25, 26, 27, 60, 61 (IC2);
LED13–16 → 157–160 (IC3).

### Push-buttons

| Bit in received word | GPIO |
|---|---|
| 0 (`0x1`) | GPIO4 |
| 1 (`0x2`) | GPIO5 |
| 2 (`0x4`) | GPIO6 |
| 3 (`0x8`) | GPIO7 |

❓ Which physical button is "1" depends on how yours are wired. Default
assumption (from your table): **button 1 = GPIO7 = bit 3**, …, button 4 =
GPIO4 = bit 0, i.e. reversed. `buttons.py` has one `BUTTON_BITS` list to
flip if the milestone-1 test shows otherwise.

### Buzzer

✅ Not usable from Python. The HW2 firmware includes `song.h` but never
configures a PWM for the buzzer, and the protocol only carries LED bits. All
music and SFX play from the laptop via `pygame.mixer`. Mention this at the
pitch so the TA isn't expecting the buzzer.

## 3. Software architecture

```
workspace/hw2/python/
├── main.py            entry: parse args (--port COM8 | --fake | --start node), window, main loop
├── serial_link.py     pyserial in a background thread; the only place that touches the port
├── buttons.py         50 ms level samples → clean "pressed" edge events
├── leds.py            grid constants, glyphs, meter, heartbeat → 16-bit word
├── ledmirror.py       draws the LED grid in the window
├── engine.py          Scene base class + SceneManager (a stack)
├── state.py           GameState: affection, flags, last minigame result, history
├── story.py           story.json loader + validator (python story.py = lint the story)
├── ui.py              fonts, panels, choice cards, sync meter, RED's portrait
├── audio.py           (milestone 3) music + SFX, tones synthesized at startup
├── scenes/
│   ├── title.py
│   ├── dialogue.py    visual-novel scene driven by story.json (+ MinigameStub)
│   ├── simon.py       Simon Says (act 1)
│   ├── reaction.py    reaction test (act 2)
│   ├── pong.py        one-LED rally (act 2)
│   └── ending.py
├── data/
│   ├── story.json
│   └── assets/        (milestone 5) portrait photo + overlays, music
├── tools/             board_test.py, playthrough.py
├── tests/             unit + headless scene tests
└── README.md          how to run, port setup, controls
```

### 3.1 Main loop (`main.py`), 30 Hz

```
serial = SerialLink(port) or FakeLink()
scenes = SceneManager(TitleScene())
loop:
    for lane in buttons.poll(serial.button_word()):   # 1..4, rising edges
        scenes.current.on_button(lane)
    scenes.current.update(dt)                          # may push/pop scenes
    scenes.current.draw(screen)                        # pygame UI + LED mirror
    serial.set_leds(scenes.current.led_frame())        # one 16-bit write
```

One reader, one writer. Scenes never see the serial port.

### 3.2 `serial_link.py`

- `SerialLink(port, baud=115200)`: daemon thread does `readline()` → keeps
  the latest button word under a lock. `set_leds(word)` writes
  `f"{word}\r\n".encode("ascii")` **only when the word changed** (the board
  parses every line in its main loop, so spamming is pointless but harmless).
- `FakeLink`: same interface, no hardware. Keyboard keys 1–4 act as the
  buttons; the LED mirror on screen shows the frame. Everything is
  developed and tested in this mode first, then the real link is swapped in.

### 3.3 `buttons.py` — levels → edges

The board says "held right now"; the game needs "just pressed", otherwise one
press would fire every frame.

```
now    = remap(word)           # apply BUTTON_BITS so index 0 = button 1
rising = now & ~prev
prev   = now
return [k+1 for k in range(4) if rising >> k & 1]
```

Because the board already samples at 50 ms, no extra debounce is needed; a
30 ms lockout per button is kept anyway for safety.

### 3.4 `leds.py` — the grid API

```python
def bit(col, row) -> int            # 5*col + row
def glyph(rows: list[str]) -> int   # ["X.X","XXX","XXX",".X.","..."] → word
def meter(n: int) -> int            # 0..16, fills bottom row → top, LED16 last
def blend(*words) -> int            # OR
GLYPHS = {"heart": ..., "neutral": ..., "angry": ..., "surprised": ..., "sleepy": ...,
          "0".."9": 3×5 digit font}
```

The 3×5 grid is exactly the classic 3×5 pixel font, so digits, hearts, `!`,
`?`, `X` all render cleanly. LED16 is used as a separate "blush / heartbeat"
pixel that pulses when affection is high.

### 3.5 Scene interface (`engine.py`)

```python
class Scene:
    def enter(self, state): ...
    def on_button(self, k): ...      # k = 1..4
    def update(self, dt): ...        # animations, timers; may return transition
    def draw(self, screen): ...
    def led_frame(self) -> int: ...  # 16-bit word for this frame
```

`SceneManager` is a stack. `DialogueScene` pushes `SimonScene`; when it
finishes it pops with `{"won": bool, "rounds": int}` and the dialogue reads
that to pick the next node. This is what "buttons remapped per context"
means in code: the active scene alone decides what a press does.

### 3.6 `state.py`

```python
@dataclass
class GameState:
    affection: int = 6            # 0..16 → LED meter
    flags: set[str] = field(default_factory=set)
    last_result: dict | None = None
```

Affection deltas are clamped to 0..16.

### 3.7 `data/story.json`

```json
{
  "start": "boot",
  "nodes": {
    "boot": {
      "speaker": "RED", "face": "neutral", "mood": "neutral",
      "text": "…you're still here? It's 2 AM. Your HW2 isn't going to write itself.\nOh. Wait. That's what I'm for.",
      "choices": [
        {"label": "Do you… talk?",            "next": "talk1", "affection": +1},
        {"label": "Just send me the buttons.", "next": "cold1", "affection": -1},
        {"label": "You're kind of cute for a PCB.", "next": "flirt1", "affection": +2},
        {"label": "(unplug USB)",             "next": "end_disconnect"}
      ]
    },
    "test1": {
      "minigame": "simon", "rounds": 5,
      "intro": "Watch my LEDs. Repeat after me. If you can't follow 4 bits, how will you follow my heart?",
      "on_win":  {"next": "test1_win",  "affection": +3},
      "on_lose": {"next": "test1_lose", "affection": -2}
    },
    "end_good": {"ending": "good", "title": "Committed", "text": "…"}
  }
}
```

Rules:
- Dialogue nodes have **exactly 4 choices** so every button always does
  something. `mood` picks the LED glyph shown while the node is on screen;
  `face` picks the portrait (defaults to the mood).
- A node with `"next"` instead of `"choices"` is a *continue* node: any
  button advances (used for narration beats).
- Minigame nodes push the minigame scene, then branch on win/lose. ✅ Losing
  never dead-ends: it routes to a colder branch and costs affection. Until
  a minigame is built, `MinigameStub` stands in (button 1 = win, 2 = lose)
  so the whole story is playable.
- Optional `"requires": "flag"` on a choice greys it out when unmet;
  `"sets": ["flag"]` sets flags (a `requires` nothing sets is a validation error).
- Endings can be **affection-gated**: `"min_affection": 11, "else": "end_neutral"`.
  Shipped thresholds: good ≥ 11, neutral ≥ 4, else bad. Start is 6, max 16.
- `story.py` validates all of this at load time (duplicate ids, dangling
  links, BOMs, gate loops...) and names the broken node.

### 3.8 LED usage per scene

| Scene | LEDs |
|---|---|
| Title | slow "breathing" meter, LED16 heartbeat |
| Dialogue | **RED's mood glyph** for the current node (heart, neutral, happy, angry, `?`, `!`, `X`, sleepy). After a choice with an affection delta: 1 s flash of the **affection meter** (0–16, bottom row up, LED16 last), then back to the glyph. Affection ≥ 12 → LED16 heartbeat. If the next node would leave the dialogue (ending/minigame) the transition waits for the flash. |
| Simon Says | button k ↔ **row k−1** (3 LEDs each, rows 0–3). Row 4 + LED16 = 4 progress pips. Round clear: meter sweep; failure: blinking `X`. |
| Reaction test | dark, then a random row lights; hit pips on row 4 + LED16; blinking `X` on a miss |
| Rally | ball = one LED walking down the grid with sideways drift; paddle = one LED in row 4 chosen by buttons 1–3; LED16 blinks on a return |
| Ending | good: heart + LED16 heartbeat; neutral: blinking `?`; bad: LEDs go out one by one over 4 s |

### 3.9 Simon Says (`scenes/simon.py`)

`SHOW → INPUT → (ROUND_OK | FAIL)`, sequence of rows 1–4.

- Round r shows `r` steps: light the row for `on_ms` (starts 500 ms, shrinks
  to 250 ms), gap 150 ms, play that row's tone (4 pitches, like real Simon).
- INPUT: compare each press with `seq[idx]`; mismatch or 3 s of silence →
  FAIL. All matched → ROUND_OK, next round.
- Win = complete `rounds` (from story.json). Result `{"won", "rounds"}`;
  bonus affection can scale with rounds reached even on a loss.

### 3.10 Audio (`audio.py`)

- Music: one looping track per scene type (title, dialogue, minigame, ending).
  Free chiptune loops or short synthesized ones; also fine to ship without
  music and keep only SFX if time is short.
- SFX: select, affection up, affection down, 4 Simon tones, win, fail.
  Tones are generated with numpy at startup (square waves, e.g. 262/330/392/523 Hz).

### 3.11 UI (pygame, 960×600)

```
┌──────────────────────────────────────────────────────────┐
│ lab background (dim)                     Sync ♥♥♥♥♥♥░░░░ │
│                    ┌────────────┐                        │
│                    │ RED's face │  (portrait: PCB with   │
│                    │  (image)   │   expression overlay)  │
│                    └────────────┘                        │
│ ┌──────────────────────────────────────────────────────┐ │
│ │ RED                                                  │ │
│ │ "…you're still here? It's 2 AM."                     │ │
│ └──────────────────────────────────────────────────────┘ │
│ [1] Do you… talk?   [2] Just the buttons.                │
│ [3] Cute for a PCB. [4] (unplug USB)                     │
│                                       LED mirror ▪▪▪ ▪   │
└──────────────────────────────────────────────────────────┘
```

The LED mirror (drawn from the same `led_frame()` word) is the Gradescope
screenshot proof and the debug view in `--fake` mode. Reply cards light up
when their physical button is pressed.

## 4. Build order

1. ✅ `serial_link.py`, `buttons.py`, `leds.py`, `FakeLink`, plus
   `tools/board_test.py`: press button k → row k lights, shows raw words.
   **First board test: confirms button order and LED orientation.**
2. ✅ `engine.py`, `TitleScene`, `DialogueScene`, `EndingScene`, story
   loader/validator, 15-node story, mood glyphs + meter flash on LEDs.
3. ✅ SFX + music (`audio.py`, synthesized, laptop speakers).
4. ✅ `SimonScene`, registered in `main.MINIGAMES`.
5. ✅ Story rewritten (judge panel), affection-gated endings, photo portrait
   support (`portrait.py`, drop `data/assets/board.png`).
6. ✅ Robustness pass from the adversarial review (see §7).

## 7. Review findings applied

An automated multi-lens review (correctness, pygame/runtime, hardware
protocol, demo/UX, tests) with per-finding adversarial verification found 19
real issues; all are fixed and covered by tests:

- 4-line text overflowed the dialogue box → layout re-cut, `max_lines` guard,
  `tests/test_fit.py` measures every story string with the real fonts.
- Ending dismissed with no restart callback crashed → `EndingScene` quits.
- Meter contained LED16 so the heartbeat was invisible → LED16 is last.
- Affection flash lost on the last choice before an ending/minigame →
  transition waits for the flash.
- Missing/invalid/BOM story file gave a traceback → one-line error; `--start`
  validated; duplicate node ids and unset `requires` flags rejected.
- Screenshot only on F12 (a media key on Macs) → `P` too, with a toast.
- Long COM error status clipped → short status, full error on the console.
- A press shorter than one frame could be dropped → reader latches levels
  between polls.
- LED word cached forever → re-sent every 0.5 s so a board reset recovers.
- "board on COMx" shown for a silent port → `alive()` + on-screen warning.
- Ctrl-C skipped `link.close()` → try/finally; LEDs off, port released.
- Stub/Simon panels under the LED mirror → `ui.MIRROR_RECT` reserved, checked
  by a test.
- Affection never chose the ending → gated endings.

A second pass on the finished game found 14 more (all fixed): frame time is
clamped to 100 ms so a window drag can't time out Simon; each Simon round
starts with a dark lead-in; progress pips light one per round (LED16 = final
round); a timeout says "Too slow." with a countdown; keyboard taps inside one
frame are latched like board presses; music tracks are built before the
window opens; the validator rejects unknown keys, wrong types and a choice
that satisfies its own `requires`; story data: both flirt routes set
`flirted`, a Simon win gives +4 so a winner can't reach the bad ending, the
"next lab" replies go to an ungated *Pending*, and the LED-16 lines now match
what the LEDs do (`"heartbeat": true` on `win1`/`sync`).

## 5. Decisions

- ✅ pygame for UI + audio
- ✅ Three minigames: Simon Says, reaction test, rally (one-LED pong)
- ✅ Character: the RedBoard itself ("RED"); one date, ~12–15 nodes, 3 endings
- ✅ Losing a minigame branches to a colder path, never a dead end
- ✅ LEDs treated as a 3×5 grid + LED16
- ✅ Audio from the laptop, not the buzzer
- ✅ RED's voice: dry, sarcastic tsundere; jealous of the ESP32
- ✅ Title: "Baud to Love"
- ✅ Portrait: photo of the real board with expression overlays (no body)

## 6. Open questions

- ❓ Physical button order: verify with `tools/board_test.py` (one list,
  `buttons.BUTTON_BITS`, to flip)
- ❓ Photo of the board for the portraits: drop it at
  `python/data/assets/board.png`; the drawn PCB is used until then
