"""Tests for the pilot of step 16 (0-assets/main_study/E-annotation/16-anaphora-annotation): the parts that need no data and no model."""

import sys
import unittest
from collections import Counter
from pathlib import Path

MAIN = Path(__file__).resolve().parents[1] / "0-assets" / "main_study"
sys.path.insert(0, str(MAIN / "shared"))
from steps import step_dir  # noqa: E402

STEP = step_dir("16")
sys.path.insert(0, str(STEP))
import pilot_items  # noqa: E402
import plan  # noqa: E402
import run_models  # noqa: E402
import score  # noqa: E402


class MarkTests(unittest.TestCase):
    def test_tokens_are_numbered_in_order(self):
        marked, count = pilot_items.mark("OP is right. Thanks OP! And OP's dog, the OPs, op, CO-OP.")
        self.assertEqual(count, 4)  # "OPs" and "op" are no tokens; "CO-OP" is one (the pattern of step 1)
        self.assertEqual(marked, "[OP#1] is right. Thanks [OP#2]! And [OP#3]'s dog, the OPs, op, CO-[OP#4].")

    def test_item_text_names_the_target(self):
        text = pilot_items.item_text("Discussion: t1_x\n\n[1] u/a:\n`hello OP`\n", 1, "hello OP &amp; friends")
        self.assertIn("The target comment is [1]. Its \"OP\" tokens are numbered (1):", text)
        self.assertTrue(text.rstrip().endswith("hello [OP#1] & friends"))
        self.assertIn("It has no \"OP\" token", pilot_items.item_text("x", 2, "he said so"))


class ParseTests(unittest.TestCase):
    ANSWER = '{"op": ["poster"], "addressed": "no", "pronouns": ["He", "his"], "other_words": [], "gender": "male", "sign": "", "note": ""}'

    def test_reads_an_answer(self):
        parsed, problem = run_models.parse("Here it is:\n" + self.ANSWER, 1)
        self.assertEqual(problem, "")
        self.assertEqual((parsed["op"], parsed["pronouns"], parsed["gender"], parsed["addressed"]), (["poster"], ["he", "his"], "male", "no"))

    def test_the_last_object_counts(self):
        corrected = self.ANSWER + "\n\nCorrection:\n" + self.ANSWER.replace('"male"', '"unknown"')
        parsed, problem = run_models.parse(corrected, 1)
        self.assertEqual(parsed["gender"], "unknown")
        self.assertIn("2 objects", problem)

    def test_wrong_number_of_senses_is_filled_and_reported(self):
        parsed, problem = run_models.parse(self.ANSWER, 2)
        self.assertEqual(parsed["op"], ["poster", "unclear"])
        self.assertIn("1 entries for 2 tokens", problem)

    def test_unreadable_answers(self):
        self.assertIsNone(run_models.parse("I cannot answer that.", 1)[0])
        self.assertIsNone(run_models.parse(self.ANSWER.replace('"male"', '"man"'), 1)[0])
        self.assertIsNone(run_models.parse(self.ANSWER.replace('"poster"', '"person"'), 1)[0])

    def test_sign_only_with_unclear(self):
        answer = self.ANSWER.replace('"sign": ""', '"sign": "username"')
        self.assertEqual(run_models.parse(answer, 1)[0]["sign"], "")
        self.assertEqual(run_models.parse(answer.replace('"male"', '"unclear"'), 1)[0]["sign"], "username")

    def test_pronoun_classes(self):
        self.assertEqual([run_models.pronoun_class(form) for form in ("he", "He's", "her", "they're", "themself", "its", "s/he", "he or she", "(s)he")],
                         ["he", "he", "she", "they", "they", "it", "double", "double", "double"])
        self.assertIsNone(run_models.pronoun_class("the guy"))
        self.assertIsNone(run_models.pronoun_class("you"))


class ScoreTests(unittest.TestCase):
    def answer(self, op=("poster",), pronouns=(), gender="unknown", addressed="no"):
        return {"op": list(op), "pronouns": list(pronouns), "gender": gender, "addressed": addressed, "other_words": [], "sign": "", "note": ""}

    def test_bag_and_kind(self):
        self.assertEqual(score.bag(self.answer(pronouns=("he", "his", "the guy", "they"))), Counter({"he": 2, "they": 1}))
        self.assertEqual(score.kind_of(Counter()), "none")
        self.assertEqual(score.kind_of(Counter({"they": 3})), "they")
        self.assertEqual(score.kind_of(Counter({"they": 1, "she": 1})), "mixed")

    def test_compare(self):
        reference = {"a": self.answer(pronouns=("he", "his"), gender="male"), "b": self.answer(op=("overpowered",)),
                     "c": self.answer(pronouns=("they",), gender="unclear"), "d": self.answer()}
        other = {"a": self.answer(pronouns=("he",), gender="male"), "b": self.answer(op=("poster",)),
                 "c": self.answer(pronouns=("they",), gender="unknown"), "d": self.answer(pronouns=("she",), gender="female")}
        row = score.compare(reference, other, ["a", "b", "c", "d", "missing"])
        self.assertEqual(row["items"], "4")
        self.assertEqual(row["sense same"], "0.750")
        self.assertEqual((row["not poster: precision"], row["not poster: recall"]), ("-", "0.000"))
        self.assertEqual(row["pronoun bag same"], "0.500")
        self.assertEqual((row["pronouns: precision"], row["pronouns: recall"]), ("0.667", "0.667"))  # 2 of 3 on each side
        self.assertEqual((row["has pronoun: precision"], row["has pronoun: recall"]), ("0.667", "1.000"))
        self.assertEqual(row["kind same (both have)"], "1.000 of 2")
        self.assertEqual(row["gender same"], "0.500")
        self.assertEqual(row["stated gender same"], "0.750")  # unclear and unknown count as the same
        self.assertEqual((row["stated: precision"], row["stated: recall"]), ("0.500", "1.000"))

    def test_same(self):
        first, second = self.answer(pronouns=("He",)), self.answer(pronouns=("he",), gender="male")
        self.assertEqual(score.same(first, second), {"op": True, "addressed": True, "pronouns": True, "gender": False})


class PlanTests(unittest.TestCase):
    def test_wilson(self):
        low, high = plan.wilson(50, 100)
        self.assertAlmostEqual(low, 0.404, places=3)
        self.assertAlmostEqual(high, 0.596, places=3)
        self.assertEqual(plan.wilson(0, 0), (0.0, 0.0))

    def test_smallest_difference(self):
        self.assertEqual(plan.smallest(1000, 1000, 0.5), "0.063")
        self.assertEqual(plan.smallest(0, 1000, 0.5), "-")


if __name__ == "__main__":
    unittest.main()
