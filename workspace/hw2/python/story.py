"""Load and validate data/story.json.

Node kinds (a node is exactly one of these):

  dialogue  {"text": ..., "choices": [4 x {"label", "next", "affection"?, "requires"?, "sets"?}]}
  continue  {"text": ..., "next": "<node id>"}            any button advances
  minigame  {"minigame": "simon", "intro"?: ..., "rounds"?: n,
             "on_win": {"next", "affection"?}, "on_lose": {"next", "affection"?}}
  ending    {"ending": "good"|"neutral"|"bad", "title": ..., "text": ...}

dialogue/continue nodes may also carry "speaker" (default RED), "face"
(portrait name) and "mood" (LED glyph name from leds.GLYPHS).

Every mistake in the file is reported with the node id, so writing story is
safe: the game refuses to start on a broken story instead of crashing later.
"""

import json
import os

import leds

DEFAULT_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "story.json")
ENDINGS = ("good", "neutral", "bad")
CHOICES_PER_NODE = 4


class StoryError(ValueError):
    pass


class Story:
    def __init__(self, data):
        self.meta = data.get("meta", {})
        self.start = data.get("start")
        self.nodes = data.get("nodes")
        self._validate()

    @classmethod
    def load(cls, path=DEFAULT_PATH):
        with open(path, encoding="utf-8") as f:
            return cls(json.load(f))

    def node(self, node_id):
        try:
            return self.nodes[node_id]
        except KeyError:
            raise StoryError(f"no node called {node_id!r}") from None

    @staticmethod
    def kind(node):
        if "choices" in node:
            return "dialogue"
        if "minigame" in node:
            return "minigame"
        if "ending" in node:
            return "ending"
        if "next" in node:
            return "continue"
        raise StoryError("node has no choices/next/minigame/ending")

    @staticmethod
    def links(node):
        """All node ids this node can go to."""
        kind = Story.kind(node)
        if kind == "dialogue":
            return [c["next"] for c in node["choices"]]
        if kind == "continue":
            return [node["next"]]
        if kind == "minigame":
            return [node["on_win"]["next"], node["on_lose"]["next"]]
        return []

    def unreachable(self):
        seen = set()
        todo = [self.start]
        while todo:
            nid = todo.pop()
            if nid in seen:
                continue
            seen.add(nid)
            todo.extend(self.links(self.nodes[nid]))
        return sorted(set(self.nodes) - seen)

    # -- validation -------------------------------------------------------

    def _validate(self):
        if not isinstance(self.start, str):
            raise StoryError('"start" must be a node id string')
        if not isinstance(self.nodes, dict) or not self.nodes:
            raise StoryError('"nodes" must be a non-empty object')
        if self.start not in self.nodes:
            raise StoryError(f'start node {self.start!r} does not exist')
        for nid, node in self.nodes.items():
            try:
                self._validate_node(node)
            except StoryError as e:
                raise StoryError(f"node {nid!r}: {e}") from None
            for target in self.links(node):
                if target not in self.nodes:
                    raise StoryError(f"node {nid!r} points to missing node {target!r}")

    def _validate_node(self, node):
        if not isinstance(node, dict):
            raise StoryError("must be an object")
        kinds = [k for k in ("choices", "next", "minigame", "ending") if k in node]
        if len(kinds) != 1:
            raise StoryError(f"must have exactly one of choices/next/minigame/ending, has {kinds}")
        kind = self.kind(node)

        if "mood" in node and node["mood"] not in leds.GLYPHS:
            raise StoryError(f"unknown mood {node['mood']!r}; options: {sorted(leds.GLYPHS)}")
        for key in ("speaker", "face", "intro", "title"):
            if key in node and not isinstance(node[key], str):
                raise StoryError(f'"{key}" must be a string')

        if kind in ("dialogue", "continue"):
            if not isinstance(node.get("text"), str) or not node["text"].strip():
                raise StoryError('needs non-empty "text"')
        if kind == "dialogue":
            choices = node["choices"]
            if not isinstance(choices, list) or len(choices) != CHOICES_PER_NODE:
                raise StoryError(f"needs exactly {CHOICES_PER_NODE} choices (one per button)")
            for i, c in enumerate(choices, 1):
                try:
                    self._validate_choice(c)
                except StoryError as e:
                    raise StoryError(f"choice {i}: {e}") from None
        elif kind == "continue":
            if not isinstance(node["next"], str):
                raise StoryError('"next" must be a node id')
        elif kind == "minigame":
            if not isinstance(node["minigame"], str):
                raise StoryError('"minigame" must be a name string')
            if "rounds" in node and (not isinstance(node["rounds"], int) or node["rounds"] < 1):
                raise StoryError('"rounds" must be a positive integer')
            for key in ("on_win", "on_lose"):
                branch = node.get(key)
                if not isinstance(branch, dict) or not isinstance(branch.get("next"), str):
                    raise StoryError(f'"{key}" must be an object with "next"')
                self._validate_affection(branch)
        elif kind == "ending":
            if node["ending"] not in ENDINGS:
                raise StoryError(f'"ending" must be one of {ENDINGS}')
            for key in ("title", "text"):
                if not isinstance(node.get(key), str):
                    raise StoryError(f'needs "{key}"')

    def _validate_choice(self, c):
        if not isinstance(c, dict):
            raise StoryError("must be an object")
        if not isinstance(c.get("label"), str) or not c["label"].strip():
            raise StoryError('needs a "label"')
        if not isinstance(c.get("next"), str):
            raise StoryError('needs "next"')
        self._validate_affection(c)
        if "requires" in c and not isinstance(c["requires"], str):
            raise StoryError('"requires" must be a flag name')
        if "sets" in c and not (isinstance(c["sets"], list) and all(isinstance(s, str) for s in c["sets"])):
            raise StoryError('"sets" must be a list of flag names')

    @staticmethod
    def _validate_affection(obj):
        if "affection" in obj and (isinstance(obj["affection"], bool) or not isinstance(obj["affection"], int)):
            raise StoryError('"affection" must be an integer')


if __name__ == "__main__":
    import sys

    path = sys.argv[1] if len(sys.argv) > 1 else DEFAULT_PATH
    story = Story.load(path)
    kinds = {}
    for node in story.nodes.values():
        kinds[Story.kind(node)] = kinds.get(Story.kind(node), 0) + 1
    print(f"{path}: {len(story.nodes)} nodes {kinds}, start={story.start!r}")
    lost = story.unreachable()
    print("unreachable:", lost if lost else "none")
