"""Everything the story needs to remember between nodes and minigames."""

from dataclasses import dataclass, field

AFFECTION_MAX = 16      # one LED per point
AFFECTION_START = 6


@dataclass
class GameState:
    affection: int = AFFECTION_START
    flags: set = field(default_factory=set)
    last_result: dict = None        # result dict of the last minigame
    node_id: str = None             # current story node
    history: list = field(default_factory=list)

    def add_affection(self, delta):
        """Apply a clamped delta; returns the change that actually happened."""
        before = self.affection
        self.affection = max(0, min(AFFECTION_MAX, self.affection + int(delta)))
        return self.affection - before

    def has(self, flag):
        return flag in self.flags

    def set_flags(self, flags):
        self.flags.update(flags)

    def reset(self):
        self.affection = AFFECTION_START
        self.flags.clear()
        self.last_result = None
        self.node_id = None
        self.history.clear()
