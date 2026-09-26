"""Rally (one-LED pong) on the 3x5 grid.

The ball is one LED.  It starts on RED's side (row 0) and drops one row per
tick, drifting sideways and bouncing off the edge columns.  Your paddle is
one LED in the bottom row; buttons 1, 2, 3 put it in column 0, 1, 2 and
button 4 serves.  Catch the ball when it reaches the bottom row and it goes
back up; RED always returns it, a little faster each time.  Return `rounds`
balls to win; miss MISSES and it's over.

Phases:  intro -> serve -> play -> (point | miss) -> serve ... -> done
Pops with {"won": bool, "rounds": returns}.
"""

import random

import leds
import ui
from audio import audio
from engine import Scene

TICK_START, TICK_MIN, TICK_STEP = 0.42, 0.18, 0.025   # seconds per row of ball travel
MISSES = 3
POINT_TIME = 0.7                                       # pause after a catch or a miss
INTRO_LOCK = 0.3
DONE_TIME = 1.5
PAD_RECTS = [(40, 290, 165, 100), (217, 290, 165, 100), (394, 290, 165, 100), (571, 290, 165, 100)]


class PongScene(Scene):
    def __init__(self, node, state, rng=None):
        self.node = node
        self.target = max(1, int(node.get("rounds", 8)))
        self.rng = rng or random.Random()
        self.t = 0.0
        self.phase = "intro"
        self.phase_t = 0.0
        self.tick_t = 0.0
        self.col, self.row, self.dx, self.dy = 1, 0, 0, 1
        self.paddle = 1
        self.returns = 0
        self.misses = 0
        self.last = ""                # "point" | "miss"
        self.result = None

    def enter(self, state):
        self.state = state
        audio.music("minigame")

    def _set_phase(self, phase):
        self.phase, self.phase_t = phase, self.t

    def tick(self):
        return max(TICK_MIN, TICK_START - TICK_STEP * self.returns)

    def _serve(self):
        self.col, self.row, self.dy = self.rng.randint(0, 2), 0, 1
        self.dx = self.rng.choice((-1, 0, 1))
        self.tick_t = self.t
        self._set_phase("play")
        audio.play("row1")

    def _step(self):
        """Advance the ball one row; bounce off the walls.  The last step into
        either end row goes straight down/up, so the column you see at row 3
        is where the ball lands."""
        last_step = (self.dy == 1 and self.row == 3) or (self.dy == -1 and self.row == 1)
        if not last_step:
            nc = self.col + self.dx
            if nc < 0 or nc > 2:
                self.dx = -self.dx
                nc = self.col + self.dx
            self.col = nc
        self.row += self.dy
        if self.row == 4:                       # your row: catch it?
            if self.paddle == self.col:
                self.returns += 1
                self.dy = -1
                self.dx = self.rng.choice((-1, 0, 1))
                self.last = "point"
                audio.play("row4")
                if self.returns >= self.target:
                    self._set_phase("done")
                    audio.play("win")
                else:
                    self._set_phase("point")
            else:
                self.misses += 1
                self.last = "miss"
                audio.play("fail")
                self._set_phase("done" if self.misses >= MISSES else "miss")
        elif self.row == 0:                     # RED's row: always returned
            self.dy = 1
            self.dx = self.rng.choice((-1, 0, 1))
            audio.play("row1")

    # -- input ----------------------------------------------------------

    def on_button(self, k):
        if self.phase == "intro":
            if self.t > INTRO_LOCK:
                audio.play("start")
                self._set_phase("serve")
        elif self.phase == "serve":
            if k == 4:
                self._serve()
            elif k <= 3:
                self.paddle = k - 1
        elif self.phase == "play" and k <= 3:
            self.paddle = k - 1
            audio.play("select")

    # -- per frame ------------------------------------------------------

    def update(self, dt):
        self.t += dt
        elapsed = self.t - self.phase_t
        if self.phase == "play":
            while self.phase == "play" and self.t - self.tick_t >= self.tick():
                self.tick_t += self.tick()
                self._step()
        elif self.phase == "point" and elapsed >= POINT_TIME:
            self.tick_t = self.t
            self._set_phase("play")
        elif self.phase == "miss" and elapsed >= POINT_TIME:
            self._set_phase("serve")
        elif self.phase == "done" and elapsed >= DONE_TIME:
            self.result = {"won": self.returns >= self.target, "rounds": self.returns}
            self.manager.pop(self.result)

    def led_frame(self):
        if self.phase == "intro":
            return leds.GLYPHS["question"] if int(self.t * 2) % 2 == 0 else 0
        if self.phase == "done":
            return leds.GLYPHS["heart" if self.returns >= self.target else "x"]
        word = leds.mask(self.paddle, 4)
        if self.phase in ("play", "point"):
            word |= leds.mask(self.col, self.row)
        elif self.phase == "miss":
            if int((self.t - self.phase_t) * 6) % 2 == 0:
                word |= leds.mask(self.col, self.row)
        elif self.phase == "serve" and int(self.t * 2) % 2 == 0:
            word |= leds.row_mask(0)            # RED is holding the ball
        if self.phase == "point" and int((self.t - self.phase_t) * 8) % 2 == 0:
            word |= leds.LED16
        return word

    def draw(self, screen):
        ui.draw_background(screen)
        ui.draw_header(screen, "Baud to Love", "minigame: rally")
        if self.phase == "intro":
            x, y0, w, h = 40, 130, 700, 230
            ui.draw_panel(screen, (x, y0, w, h))
            y = y0 + 20 + ui.draw_text(screen, self.node.get("intro", ""), ui.font(22), ui.TEXT, x + 24, y0 + 20, width=w - 48, max_lines=3)
            rules = (f"The ball drops from RED's row to yours. Buttons 1, 2, 3 put your paddle in the left, middle or\n"
                     f"right column of the bottom row; button 4 serves. Return {self.target} balls to win, miss {MISSES} and it's over.")
            ui.draw_text(screen, rules, ui.font(18), ui.DIM, x + 24, y + 10, width=w - 48, max_lines=3)
            ui.draw_hint(screen, "press any button when ready", x + w // 2, y0 + h + 30, self.t)
            return
        if self.phase == "serve":
            head, sub = "Serve", "press 4 to serve, 1-3 to move"
        elif self.phase == "done":
            won = self.returns >= self.target
            head, sub = ("Rally won!" if won else "Rally lost."), f"{self.returns} returned, {self.misses} missed"
        else:
            head, sub = f"Returns {self.returns}/{self.target}", f"misses {self.misses}/{MISSES}"
        img = ui.font(40).render(head, True, ui.ACCENT if self.last != "miss" or self.phase != "miss" else ui.DIM)
        screen.blit(img, img.get_rect(center=(ui.W // 2, 120)))
        img = ui.font(20, mono=True).render(sub, True, ui.TEXT)
        screen.blit(img, img.get_rect(center=(ui.W // 2, 170)))
        held = self.manager.held if self.manager else [False] * 4
        labels = ("left", "middle", "right", "serve")
        for i, rect in enumerate(PAD_RECTS):
            on = (i < 3 and self.paddle == i and self.phase != "done") or held[i]
            ui.draw_choice_card(screen, rect, i + 1, labels[i], held=on, enabled=(i < 3 or self.phase == "serve"))
        ui.draw_hint(screen, "your paddle is the lit LED in the bottom row of the board", ui.W // 2, 540)
