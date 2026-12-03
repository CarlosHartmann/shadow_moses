"""Tests for step 18's benchmark workbook (0-assets/main_study/E-annotation/18-anaphora-annotation/anaphora_benchmark.py); they need no data."""

import sys
import unittest
from pathlib import Path

MAIN = Path(__file__).resolve().parents[1] / "0-assets" / "main_study"
sys.path.insert(0, str(MAIN / "shared"))
from steps import step_dir  # noqa: E402

STEP = step_dir("18")
sys.path.insert(0, str(STEP))
import anaphora_benchmark  # noqa: E402


class NumberedTests(unittest.TestCase):
    def numbered(self, body, author="Some_Name"):
        return anaphora_benchmark.numbered(body, author)

    def test_only_after_the_first_op(self):
        text, words = self.numbered("He told them. OP said he's sure, and OP's wife thinks they are right.")
        self.assertEqual(text, "He told them. [[OP]] said [1:he]'s sure, and [2:OP]'s wife thinks [3:they] are right.")
        self.assertEqual(words, ["he", "OP", "they"])

    def test_double_forms_are_one_candidate(self):
        text, words = self.numbered("OP: he or she lost his/her keys, (s)he and s/he and him or her.")
        self.assertEqual(words, ["he or she", "his/her", "(s)he", "s/he", "him or her"])
        self.assertIn("[1:he or she]", text)

    def test_the_user_name_and_op_in_small_letters(self):
        text, words = self.numbered("OP is right. /u/some_name knows, u/Some_Name too, Some_Name2 does not; op and the OPs and shell.")
        self.assertEqual(words, ["/u/some_name", "u/Some_Name", "op"])

    def test_no_user_name_for_a_deleted_author(self):
        self.assertEqual(self.numbered("OP and [deleted] and them.", "[deleted]")[1], ["them"])
        self.assertEqual(self.numbered("OP and them.", None)[1], ["them"])

    def test_the_first_op_that_means_the_poster_can_be_a_later_token(self):
        text, words = anaphora_benchmark.numbered("That card is OP. But OP said he likes it, and OP agrees.", "Some_Name", 2)
        self.assertEqual(text, "That card is OP. But [[OP]] said [1:he] likes it, and [2:OP] agrees.")
        self.assertEqual(anaphora_benchmark.numbered("OP said so", "x", 2), ("OP said so", []))

    def test_no_op_token(self):
        self.assertEqual(self.numbered("the OPs said he did"), ("the OPs said he did", []))

    def test_words_that_only_contain_a_pronoun(self):
        self.assertEqual(self.numbered("OP: the theme, other, shed, this, cooperate, hers")[1], ["hers"])


class RowTests(unittest.TestCase):
    def test_rows(self):
        item = {"item": "B0001", "id": "t1_abc", "link_id": "t3_a", "subreddit": "test", "month": "2015-06", "title": "T", "parent": "the post",
                "body": "OP &amp; his dog"}
        table, candidates = anaphora_benchmark.rows([item], {10: "poster"})
        self.assertEqual(candidates, 1)
        self.assertEqual(table[0][:8], ["B0001", "test", "2015-06", "https://www.reddit.com/r/test/comments/a/_/abc/?context=3", "u/poster",
                                        "T", "the post", "[[OP]] & [1:his] dog"])
        self.assertEqual(table[0][8:], [None, None, None])
        self.assertEqual(anaphora_benchmark.rows([item], {})[0][0][4], "[deleted]")


if __name__ == "__main__":
    unittest.main()
