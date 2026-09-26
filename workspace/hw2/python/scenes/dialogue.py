"""The visual-novel scene.  Walks story.json; buttons 1-4 pick replies.

LEDs while talking: RED's mood glyph for the current node.  Right after a
reply that changed affection the meter (0..16) is shown for a moment, then
the glyph comes back.  LED16 beats like a heart once affection is high.
"""

import leds
import ui
from audio import audio
from engine import Scene
from scenes.ending import EndingScene
from story import Story, StoryError

TYPE_CPS = 45           # typewriter speed, characters per second
METER_FLASH = 1.0       # seconds the meter replaces the mood glyph
HIGH_AFFECTION = 12     # LED16 heartbeat from here up
DEFAULT_SPEAKER = "RED"

# Layout (everything stays left of ui.MIRROR_RECT or below it)
PORTRAIT_RECT = (60, 80, 172, 220)      # 3:4, the character's shape
NAME_RECT = (40, 308, 160, 30)
TEXT_RECT = (40, 342, 880, 136)
TEXT_POS = (58, 354)
TEXT_WIDTH = 844
TEXT_MAX_LINES = 4
CHOICE_RECTS = [(40, 490, 430, 46), (490, 490, 430, 46), (40, 542, 430, 46), (490, 542, 430, 46)]
LABEL_WIDTH = CHOICE_RECTS[0][2] - 70      # what ui.draw_choice_card wraps to
LABEL_MAX_LINES = 2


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
        self.pending = None                  # (node_id, at): transition waiting for the flash

    # -- lifecycle ------------------------------------------------------

    def enter(self, state):
        self.state = state
        audio.music("dialogue")
        self.goto(self.start or state.node_id or self.story.start)

    def resume(self, result):
        """A minigame finished.  Branch on its result."""
        if self.node is None or Story.kind(self.node) != "minigame":
            return
        won = bool(result and result.get("won"))
        self.state.last_result = result
        branch = self.node["on_win" if won else "on_lose"]
        audio.music("dialogue")
        self._apply_affection(branch.get("affection", 0))
        self._go(branch["next"])

    def _go(self, node_id):
        """Move to node_id; if the meter flash is still showing and the next
        node would take this scene off the screen, wait for the flash first."""
        kind = Story.kind(self.story.node(node_id))
        if kind in ("ending", "minigame") and self.t < self.meter_until:
            self.pending = (node_id, self.meter_until)
        else:
            self.goto(node_id)

    def goto(self, node_id):
        node = self.story.node(node_id)
        kind = Story.kind(node)
        hops = 0
        while kind == "ending" and "else" in node and self.state.affection < node.get("min_affection", 0):
            node_id = node["else"]           # affection-gated ending: fall through
            node = self.story.node(node_id)
            kind = Story.kind(node)
            hops += 1
            if hops > len(self.story.nodes):
                raise StoryError(f"ending 'else' chain from {node_id!r} never ends")
        self.node_id, self.node = node_id, node
        self.state.history.append(node_id)
        self.shown = 0.0
        self.pending = None
        if kind in ("dialogue", "continue"):
            self.state.node_id = node_id     # a resumable point in the story
        if kind == "ending":
            self.manager.replace(EndingScene(node, self.restart))
        elif kind == "minigame":
            factory = self.minigames.get(node["minigame"], MinigameStub)
            self.manager.push(factory(node, self.state))

    # -- input ----------------------------------------------------------

    @property
    def text(self):
        return self.node.get("text", "") if self.node else ""

    @property
    def text_done(self):
        return self.shown >= len(self.text)

    def on_button(self, k):
        if self.node is None or self.pending:
            return
        if not self.text_done:               # first press: skip the typewriter
            self.shown = float(len(self.text))
            return
        kind = Story.kind(self.node)
        if kind == "continue":
            audio.play("advance")
            self._go(self.node["next"])
        elif kind == "dialogue":
            choice = self.node["choices"][k - 1]
            if not self.choice_enabled(choice):
                self.flash = ("nope", self.t + 0.4)
                audio.play("nope")
                return
            if not self._apply_affection(choice.get("affection", 0)):
                audio.play("select")
            self.state.set_flags(choice.get("sets", []))
            self._go(choice["next"])

    def choice_enabled(self, choice):
        req = choice.get("requires")
        return not req or self.state.has(req)

    def _apply_affection(self, delta):
        change = self.state.add_affection(delta)
        if change:
            self.meter_value = self.state.affection
            self.meter_until = self.t + METER_FLASH
            self.flash = ("up" if change > 0 else "down", self.t + METER_FLASH)
            audio.play("sync_up" if change > 0 else "sync_down")
        return change

    # -- per frame ------------------------------------------------------

    def update(self, dt):
        self.t += dt
        self.shown += TYPE_CPS * dt
        if self.pending and self.t >= self.pending[1]:
            node_id, self.pending = self.pending[0], None
            self.goto(node_id)

    def led_frame(self):
        if self.t < self.meter_until:
            return leds.meter(self.meter_value)
        mood = (self.node or {}).get("mood", "neutral")
        word = leds.GLYPHS.get(mood, leds.GLYPHS["neutral"])
        if self.state.affection >= HIGH_AFFECTION or (self.node or {}).get("heartbeat"):
            word |= leds.heartbeat(self.t)   # nodes can force the blush ("heartbeat": true)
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
        ui.draw_panel(screen, NAME_RECT, ui.ACCENT_DARK, ui.ACCENT, 6)
        screen.blit(ui.font(18, mono=True).render(name, True, ui.TEXT), (NAME_RECT[0] + 12, NAME_RECT[1] + 5))
        ui.draw_panel(screen, TEXT_RECT)
        ui.draw_text(screen, self.text[:int(self.shown)], ui.font(22), ui.TEXT, TEXT_POS[0], TEXT_POS[1],
                     width=TEXT_WIDTH, max_lines=TEXT_MAX_LINES)

        if self.flash and self.t < self.flash[1]:
            word, color = {"up": ("sync +", ui.ACCENT), "down": ("sync -", ui.DIM),
                           "nope": ("(not yet)", ui.DIM)}[self.flash[0]]
            img = ui.font(16, mono=True).render(word, True, color)
            screen.blit(img, (830, NAME_RECT[1] + 8))

        kind = Story.kind(self.node)
        if kind == "dialogue":
            held = self.manager.held if self.manager else [False] * 4
            for i, (choice, rect) in enumerate(zip(self.node["choices"], CHOICE_RECTS)):
                ui.draw_choice_card(screen, rect, i + 1, choice["label"] if self.text_done else "...",
                                    held[i], self.choice_enabled(choice) and not self.pending)
        elif kind == "continue":
            ui.draw_hint(screen, "press any button", ui.W // 2, 520, self.t if self.text_done else None)
        elif kind == "minigame":
            ui.draw_hint(screen, "...", ui.W // 2, 520)


class MinigameStub(Scene):
    """Stands in for a minigame that is not registered, so the story can be
    played end to end.  Buttons 1/3 = win, 2/4 = lose."""

    def __init__(self, node, state):
        self.node = node
        self.t = 0.0

    def enter(self, state):
        self.t = 0.0

    def on_button(self, k):
        if self.t < 0.3:
            return
        if k in (1, 3):
            self.manager.pop({"won": True, "rounds": self.node.get("rounds", 5)})
        else:
            self.manager.pop({"won": False, "rounds": 0})

    def update(self, dt):
        self.t += dt

    def draw(self, screen):
        ui.draw_background(screen)
        ui.draw_header(screen, "Baud to Love", f"minigame: {self.node['minigame']} (stub)")
        ui.draw_panel(screen, (40, 200, 700, 200))
        ui.draw_text(screen, self.node.get("intro", ""), ui.font(22), ui.TEXT, 64, 220, width=652, max_lines=4)
        ui.draw_hint(screen, f"'{self.node['minigame']}' is not built yet:  [1]/[3] win   [2]/[4] lose", 390, 360)

    def led_frame(self):
        return leds.GLYPHS["question"] if int(self.t * 2) % 2 == 0 else 0
