import sys
import tempfile
import unittest
from pathlib import Path

MAIN = Path(__file__).resolve().parents[1] / "0-assets" / "main_study"
sys.path.insert(0, str(MAIN / "shared"))
from steps import step_dir  # noqa: E402

SCRIPT_DIR = step_dir("09")
sys.path.insert(0, str(SCRIPT_DIR))

import discussion_users as du  # noqa: E402


class DiscussionUsersTests(unittest.TestCase):
    def test_age_groups_come_from_the_common_span(self):
        self.assertEqual(du.age_groups({(1998, 1999), (1997, 1998)}), (["age_Z", "age_young"], (1998, 1998)))
        self.assertEqual(du.age_groups({(1960, 1961)}), (["age_boomer", "age_old"], (1960, 1961)))
        self.assertEqual(du.age_groups({(1990, 1991), (1970, 1971)}), ([], None))

    def test_relevance_follows_the_annotation_columns(self):
        self.assertTrue(du.is_relevant("gender_male", {"relevant": "X"}))
        self.assertFalse(du.is_relevant("gender_male", {"checked": "n"}))
        self.assertTrue(du.is_relevant("age", {"given_age": 34}))
        self.assertTrue(du.is_relevant("age", {"given_generation": "X"}))
        self.assertFalse(du.is_relevant("age", {"given_age": "X"}))  # the legacy marker

    def test_annotations_survive_a_rewrite(self):
        columns = {"age": ["subreddit", "flair", "given_age"], "gender_male": ["subreddit", "flair", "relevant"]}
        row = {"users": 1, "comments": 2, "first_year": 2011, "gain": 0.5, "example": "link"}
        rows_of = {group: [] for group in du.SHEET_GROUPS}
        rows_of["gender_male"] = [{"pair": ("askmen", "male"), "cells": {"relevant": "X"}, **row},
                                  {"pair": ("askmen", "ninja"), "cells": {"checked": "n"}, **row},
                                  {"pair": ("askmen", "open"), "cells": {}, **row}]
        rows_of["age"] = [{"pair": ("teenagers", "16"), "cells": {"given_age": 16}, **row}]
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "new_flairs.xlsx"
            du.write_new_flairs(path, rows_of, columns)
            kept = du.load_new_annotations(path)
        self.assertEqual(kept["gender_male"], {("askmen", "male"): {"relevant": "X"}, ("askmen", "ninja"): {"checked": "n"}})
        self.assertEqual(kept["age"], {("teenagers", "16"): {"given_age": 16}})

    def test_further_groups_and_contradictions(self):
        # a user without groups: both groups of a family give neither
        self.assertEqual(du.further_groups(set(), {"gender_male", "political_conservative"}, set()),
                         (["gender_male", "political_conservative"], [], None, []))
        self.assertEqual(du.further_groups(set(), {"gender_male", "gender_female"}, set()),
                         ([], [], None, [("gender", "admitted to both groups")]))
        # a study user gains groups of other families and an age group if they have none
        self.assertEqual(du.further_groups({"gender_male"}, {"gender_male", "political_progressive", "age"}, {(1998, 1999)}),
                         (["age_Z", "age_young", "political_progressive"], [], (1998, 1999), []))
        # a flair for the other group of a family takes away the group they have (neither is left);
        # age flairs next to an age group are not used
        added, lost, birth, conflicts = du.further_groups({"gender_male", "age_Z", "age_young"}, {"gender_female", "age"}, {(1970, 1971)})
        self.assertEqual((added, lost, birth), ([], ["gender_male"], None))
        self.assertEqual(conflicts, [("gender", "loses gender_male: a flair for gender_female in the discussions")])
        # age flairs without a common year give no age group
        self.assertEqual(du.further_groups({"gender_male"}, {"age"}, {(1990, 1991), (1970, 1971)}),
                         ([], [], None, [("age", "no common birth year (1970-1971, 1990-1991)")]))

    def test_groups_without_a_flair_on_a_study_comment_rest_on_the_rule(self):
        relevant = {"gender_female": {("askwomen", "♀")}, "gender_political_progressive": set()}
        rows = [("ann", "gender_female", "TwoXChromosomes", None),          # no flair: the rule alone
                ("bea", "gender_female", "TwoXChromosomes", None),
                ("bea", "gender_female", "AskWomen", " ♀ "),               # one flair is enough
                ("cyd", "gender_female", "AskWomen", "something else"),     # a flair, but not a relevant one
                ("dee", "gender_political_progressive", "TwoXChromosomes", None)]  # decided in step 5
        decided = {"dee": {"gender_political_progressive": ("gender_male", "gender_female")}}
        self.assertEqual(du.rule_only_groups(rows, relevant, decided), {("ann", "gender_female"), ("cyd", "gender_female")})

    def test_late_flairs_must_be_known_combinations(self):
        from openpyxl import Workbook
        known = {group: set() for group in du.SHEET_GROUPS}
        known["gender_political_conservative"] = {("tumblrinaction", "xe/xir/xirself"), ("tumblrinaction", "pizzakin")}
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "late_flairs.xlsx"
            self.assertEqual(du.load_late_flairs(path, known), {})  # no workbook, nothing late
            workbook = Workbook()
            sheet = workbook.active
            sheet.title = "gender_political_conservative"
            for row in (["subreddit", "flair", "relevant"], ["tumblrinaction", "xe/xir/xirself", "X"],
                        ["tumblrinaction", "pizzakin", None]):
                sheet.append(row)
            workbook.save(path)
            self.assertEqual(du.load_late_flairs(path, known),
                             {"gender_political_conservative": (2, {("tumblrinaction", "xe/xir/xirself")})})
            sheet.append(["tumblrinaction", "never seen in step 3", "X"])
            workbook.save(path)
            with self.assertRaises(ValueError):
                du.load_late_flairs(path, known)

if __name__ == "__main__":
    unittest.main()
