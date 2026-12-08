import sys
import unittest
from collections import Counter
from pathlib import Path

MAIN = Path(__file__).resolve().parents[1] / "0-assets" / "main_study"
sys.path.insert(0, str(MAIN / "shared"))
from steps import step_dir  # noqa: E402

sys.path.insert(0, str(step_dir("08")))

import classify_users  # noqa: E402
import evaluate_tests  # noqa: E402

decide = classify_users.decide


class DecideTests(unittest.TestCase):
    def test_no_claim_and_claims_that_decide_nothing(self):
        self.assertEqual(decide({}), ("ambiguous", "none"))
        self.assertEqual(decide({"residence:ENG": 5}), ("ambiguous", "insufficient"))

    def test_an_explicit_statement_about_english_decides(self):
        self.assertEqual(decide({"en_l1": 1}), ("L1", "explicit"))
        self.assertEqual(decide({"mono": 1, "nn_unspec": 1}), ("L1", "explicit"))
        self.assertEqual(decide({"en_l2": 1, "origin:NON": 1}), ("L2", "explicit"))

    def test_statements_for_both_sides_are_a_conflict(self):
        self.assertEqual(decide({"en_l1": 1, "en_l2": 1}), ("ambiguous", "conflict"))
        self.assertEqual(decide({"en_l2": 2, "child_en": 1}), ("ambiguous", "conflict"))

    def test_one_statement_against_two_english_origins_is_a_conflict(self):
        self.assertEqual(decide({"en_l2": 1, "origin:ENG": 2}), ("ambiguous", "conflict"))
        self.assertEqual(decide({"en_l2": 1, "origin:ENG": 2, "origin:NON": 1}), ("L2", "explicit"))

    def test_not_a_native_speaker_without_a_language(self):
        self.assertEqual(decide({"nn_unspec": 1, "residence:ENG": 1}), ("ambiguous", "unspecified"))
        self.assertEqual(decide({"nn_unspec": 1}), ("L2", "explicit"))

    def test_another_native_language(self):
        self.assertEqual(decide({"other_l1": 1}), ("L2", "other_l1"))
        self.assertEqual(decide({"other_l1": 1, "origin:ENG": 1}), ("ambiguous", "heritage"))
        self.assertEqual(decide({"other_l1": 1, "residence:ENG": 1}), ("ambiguous", "heritage"))
        self.assertEqual(decide({"other_l1": 1, "residence:ENG": 1, "origin:NON": 1}), ("L2", "other_l1"))

    def test_a_foreign_origin_gives_l2_unless_the_user_lives_among_english_speakers(self):
        self.assertEqual(decide({"origin:NON": 1}), ("L2", "origin"))
        self.assertEqual(decide({"nation:NON": 1}), ("ambiguous", "insufficient"))
        self.assertEqual(decide({"nation:NON": 2}), ("L2", "origin"))
        self.assertEqual(decide({"nation:NON": 2, "residence:ENG": 1}), ("ambiguous", "heritage"))

    def test_residence_alone_never_gives_l1(self):
        self.assertEqual(decide({"residence:ENG": 9, "flair_place:ENG": 1}), ("ambiguous", "insufficient"))

    def test_an_english_origin_gives_l1_but_one_nationality_statement_does_not(self):
        self.assertEqual(decide({"origin:ENG": 1}), ("L1", "origin"))
        self.assertEqual(decide({"nation:ENG": 1, "residence:ENG": 6}), ("ambiguous", "insufficient"))
        self.assertEqual(decide({"nation:ENG": 2}), ("L1", "origin"))
        self.assertEqual(decide({"origin:ENG": 1, "immigrant": 1}), ("ambiguous", "insufficient"))

    def test_canadian_nationality_does_not_count_towards_l1(self):
        self.assertEqual(decide({"nation:ENG": 2, "nation@ENG:CA": 2}), ("ambiguous", "insufficient"))
        self.assertEqual(decide({"origin:ENG": 1, "origin@ENG:CA": 1}), ("L1", "origin"))


class EvaluationTests(unittest.TestCase):
    def test_position_is_a_fraction_that_depends_on_the_case_of_the_name(self):
        self.assertTrue(0 <= evaluate_tests.position("someone") < 1)
        self.assertNotEqual(evaluate_tests.position("someone"), evaluate_tests.position("Someone"))

    def test_compare_counts_only_labelled_users_and_names_the_wrong_side(self):
        predicted = {"N1": ("L1", "explicit"), "N2": ("L1", "origin"), "N3": ("L2", "origin"), "N4": ("ambiguous", "none")}
        annotated = {"N1": "L1", "N2": "ambiguous", "N3": "L1", "N4": "L2"}
        result = evaluate_tests.compare(predicted, annotated)
        self.assertEqual(result["cells"], {("L1", "explicit"): (1, 1), ("L1", "origin"): (0, 1), ("L2", "origin"): (0, 1)})
        self.assertEqual(result["wrong_side"], ["N3"])

    def test_weighted_precision_follows_the_bases_of_the_slice(self):
        cells = {("L1", "explicit"): (12, 12), ("L1", "origin"): (10, 11), ("L2", "explicit"): (11, 12)}
        weights = Counter({("L1", "explicit"): 100, ("L1", "origin"): 900, ("L2", "explicit"): 500})
        self.assertAlmostEqual(evaluate_tests.weighted(cells, weights, "L1"), (100 + 900 * 10 / 11) / 1000)
        self.assertAlmostEqual(evaluate_tests.weighted(cells, weights, "L2"), 11 / 12)
        self.assertAlmostEqual(evaluate_tests.weighted(cells, weights), (100 + 900 * 10 / 11 + 500 * 11 / 12) / 1500)

    def test_no_weighted_precision_for_a_basis_the_slice_does_not_have(self):
        cells = {("L1", "residence"): (6, 20), ("L1", "explicit"): (20, 20)}
        self.assertIsNone(evaluate_tests.weighted(cells, Counter({("L1", "explicit"): 100}), "L1"))


if __name__ == "__main__":
    unittest.main()
