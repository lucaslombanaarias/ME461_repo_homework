"""The visual-novel scene.  Walks story.json; buttons 1-4 pick replies.

LEDs while talking: RED's mood glyph for the current node.  Right after a
reply that changed affection the meter (0..16) is shown for a moment, then
the glyph comes back.  LED16 beats like a heart once affection is high.
"""

import leds
import ui
from engine import Scene
from scenes.ending import EndingScene
from story import Story

TYPE_CPS = 45           # typewriter speed, characters per second
METER_FLASH = 1.0       # seconds the meter replaces the mood glyph
HIGH_AFFECTION = 12     # LED16 heartbeat from here up
DEFAULT_SPEAKER = "RED"

CHOICE_RECTS = [(40, 490, 430, 46), (490, 490, 430, 46), (40, 542, 430, 46), (490, 542, 430, 46)]
PORTRAIT_RECT = (60, 80, 240, 240)


class DialogueScene(Scene):
    def __init__(self, story, minigames=None, restart=None, start=None):
        self.story = story
        self.minigames = minigames or {}     # name -> factory(node, state) -> Scene
        self.restart = restart               # called when an ending is dismissed
        self.start = start                   # node id override (for testing)
        self.node_id = None
        self.node = None
        self.shown = 0.0                     # characters of text revealed so far
        self.t = 0.0
        self.meter_until = -1.0
        self.meter_value = 0
        self.flash = None                    # ("up"|"down"|"nope", until)

    # -- lifecycle ------------------------------------------------------

    def enter(self, state):
        self.state = state
        self.goto(self.start or state.node_id or self.story.start)

    def resume(self, result):
        """A minigame finished.  Branch on its result."""
        if self.node is None or Story.kind(self.node) != "minigame":
            return
        won = bool(result and result.get("won"))
        self.state.last_result = result
        branch = self.node["on_win" if won else "on_lose"]
        self._apply_affection(branch.get("affection", 0))
        self.goto(branch["next"])

    def goto(self, node_id):
        node = self.story.node(node_id)
        self.node_id, self.node = node_id, node
        self.state.history.append(node_id)
        self.shown = 0.0
        kind = Story.kind(node)
        if kind in ("dialogue", "continue"):
            self.state.node_id = node_id     # a resumable point in the story
        if kind == "ending":
            self.manager.replace(EndingScene(node, self._finish))
        elif kind == "minigame":
            factory = self.minigames.get(node["minigame"], MinigameStub)
            self.manager.push(factory(node, self.state))

    def _finish(self):
        if self.restart:
            self.restart()
        else:
            self.manager.quit()

    # -- input ----------------------------------------------------------

    @property
    def text(self):
        return self.node.get("text", "") if self.node else ""

    @property
    def text_done(self):
        return self.shown >= len(self.text)

    def on_button(self, k):
        if self.node is None:
            return
        if not self.text_done:               # first press: skip the typewriter
            self.shown = float(len(self.text))
            return
        kind = Story.kind(self.node)
        if kind == "continue":
            self.goto(self.node["next"])
        elif kind == "dialogue":
            choice = self.node["choices"][k - 1]
            if not self.choice_enabled(choice):
                self.flash = ("nope", self.t + 0.4)
                return
            self._apply_affection(choice.get("affection", 0))
            self.state.set_flags(choice.get("sets", []))
            self.goto(choice["next"])

    def choice_enabled(self, choice):
        req = choice.get("requires")
        return not req or self.state.has(req)

    def _apply_affection(self, delta):
        change = self.state.add_affection(delta)
        if change:
            self.meter_value = self.state.affection
            self.meter_until = self.t + METER_FLASH
            self.flash = ("up" if change > 0 else "down", self.t + METER_FLASH)
        return change

    # -- per frame ------------------------------------------------------

    def update(self, dt):
        self.t += dt
        self.shown += TYPE_CPS * dt

    def led_frame(self):
        if self.t < self.meter_until:
            return leds.meter(self.meter_value)
        mood = (self.node or {}).get("mood", "neutral")
        word = leds.GLYPHS.get(mood, leds.GLYPHS["neutral"])
        if self.state.affection >= HIGH_AFFECTION:
            word |= leds.heartbeat(self.t)
        return word

    def draw(self, screen):
        ui.draw_background(screen)
        ui.draw_header(screen, "Baud to Love")
        ui.draw_sync_meter(screen, 600, 22, self.state.affection)
        if self.node is None:
            return
        face = self.node.get("face", self.node.get("mood", "neutral"))
        ui.draw_portrait(screen, PORTRAIT_RECT, face, self.t)

        # Name plate + text box
        name = self.node.get("speaker", DEFAULT_SPEAKER)
        ui.draw_panel(screen, (40, 332, 160, 30), ui.ACCENT_DARK, ui.ACCENT, 6)
        screen.blit(ui.font(18, mono=True).render(name, True, ui.TEXT), (52, 337))
        ui.draw_panel(screen, (40, 366, 880, 112))
        ui.draw_text(screen, self.text[:int(self.shown)], ui.font(22), ui.TEXT, 58, 378, width=844)

        if self.flash and self.t < self.flash[1]:
            word, color = {"up": ("sync +", ui.ACCENT), "down": ("sync -", ui.DIM),
                           "nope": ("(not yet)", ui.DIM)}[self.flash[0]]
            img = ui.font(16, mono=True).render(word, True, color)
            screen.blit(img, (830, 340))

        kind = Story.kind(self.node)
        if kind == "dialogue":
            held = self.manager.held if self.manager else [False] * 4
            for i, (choice, rect) in enumerate(zip(self.node["choices"], CHOICE_RECTS)):
                ui.draw_choice_card(screen, rect, i + 1, choice["label"] if self.text_done else "...",
                                    held[i], self.choice_enabled(choice))
        elif kind == "continue":
            ui.draw_hint(screen, "press any button", ui.W // 2, 520, self.t if self.text_done else None)
        elif kind == "minigame":
            ui.draw_hint(screen, "...", ui.W // 2, 520)


class MinigameStub(Scene):
    """Stands in for a minigame that is not built yet, so the story can be
    played end to end.  Button 1 = win, button 2 = lose."""

    def __init__(self, node, state):
        self.node = node
        self.t = 0.0

    def enter(self, state):
        self.t = 0.0

    def on_button(self, k):
        if self.t < 0.3:
            return
        if k == 1:
            self.manager.pop({"won": True, "rounds": self.node.get("rounds", 5)})
        elif k == 2:
            self.manager.pop({"won": False, "rounds": 0})

    def update(self, dt):
        self.t += dt

    def draw(self, screen):
        ui.draw_background(screen)
        ui.draw_header(screen, "Baud to Love", f"minigame: {self.node['minigame']} (stub)")
        ui.draw_panel(screen, (120, 200, 720, 200))
        ui.draw_text(screen, self.node.get("intro", ""), ui.font(22), ui.TEXT, 144, 220, width=672)
        ui.draw_hint(screen, f"'{self.node['minigame']}' is not built yet:  [1] win   [2] lose", ui.W // 2, 360)

    def led_frame(self):
        return leds.GLYPHS["question"] if int(self.t * 2) % 2 == 0 else 0
