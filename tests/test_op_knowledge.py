"""Tests for step 17 (0-assets/main_study/D-item-selection/17-op-knowledge): the parts of the benchmark workbook that need no data."""

import sys
import unittest
from pathlib import Path

MAIN = Path(__file__).resolve().parents[1] / "0-assets" / "main_study"
sys.path.insert(0, str(MAIN / "shared"))
from steps import step_dir  # noqa: E402

STEP = step_dir("17")
sys.path.insert(0, str(STEP))
import knowledge_benchmark  # noqa: E402


class PostTests(unittest.TestCase):
    TEXT = ("Discussion: t1_abc\nPost subreddit: test\nAuthor: u/someone (flair: \"F\")\nTitle: A title\nContent: `text`\n\n"
            "Context (the comments above the discussion, only the direct chain):\n\n[1] u/a, 2015-06-01 10:00 UTC, reply to the post:\n`x`\n\n"
            "Discussion:\n\n[2] u/b, 2015-06-01 10:05 UTC, reply to [1]:\n`y`\n")

    def test_the_post_without_the_comments(self):
        self.assertEqual(knowledge_benchmark.post_part(self.TEXT),
                         "Post subreddit: test\nAuthor: u/someone (flair: \"F\")\nTitle: A title\nContent: `text`")

    def test_a_discussion_without_context(self):
        text = self.TEXT.replace(self.TEXT[self.TEXT.index("Context ("):self.TEXT.index("Discussion:\n\n[2]")], "")
        self.assertTrue(knowledge_benchmark.post_part(text).endswith("Content: `text`"))


class EarlierTests(unittest.TestCase):
    COMMENTS = [(1, "poster", 100, "first &amp; early"), (2, "other", 150, "not theirs"), (3, "poster", 300, "too late"), (4, "poster", 50, "earliest")]

    def test_only_the_authors_earlier_comments_in_time_order(self):
        text = knowledge_benchmark.earlier(self.COMMENTS, "poster", 200)
        self.assertTrue(text.startswith("2:\n\n[4] 1970-01-01 00:00 UTC: earliest\n\n[1] 1970-01-01 00:01 UTC: first & early"))
        self.assertNotIn("too late", text)
        self.assertNotIn("not theirs", text)

    def test_the_comment_itself_and_later_ones_are_left_out(self):
        self.assertEqual(knowledge_benchmark.earlier(self.COMMENTS, "poster", 50), "None in the discussion.")

    def test_a_deleted_author(self):
        self.assertIn("deleted", knowledge_benchmark.earlier(self.COMMENTS, "[deleted]", 200))
        self.assertIn("deleted", knowledge_benchmark.earlier(self.COMMENTS, None, 200))


if __name__ == "__main__":
    unittest.main()
