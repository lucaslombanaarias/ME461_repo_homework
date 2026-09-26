"""Simon Says on the LED grid.

RED lights one of the four rows (row k-1 belongs to button k); the player
repeats the growing pattern with the buttons.  The bottom row plus LED16 are
four progress pips (the fourth lights for the final round).  Reaching
`rounds` (from the story node) wins.

Phases:  intro -> show -> input -> (round_ok -> show ... | fail)
Every round's show phase starts with a dark lead-in so the player has time
to look at the board.  The scene pops itself with
{"won": bool, "rounds": completed}.
"""

import random

import leds
import ui
from audio import audio
from engine import Scene

ON_START, ON_MIN, ON_STEP = 0.55, 0.25, 0.05   # seconds a row stays lit while showing
GAP = 0.16                                     # dark gap between shown steps
LEAD_IN = 0.7                                  # dark pause before the first step of a round
INPUT_TIMEOUT = 3.0                            # seconds of silence = fail
PRESS_FLASH = 0.18                             # how long a pressed row echoes
ROUND_OK_TIME = 0.9
FAIL_TIME = 1.5
INTRO_LOCK = 0.3                               # ignore the press that opened the scene

# Kept left of ui.MIRROR_RECT (x >= 766) and below its label (y < 280).
INTRO_RECT = (40, 130, 700, 230)
PAD_RECTS = [(40, 290, 165, 100), (217, 290, 165, 100), (394, 290, 165, 100), (571, 290, 165, 100)]
PIPS = [leds.mask(0, 4), leds.mask(1, 4), leds.mask(2, 4), leds.LED16]


class SimonScene(Scene):
    def __init__(self, node, state, rng=None):
        self.node = node
        self.target = max(1, int(node.get("rounds", 5)))
        self.rng = rng or random.Random()
        self.t = 0.0
        self.phase = "intro"
        self.phase_t = 0.0
        self.seq = []
        self.round = 0          # round being played (1-based)
        self.completed = 0      # rounds finished
        self.step = 0           # show: step being shown (-1 = lead-in) / input: step expected
        self.step_t = 0.0
        self.lit = 0            # row (1..4) currently lit, 0 = none
        self.press_until = 0.0
        self.last_press_t = 0.0
        self.fail_reason = ""   # "wrong" | "timeout"
        self.result = None

    # -- helpers --------------------------------------------------------

    def enter(self, state):
        self.state = state
        audio.music("minigame")

    def _set_phase(self, phase):
        self.phase, self.phase_t = phase, self.t

    def on_seconds(self):
        return max(ON_MIN, ON_START - ON_STEP * (self.round - 1))

    def _start_round(self):
        self.round += 1
        self.seq.append(self.rng.randint(1, 4))
        self.step = -1                 # lead-in: board dark until the first step
        self.lit = 0
        self.step_t = self.t
        self._set_phase("show")

    def _show_step(self):
        self.lit = self.seq[self.step]
        self.step_t = self.t
        audio.play(f"row{self.lit}")

    def _fail(self, reason="wrong"):
        self.fail_reason = reason
        self._set_phase("fail")
        self.lit = 0
        audio.play("fail")

    def _pop(self, won):
        self.result = {"won": won, "rounds": self.completed}
        self.manager.pop(self.result)

    # -- input ----------------------------------------------------------

    def on_button(self, k):
        if self.phase == "intro":
            if self.t > INTRO_LOCK:
                audio.play("start")
                self._start_round()
        elif self.phase == "input":
            self.last_press_t = self.t
            self.lit = k
            self.press_until = self.t + PRESS_FLASH
            audio.play(f"row{k}")
            if k != self.seq[self.step]:
                self._fail("wrong")
                return
            self.step += 1
            if self.step == len(self.seq):
                self.completed = self.round
                self._set_phase("round_ok")
                audio.play("win" if self.completed >= self.target else "round_ok")
        # show / round_ok / fail: presses are ignored

    # -- per frame ------------------------------------------------------

    def update(self, dt):
        self.t += dt
        if self.phase == "show":
            elapsed = self.t - self.step_t
            if self.step < 0:
                if elapsed >= LEAD_IN:
                    self.step = 0
                    self._show_step()
                return
            if self.lit and elapsed >= self.on_seconds():
                self.lit = 0
            if elapsed >= self.on_seconds() + GAP:
                self.step += 1
                if self.step < len(self.seq):
                    self._show_step()
                else:
                    self.step = 0
                    self.last_press_t = self.t
                    self._set_phase("input")
        elif self.phase == "input":
            if self.t >= self.press_until:
                self.lit = 0
            if self.t - self.last_press_t > INPUT_TIMEOUT:
                self._fail("timeout")
        elif self.phase == "round_ok":
            if self.t - self.phase_t >= ROUND_OK_TIME:
                if self.completed >= self.target:
                    self._pop(True)
                else:
                    self._start_round()
        elif self.phase == "fail":
            if self.t - self.phase_t >= FAIL_TIME:
                self._pop(False)

    def pips(self):
        # Ceiling division: every cleared round lights at least one more pip,
        # and the fourth (LED16) means "final round".
        n = min(4, -(-self.completed * 4 // self.target))
        word = 0
        for m in PIPS[:n]:
            word |= m
        return word

    def led_frame(self):
        if self.phase == "intro":
            return leds.GLYPHS["question"] if int(self.t * 2) % 2 == 0 else 0
        if self.phase in ("show", "input"):
            return leds.blend(leds.row_mask(self.lit - 1) if self.lit else 0, self.pips())
        if self.phase == "round_ok":
            progress = min(1.0, (self.t - self.phase_t) / ROUND_OK_TIME)
            return leds.meter(int(progress * 16))
        blink = int((self.t - self.phase_t) * 4) % 2 == 0
        return leds.GLYPHS["x"] if blink else 0

    def draw(self, screen):
        ui.draw_background(screen)
        ui.draw_header(screen, "Baud to Love", "minigame: simon says")
        if self.phase == "intro":
            x, y0, w, h = INTRO_RECT
            ui.draw_panel(screen, INTRO_RECT)
            y = y0 + 20 + ui.draw_text(screen, self.node.get("intro", ""), ui.font(22), ui.TEXT,
                                       x + 24, y0 + 20, width=w - 48, max_lines=3)
            rules = (f"RED lights a row of LEDs on the board. Press the button with the same number.\n"
                     f"Each round adds one step; you have {INPUT_TIMEOUT:.0f} s per press. "
                     f"Survive {self.target} rounds to win.")
            ui.draw_text(screen, rules, ui.font(18), ui.DIM, x + 24, y + 10, width=w - 48, max_lines=3)
            ui.draw_hint(screen, "press any button when ready", x + w // 2, y0 + h + 30, self.t)
            return

        if self.phase == "show":
            headline, sub = f"Round {self.round} of {self.target}", "watch the board..."
        elif self.phase == "input":
            remaining = max(0.0, INPUT_TIMEOUT - (self.t - self.last_press_t))
            headline = f"Round {self.round} of {self.target}"
            sub = f"your turn  ({self.step}/{len(self.seq)})   {remaining:.1f} s"
        elif self.phase == "round_ok":
            headline, sub = ("You win!" if self.completed >= self.target else f"Round {self.round} clear"), ""
        else:
            headline = "Too slow." if self.fail_reason == "timeout" else "Wrong bit."
            sub = f"{self.completed} round{'s' if self.completed != 1 else ''} completed"
        img = ui.font(40).render(headline, True, ui.ACCENT if self.phase != "fail" else ui.DIM)
        screen.blit(img, img.get_rect(center=(ui.W // 2, 120)))
        if sub:
            img = ui.font(20, mono=True).render(sub, True, ui.TEXT)
            screen.blit(img, img.get_rect(center=(ui.W // 2, 170)))

        held = self.manager.held if self.manager else [False] * 4
        for i, rect in enumerate(PAD_RECTS):
            lit = self.lit == i + 1
            ui.draw_choice_card(screen, rect, i + 1, f"row {i + 1}", held=lit or held[i])
        pips = f"progress: {self.completed}/{self.target}"
        img = ui.font(16, mono=True).render(pips, True, ui.DIM)
        screen.blit(img, img.get_rect(center=(ui.W // 2, 430)))
        ui.draw_hint(screen, "buttons 1-4 = rows top to bottom on the board", ui.W // 2, 540)
