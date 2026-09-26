"""Title screen: any button starts the date."""

import math

import leds
import portrait
import ui
from audio import audio
from engine import Scene

PORTRAIT_RECT = (ui.W // 2 - 82, 262, 164, 214)
TOGGLE_RECT = (ui.W // 2 + 100, 400, 150, 60)


class TitleScene(Scene):
    def __init__(self, next_factory):
        self.next_factory = next_factory
        self.t = 0.0

    def enter(self, state):
        self.t = 0.0
        audio.music("title")

    def on_button(self, k):
        if self.t > 0.3:                    # ignore the press that got us here
            audio.play("start")
            self.manager.replace(self.next_factory())

    def toggle_look(self):
        """Key B on the title screen switches RED's look."""
        audio.play("select")
        return portrait.toggle_body()

    def update(self, dt):
        self.t += dt

    def draw(self, screen):
        ui.draw_background(screen)
        big = ui.font(72)
        img = big.render("Baud to Love", True, ui.ACCENT)
        screen.blit(img, img.get_rect(center=(ui.W // 2, 150)))
        sub = ui.font(22).render("a dating sim for one (1) RedBoard", True, ui.TEXT)
        screen.blit(sub, sub.get_rect(center=(ui.W // 2, 210)))
        ui.draw_portrait(screen, PORTRAIT_RECT, "neutral", self.t)
        # look toggle, in the corner next to the character
        x, y, w, h = TOGGLE_RECT
        screen.blit(ui.font(13, mono=True).render("RED's look (B)", True, ui.DIM), (x, y))
        for i, name in enumerate(portrait.LOOKS):
            r = (x + i * 76, y + 22, 68, 30)
            on = name == portrait.body
            ui.draw_panel(screen, r, ui.CARD_HELD if on else ui.CARD, ui.ACCENT if on else ui.PANEL_BORDER, 6)
            lbl = ui.font(15, mono=True).render(name, True, ui.TEXT)
            screen.blit(lbl, lbl.get_rect(center=(r[0] + r[2] // 2, r[1] + r[3] // 2)))
        ui.draw_hint(screen, "press any button", ui.W // 2, 492, self.t)
        ui.draw_hint(screen, "board buttons 1-4 (keys 1-4 as backup)  |  B look  |  P screenshot  |  M mute  N music  |  Esc quit",
                     ui.W // 2, 540)

    def led_frame(self):
        breath = (math.sin(self.t * 1.3) + 1) / 2          # 0..1
        return leds.blend(leds.meter(round(breath * 15)), leds.heartbeat(self.t))
