import copy
import json
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

from story import Story, StoryError  # noqa: E402

VALID = {
    "start": "a",
    "nodes": {
        "a": {"mood": "neutral", "text": "hi",
              "choices": [{"label": "1", "next": "b", "sets": ["x"]}, {"label": "2", "next": "b", "affection": -1},
                          {"label": "3", "next": "g", "requires": "x"},
                          {"label": "4", "next": "end"}]},
        "b": {"text": "continue", "next": "g"},
        "g": {"minigame": "simon", "rounds": 3, "intro": "go",
              "on_win": {"next": "end", "affection": 2}, "on_lose": {"next": "a"}},
        "end": {"ending": "good", "title": "t", "text": "bye", "min_affection": 10, "else": "meh"},
        "meh": {"ending": "neutral", "title": "m", "text": "hm"},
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

    def test_else_counts_as_a_link(self):
        self.assertEqual(Story.links(VALID["nodes"]["end"]), ["meh"])

    def test_load_tolerates_bom_and_reports_bad_files(self):
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "s.json")
            with open(path, "w", encoding="utf-8-sig") as f:
                json.dump(VALID, f)
            self.assertEqual(Story.load(path).start, "a")
            with open(path, "w") as f:
                f.write("{not json")
            with self.assertRaises(StoryError) as ctx:
                Story.load(path)
            self.assertIn("not valid JSON", str(ctx.exception))
            with self.assertRaises(StoryError) as ctx:
                Story.load(os.path.join(d, "missing.json"))
            self.assertIn("cannot read", str(ctx.exception))
            with open(path, "w") as f:
                f.write("[1, 2]")
            with self.assertRaises(StoryError):
                Story.load(path)

    def test_duplicate_node_ids_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "s.json")
            with open(path, "w") as f:
                f.write('{"start": "a", "nodes": {"a": {"text": "x", "next": "a"}, "a": {"text": "y", "next": "a"}}}')
            with self.assertRaises(StoryError) as ctx:
                Story.load(path)
            self.assertIn("duplicate key 'a'", str(ctx.exception))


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

    def test_requires_flag_must_be_settable(self):
        self.assert_broken(lambda d: d["nodes"]["a"]["choices"][2].update(requires="never"),
                           "requires 'never' but no other choice sets it")

    def test_choice_cannot_satisfy_its_own_requires(self):
        def edit(d):
            d["nodes"]["a"]["choices"][0].pop("sets")
            d["nodes"]["a"]["choices"][2]["sets"] = ["x"]
        self.assert_broken(edit, "no other choice sets it")

    def test_unknown_keys_rejected(self):
        self.assert_broken(lambda d: d["nodes"]["a"]["choices"][1].update(affecton=3), "unknown key(s) ['affecton']")
        self.assert_broken(lambda d: d["nodes"]["g"]["on_win"].update(sets=["won"]), "unknown key(s) ['sets']")
        self.assert_broken(lambda d: d["nodes"]["b"].update(nxt="g"), "unknown key(s) ['nxt']")
        self.assert_broken(lambda d: d["nodes"]["end"].update(mood="heart"), "unknown key(s) ['mood']")

    def test_wrong_types_give_story_errors(self):
        self.assert_broken(lambda d: d["nodes"]["a"].update(mood=["happy"]), '"mood" must be a string')
        self.assert_broken(lambda d: d["nodes"]["a"].update(face="hapy"), "unknown face")
        self.assert_broken(lambda d: d["nodes"]["g"].update(rounds=True), "rounds")
        self.assert_broken(lambda d: d["nodes"]["a"].update(heartbeat="yes"), "heartbeat")
        Story(broken(lambda d: d["nodes"]["a"].update(heartbeat=True, face="happy")))   # valid

    def test_min_affection_rules(self):
        self.assert_broken(lambda d: d["nodes"]["end"].update(min_affection=17), "min_affection")
        self.assert_broken(lambda d: d["nodes"]["end"].update(min_affection=True), "min_affection")
        self.assert_broken(lambda d: d["nodes"]["end"].pop("else"), "else")
        self.assert_broken(lambda d: d["nodes"]["meh"].update({"else": "end"}), "else")
        self.assert_broken(lambda d: d["nodes"]["end"].update({"else": "b"}), "another ending")
        self.assert_broken(lambda d: d["nodes"]["meh"].update(min_affection=1, **{"else": "end"}), "loops")
        self.assert_broken(lambda d: d["nodes"]["end"].update({"else": "zz"}), "missing node 'zz'")

    def test_error_names_the_node(self):
        with self.assertRaises(StoryError) as ctx:
            Story(broken(lambda d: d["nodes"]["a"]["choices"][3].update(label="")))
        self.assertIn("node 'a'", str(ctx.exception))
        self.assertIn("choice 4", str(ctx.exception))


if __name__ == "__main__":
    unittest.main()
