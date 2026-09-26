"""Title screen: any button starts the date."""

import math

import leds
import ui
from audio import audio
from engine import Scene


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

    def update(self, dt):
        self.t += dt

    def draw(self, screen):
        ui.draw_background(screen)
        big = ui.font(72)
        img = big.render("Baud to Love", True, ui.ACCENT)
        screen.blit(img, img.get_rect(center=(ui.W // 2, 190)))
        sub = ui.font(22).render("a dating sim for one (1) RedBoard", True, ui.TEXT)
        screen.blit(sub, sub.get_rect(center=(ui.W // 2, 250)))
        ui.draw_portrait(screen, (ui.W // 2 - 70, 290, 140, 140), "neutral", self.t)
        ui.draw_hint(screen, "press any button", ui.W // 2, 450, self.t)
        ui.draw_hint(screen, "buttons 1-4 on the board  |  keys 1-4 as backup  |  P or F12 screenshot  |  M mute  |  Esc quit",
                     ui.W // 2, 540)

    def led_frame(self):
        breath = (math.sin(self.t * 1.3) + 1) / 2          # 0..1
        return leds.blend(leds.meter(round(breath * 15)), leds.heartbeat(self.t))
