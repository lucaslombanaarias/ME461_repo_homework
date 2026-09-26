import copy
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

from story import Story, StoryError  # noqa: E402

VALID = {
    "start": "a",
    "nodes": {
        "a": {"mood": "neutral", "text": "hi",
              "choices": [{"label": "1", "next": "b"}, {"label": "2", "next": "b", "affection": -1},
                          {"label": "3", "next": "g", "requires": "f", "sets": ["x"]},
                          {"label": "4", "next": "end"}]},
        "b": {"text": "continue", "next": "g"},
        "g": {"minigame": "simon", "rounds": 3, "intro": "go",
              "on_win": {"next": "end", "affection": 2}, "on_lose": {"next": "a"}},
        "end": {"ending": "good", "title": "t", "text": "bye"},
        "orphan": {"text": "never", "next": "end"},
    },
}


def broken(edit):
    data = copy.deepcopy(VALID)
    edit(data)
    return data


class Loading(unittest.TestCase):
    def test_valid_story(self):
        s = Story(VALID)
        self.assertEqual(s.start, "a")
        self.assertEqual(Story.kind(s.node("a")), "dialogue")
        self.assertEqual(Story.kind(s.node("b")), "continue")
        self.assertEqual(Story.kind(s.node("g")), "minigame")
        self.assertEqual(Story.kind(s.node("end")), "ending")
        self.assertEqual(s.unreachable(), ["orphan"])

    def test_shipped_story_is_valid_and_fully_reachable(self):
        s = Story.load()
        self.assertEqual(s.unreachable(), [])
        kinds = {Story.kind(n) for n in s.nodes.values()}
        self.assertEqual(kinds, {"dialogue", "continue", "minigame", "ending"})

    def test_missing_node(self):
        with self.assertRaises(StoryError):
            Story(VALID).node("nope")


class Validation(unittest.TestCase):
    def assert_broken(self, edit, fragment):
        with self.assertRaises(StoryError) as ctx:
            Story(broken(edit))
        self.assertIn(fragment, str(ctx.exception))

    def test_start_missing(self):
        self.assert_broken(lambda d: d.update(start="zz"), "start node")

    def test_dangling_next(self):
        self.assert_broken(lambda d: d["nodes"]["b"].update(next="zz"), "missing node 'zz'")

    def test_dangling_choice(self):
        self.assert_broken(lambda d: d["nodes"]["a"]["choices"][0].update(next="zz"), "'zz'")

    def test_dangling_minigame_branch(self):
        self.assert_broken(lambda d: d["nodes"]["g"]["on_lose"].update(next="zz"), "'zz'")

    def test_wrong_choice_count(self):
        self.assert_broken(lambda d: d["nodes"]["a"]["choices"].pop(), "exactly 4 choices")

    def test_two_kinds(self):
        self.assert_broken(lambda d: d["nodes"]["b"].update(ending="good"), "exactly one of")

    def test_no_kind(self):
        self.assert_broken(lambda d: d["nodes"].update(z={"text": "?"}), "exactly one of")

    def test_unknown_mood(self):
        self.assert_broken(lambda d: d["nodes"]["a"].update(mood="grumpy"), "unknown mood")

    def test_empty_text(self):
        self.assert_broken(lambda d: d["nodes"]["b"].update(text="  "), "text")

    def test_affection_must_be_int(self):
        self.assert_broken(lambda d: d["nodes"]["a"]["choices"][1].update(affection="1"), "affection")
        self.assert_broken(lambda d: d["nodes"]["a"]["choices"][1].update(affection=True), "affection")

    def test_bad_ending_kind(self):
        self.assert_broken(lambda d: d["nodes"]["end"].update(ending="great"), "ending")

    def test_rounds_positive(self):
        self.assert_broken(lambda d: d["nodes"]["g"].update(rounds=0), "rounds")

    def test_sets_must_be_list_of_str(self):
        self.assert_broken(lambda d: d["nodes"]["a"]["choices"][2].update(sets="x"), "sets")

    def test_error_names_the_node(self):
        with self.assertRaises(StoryError) as ctx:
            Story(broken(lambda d: d["nodes"]["a"]["choices"][3].update(label="")))
        self.assertIn("node 'a'", str(ctx.exception))
        self.assertIn("choice 4", str(ctx.exception))


if __name__ == "__main__":
    unittest.main()
