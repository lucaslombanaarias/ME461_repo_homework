"""Reaction test on the LED grid.

The board goes dark, waits a random moment, then lights one row; press the
button with the same number as fast as you can.  Pressing early or the wrong
button, or waiting longer than LIMIT, is a miss.  `rounds` tries (from the
story node); win with at most one miss.

Phases:  intro -> wait -> lit -> shown (result flash) -> wait ... -> done
Bottom row + LED16 are hit pips.  Pops with
{"won": bool, "rounds": hits, "best": seconds, "avg": seconds}.
"""

import random

import leds
import ui
from audio import audio
from engine import Scene

WAIT_MIN, WAIT_MAX = 1.0, 3.0      # dark time before a row lights
LIMIT = 1.2                        # seconds to react before it counts as a miss
SHOW_TIME = 1.0                    # how long the result of a round is shown
INTRO_LOCK = 0.3
DONE_TIME = 1.5

PIPS = [leds.mask(0, 4), leds.mask(1, 4), leds.mask(2, 4), leds.LED16]


class ReactionScene(Scene):
    def __init__(self, node, state, rng=None):
        self.node = node
        self.rounds = max(1, int(node.get("rounds", 5)))
        self.rng = rng or random.Random()
        self.t = 0.0
        self.phase = "intro"
        self.phase_t = 0.0
        self.round = 0
        self.row = 0                  # row lit this round (1..4)
        self.wait = 0.0
        self.times = []               # reaction time of each hit
        self.hits = 0
        self.misses = 0
        self.last = ""                # "hit" | "early" | "wrong" | "slow"
        self.last_time = 0.0
        self.result = None

    def enter(self, state):
        self.state = state
        audio.music("minigame")

    def _set_phase(self, phase):
        self.phase, self.phase_t = phase, self.t

    def _next_round(self):
        if self.round >= self.rounds:
            self._set_phase("done")
            won = self.won()
            audio.play("win" if won else "fail")
            return
        self.round += 1
        self.wait = self.rng.uniform(WAIT_MIN, WAIT_MAX)
        self.row = self.rng.randint(1, 4)
        self._set_phase("wait")

    def _finish_round(self, outcome, seconds=None):
        self.last = outcome
        if outcome == "hit":
            self.hits += 1
            self.times.append(seconds)
            self.last_time = seconds
            audio.play("round_ok")
        else:
            self.misses += 1
            audio.play("nope" if outcome == "early" else "fail")
        self._set_phase("shown")

    def won(self):
        return self.misses <= 1 and self.hits >= self.rounds - 1

    # -- input ----------------------------------------------------------

    def on_button(self, k):
        if self.phase == "intro":
            if self.t > INTRO_LOCK:
                audio.play("start")
                self._next_round()
        elif self.phase == "wait":
            self._finish_round("early")
        elif self.phase == "lit":
            if k == self.row:
                self._finish_round("hit", self.t - self.phase_t)
            else:
                self._finish_round("wrong")

    # -- per frame ------------------------------------------------------

    def update(self, dt):
        self.t += dt
        elapsed = self.t - self.phase_t
        if self.phase == "wait" and elapsed >= self.wait:
            self._set_phase("lit")
            audio.play(f"row{self.row}")
        elif self.phase == "lit" and elapsed > LIMIT:
            self._finish_round("slow")
        elif self.phase == "shown" and elapsed >= SHOW_TIME:
            self._next_round()
        elif self.phase == "done" and elapsed >= DONE_TIME:
            avg = sum(self.times) / len(self.times) if self.times else 0.0
            self.result = {"won": self.won(), "rounds": self.hits, "best": min(self.times, default=0.0), "avg": avg}
            self.manager.pop(self.result)

    def pips(self):
        n = min(4, -(-self.hits * 4 // self.rounds))
        word = 0
        for m in PIPS[:n]:
            word |= m
        return word

    def led_frame(self):
        if self.phase == "intro":
            return leds.GLYPHS["question"] if int(self.t * 2) % 2 == 0 else 0
        if self.phase == "wait":
            return self.pips()
        if self.phase == "lit":
            return leds.blend(leds.row_mask(self.row - 1), self.pips())
        if self.phase == "shown":
            if self.last == "hit":
                return leds.blend(leds.row_mask(self.row - 1) if int((self.t - self.phase_t) * 8) % 2 == 0 else 0, self.pips())
            return leds.GLYPHS["x"] if int((self.t - self.phase_t) * 4) % 2 == 0 else 0
        return leds.GLYPHS["heart" if self.won() else "x"]

    def draw(self, screen):
        ui.draw_background(screen)
        ui.draw_header(screen, "Baud to Love", "minigame: reaction test")
        if self.phase == "intro":
            x, y0, w, h = 40, 130, 700, 230
            ui.draw_panel(screen, (x, y0, w, h))
            y = y0 + 20 + ui.draw_text(screen, self.node.get("intro", ""), ui.font(22), ui.TEXT, x + 24, y0 + 20, width=w - 48, max_lines=3)
            rules = (f"The board goes dark. When a row lights, press its button. Press early, press the wrong row,\n"
                     f"or take longer than {LIMIT:.1f} s and it's a miss. {self.rounds} rounds, at most one miss.")
            ui.draw_text(screen, rules, ui.font(18), ui.DIM, x + 24, y + 10, width=w - 48, max_lines=3)
            ui.draw_hint(screen, "press any button when ready", x + w // 2, y0 + h + 30, self.t)
            return
        if self.phase == "wait":
            head, sub = f"Round {self.round} of {self.rounds}", "wait for it..."
        elif self.phase == "lit":
            head, sub = f"Row {self.row}!", "press it"
        elif self.phase == "shown":
            head = {"hit": f"{self.last_time * 1000:.0f} ms", "early": "Too early.", "wrong": "Wrong row.", "slow": "Too slow."}[self.last]
            sub = f"hits {self.hits}   misses {self.misses}"
        else:
            avg = sum(self.times) / len(self.times) if self.times else 0.0
            head = "Passed." if self.won() else "Failed."
            sub = f"{self.hits}/{self.rounds} hits" + (f", average {avg * 1000:.0f} ms" if self.times else "")
        img = ui.font(40).render(head, True, ui.DIM if self.last in ("early", "wrong", "slow") and self.phase == "shown" else ui.ACCENT)
        screen.blit(img, img.get_rect(center=(ui.W // 2, 120)))
        img = ui.font(20, mono=True).render(sub, True, ui.TEXT)
        screen.blit(img, img.get_rect(center=(ui.W // 2, 170)))
        held = self.manager.held if self.manager else [False] * 4
        for i, rect in enumerate([(40, 290, 165, 100), (217, 290, 165, 100), (394, 290, 165, 100), (571, 290, 165, 100)]):
            ui.draw_choice_card(screen, rect, i + 1, f"row {i + 1}", held=(self.phase == "lit" and self.row == i + 1) or held[i])
        ui.draw_hint(screen, "buttons 1-4 = rows top to bottom on the board", ui.W // 2, 540)
