"""Tests of step 19's questions for the models: the kinds of words, the answers that can be read, and the measure against the author."""
import sys
import unittest
from pathlib import Path

MAIN = Path(__file__).resolve().parents[1] / "0-assets" / "main_study"
sys.path.insert(0, str(MAIN / "shared"))
from steps import step_dir  # noqa: E402

sys.path.insert(0, str(step_dir("19")))
import anaphora_models as models  # noqa: E402


def entry(item, words, anaphora, other=()):
    return {"item": item, "text": "", "words": list(words), "anaphora": list(anaphora), "other": list(other)}


class AnaphoraModelTests(unittest.TestCase):
    def test_the_kind_of_a_numbered_word(self):
        for word, kind in (("he", "he"), ("He's", "he"), ("him", "he"), ("his", "he"), ("himself", "he"), ("she", "she"), ("her", "she"), ("hers", "she"),
                           ("herself", "she"), ("they", "they"), ("They're", "they"), ("them", "they"), ("theirs", "they"), ("themself", "they"),
                           ("themselves", "they"), ("he or she", "double"), ("s/he", "double"), ("him/her", "double"), ("OP", "OP"), ("op's", "OP"),
                           ("OP’s", "OP"), ("u/some_name", "user name"), ("Hector_91", "user name")):
            self.assertEqual(models.kind(word), kind, word)

    def test_what_is_sent(self):
        half = [entry("B1", ["he", "OP"], [1]), entry("B2", [], [])]
        self.assertEqual([request["item"] for request in models.requests("other", half)], ["B1", "B2"])
        self.assertEqual([request["item"] for request in models.requests("words", half)], ["B1"])       # nothing is asked about a comment without words
        asked = models.requests("word", half)
        self.assertEqual([request["item"] for request in asked], ["B1_1", "B1_2"])
        self.assertTrue(asked[1]["text"].endswith("--- THE NUMBERED WORD IN QUESTION\n[2:OP]"))
        self.assertIn("A numbered word counts if", models.system("words"))                              # the rules are in both forms
        self.assertIn("A numbered word counts if", models.system("word"))
        self.assertNotIn("{rules}", models.system("other"))

    def test_the_answers_that_can_be_read(self):
        self.assertEqual(models.parser_for("words")('{"anaphora": [3, 1, 3]}')[0], {"anaphora": [1, 3]})
        self.assertEqual(models.parser_for("words")('{"anaphora": []}')[0], {"anaphora": []})
        self.assertIsNone(models.parser_for("words")('{"anaphora": ["1"]}')[0])
        self.assertIsNone(models.parser_for("words")('{"anaphora": "none"}')[0])
        self.assertEqual(models.parser_for("word")('I think so. {"refers": "yes"}')[0], {"refers": "yes"})
        self.assertIsNone(models.parser_for("word")('{"refers": "unclear"}')[0])
        self.assertEqual(models.parser_for("other")('{"other": [" this guy ", ""]}')[0], {"other": ["this guy"]})

    def test_the_numbers_a_run_takes(self):
        one = entry("B1", ["he", "OP", "their"], [1, 2])
        self.assertEqual(models.chosen("words", one, {"B1": {"parsed": {"anaphora": [1, 2]}}}), [1, 2])
        self.assertIsNone(models.chosen("words", one, {"B1": {"parsed": {"anaphora": [4]}}}))           # a number that is not there
        self.assertIsNone(models.chosen("words", one, {}))
        answers = {"B1_1": {"parsed": {"refers": "yes"}}, "B1_2": {"parsed": {"refers": "no"}}, "B1_3": {"parsed": {"refers": "yes"}}}
        self.assertEqual(models.chosen("word", one, answers), [1, 3])
        self.assertIsNone(models.chosen("word", one, {key: value for key, value in answers.items() if key != "B1_2"}))
        self.assertEqual(models.chosen("word", entry("B2", [], []), {}), [])

    def test_the_measure_and_the_bars(self):
        half = [entry(f"B{n}", ["they", "he"], [2]) for n in range(1, 7)] + [entry(f"B{n}", [], []) for n in range(7, 21)]
        same = models.measure(half, {one["item"]: one["anaphora"] for one in half})
        self.assertEqual((same["exact"], same["exact with words"], same["with words"], same["same"], same["words"], same["meets"]), (20, 6, 6, 12, 12, True))
        taken = {one["item"]: one["anaphora"] for one in half} | {"B1": [1, 2], "B2": [1, 2], "B3": None}
        result = models.measure(half, taken)                                    # two with a wrong they, one without an answer
        self.assertEqual((result["exact"], result["exact with words"], result["unanswered"], result["differ"]), (17, 3, 1, ["B1", "B2", "B3"]))
        self.assertEqual(dict(result["kinds"]["they"]), {"words": 6, "otherwise": 3, "author": 0, "model": 2, "both": 0})
        self.assertEqual(dict(result["kinds"]["he"]), {"words": 6, "otherwise": 1, "author": 6, "model": 5, "both": 5})
        self.assertFalse(result["meets"])                                       # 85% of the comments
        taken["B3"] = [2]
        self.assertTrue(models.measure(half, taken)["meets"])                   # 90% exact and two forms of they otherwise
        self.assertEqual(models.measure(half, taken)["by size"], {"1 or 2": [4, 6]})

    def test_the_other_expressions(self):
        half = [entry("B1", [], [], ["this guy"]), entry("B2", [], [], ["Hes"]), entry("B3", [], [])]
        records = {"B1": {"parsed": {"other": ["This guy"]}}, "B2": {"parsed": {"other": ["the dude"]}}}
        result = models.measure_other(half, records)
        self.assertEqual((result["exact"], result["author"], result["found"], result["more"], result["unanswered"]), (2, 2, 1, 1, 1))
        self.assertEqual(result["rows"], ["B2: the author Hes | the model the dude"])


if __name__ == "__main__":
    unittest.main()
