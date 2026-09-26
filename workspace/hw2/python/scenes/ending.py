"""Ending card.  Any button (after a moment) restarts from the title."""

import leds
import ui
from engine import Scene

FADE_SECONDS = 4.0      # bad ending: LEDs go out one by one over this long


class EndingScene(Scene):
    def __init__(self, node, on_done):
        self.node = node
        self.on_done = on_done
        self.t = 0.0

    def enter(self, state):
        self.state = state
        self.t = 0.0

    def on_button(self, k):
        if self.t > 1.0:
            self.on_done()

    def update(self, dt):
        self.t += dt

    def draw(self, screen):
        ui.draw_background(screen)
        kind = self.node["ending"]
        ui.draw_header(screen, "Baud to Love", f"ending: {kind}")
        color = {"good": ui.ACCENT, "neutral": ui.TEXT, "bad": ui.DIM}[kind]
        title = ui.font(56).render(self.node["title"], True, color)
        screen.blit(title, title.get_rect(center=(ui.W // 2, 150)))
        ui.draw_panel(screen, (120, 272, 720, 150))
        ui.draw_text(screen, self.node["text"], ui.font(21), ui.TEXT, 144, 288, width=672)
        face = {"good": "heart", "neutral": "neutral", "bad": "sleepy"}[kind]
        ui.draw_portrait(screen, (ui.W // 2 - 60, 432, 120, 120), face, self.t)
        ui.draw_sync_meter(screen, 120, 440, self.state.affection)
        ui.draw_hint(screen, "press any button to try again", ui.W // 2, 565, self.t)

    def led_frame(self):
        kind = self.node["ending"]
        if kind == "good":
            return leds.blend(leds.GLYPHS["heart"], leds.heartbeat(self.t))
        if kind == "neutral":
            return leds.GLYPHS["question"] if int(self.t * 1.5) % 2 == 0 else 0
        remaining = max(0, 16 - int(self.t / FADE_SECONDS * 16))
        return leds.meter(remaining)
