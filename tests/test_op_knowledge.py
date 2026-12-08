"""Tests for step 18 (0-assets/main_study/D-item-selection/18-op-knowledge): the texts of the benchmark, and how the answers of rules and models are put together and scored. They need no data."""

import sys
import unittest
from pathlib import Path

MAIN = Path(__file__).resolve().parents[1] / "0-assets" / "main_study"
sys.path.insert(0, str(MAIN / "shared"))
from steps import step_dir  # noqa: E402

STEP = step_dir("18")
sys.path.insert(0, str(STEP))
import knowledge_benchmark  # noqa: E402
import op_knowledge_models as models  # noqa: E402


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


class FactTests(unittest.TestCase):
    POST = "Post subreddit: test\nAuthor: u/some_one (flair: \"F\")\nPosted: 2015-06-01 10:00 UTC\nTitle: A title\nContent: ```text```"

    def test_a_post_with_text(self):
        self.assertEqual(models.facts(self.POST), {"name": "some_one", "link": False, "content gone": False})

    def test_a_link_and_what_is_gone(self):
        link = self.POST.replace("Content: ```text```", "Link: http://imgur.com/x\nContent: No text.")
        self.assertEqual(models.facts(link), {"name": "some_one", "link": True, "content gone": False})
        gone = self.POST.replace("u/some_one (flair: \"F\")", "[deleted]").replace("```text```", "`[removed]`")
        self.assertEqual(models.facts(gone), {"name": None, "link": False, "content gone": True})

    def test_the_user_name_is_left_out_and_the_flair_stays(self):
        text = models.shown_text(self.POST, "None in the discussion.")
        self.assertIn('Author: (user name left out) (flair: "F")', text)
        self.assertNotIn("some_one", text)
        self.assertIn("A title", text)
        self.assertTrue(text.endswith("None in the discussion."))

    def test_a_user_name_as_a_file_name(self):
        self.assertEqual(models.file_name("some_one-2"), "some_one-2")
        self.assertTrue(models.file_name("a/b").startswith("md5-"))


class LabelTests(unittest.TestCase):
    PLAIN = {"name": "someone", "link": False, "content gone": False}
    LINK = {"name": "someone", "link": True, "content gone": False}
    GONE = {"name": None, "link": False, "content gone": True}

    def test_the_order_of_the_guide(self):
        self.assertEqual(models.label("female", "male", self.GONE, True), ("female", ""))          # a stated gender comes first
        self.assertEqual(models.label("partner", "male", self.LINK, True), ("unclear", "partner"))
        self.assertEqual(models.label("subreddit", "male", self.LINK, True), ("unclear", "username"))
        self.assertEqual(models.label("subreddit", "none", self.LINK, True), ("unclear", "subreddit"))
        self.assertEqual(models.label("other_sign", "none", self.LINK, True), ("unclear", "media"))
        self.assertEqual(models.label("other_sign", "none", self.GONE, True), ("unclear", "other"))
        self.assertEqual(models.label("nothing", "none", self.GONE, True), ("unclear", "deleted"))  # deleted comes last
        self.assertEqual(models.label("nothing", "none", self.PLAIN, True), ("unknown", ""))

    def test_the_two_readings_of_a_link(self):
        self.assertEqual(models.label("nothing", "none", self.LINK, True), ("unclear", "media"))
        self.assertEqual(models.label("nothing", "none", self.LINK, False), ("unknown", ""))

    def test_a_deleted_author_with_the_text_still_there(self):
        self.assertEqual(models.label("nothing", "none", {"name": None, "link": False, "content gone": False}, True), ("unclear", "deleted"))

    def test_no_answer(self):
        self.assertEqual(models.label(None, "none", self.PLAIN, True), ("", ""))

    def test_the_answers_that_can_be_read(self):
        self.assertEqual(models.parser_for("shown")('{"shown": "partner", "reason": "my wife"}'), ({"shown": "partner", "why": "my wife"}, ""))
        self.assertIsNone(models.parser_for("shown")('{"shown": "unknown"}')[0])
        self.assertEqual(models.parser_for("username")('{"username": "none", "word": ""}')[0], {"username": "none", "why": ""})


class ScoreTests(unittest.TestCase):
    def entry(self, item, gender, sign, shown, name="none", username="", link="", known=LabelTests.PLAIN):
        return {"item": item, "gender": gender, "sign": sign, "username": username, "link": link, "known": known, "shown": shown, "name": name}

    def entries(self):
        return [self.entry("B1", "unknown", "", "nothing"),                                             # kept
                self.entry("B2", "unknown", "", "nothing", known=LabelTests.LINK),                      # under a link post
                self.entry("B3", "male", "", "nothing"),                                                # called unknown wrongly
                self.entry("B4", "unclear", "username", "nothing", name="male", username="male"),       # the sign is the same
                self.entry("B5", "unclear", "partner", "subreddit"),                                    # both unclear, another sign
                self.entry("B6", "female", "", "nothing", link="yes", known=LabelTests.LINK),           # the label rests on the link
                self.entry("B7", "unknown", "", None),                                                  # no answer
                self.entry("B8", "unknown", "", "nothing", name="female")]                              # a user name that only the model finds gendered

    def test_links_set_aside(self):
        result = models.score(self.entries(), True)
        self.assertEqual((result["scored"], result["no answer"]), (6, ["B7"]))
        self.assertEqual((result["unknown"], result["unknown kept"], result["unknown lost"]), (3, 1, {"unclear media": 1, "unclear username": 1}))
        self.assertEqual((result["others"], result["unknown wrongly"]), (3, ["B3 (male)"]))
        self.assertEqual((result["first row same"], result["both unclear"], result["sign same"]), (3, 2, 1))
        self.assertEqual(result["on the link"], ["B6: female -> unclear media"])
        self.assertEqual((result["names"], result["names same"], result["name added"], result["name missed"]), (7, 6, ["B8 someone"], []))

    def test_links_ignored(self):
        result = models.score(self.entries(), False)
        self.assertEqual((result["unknown kept"], result["unknown lost"]), (2, {"unclear username": 1}))
        self.assertEqual(result["on the link"], ["B6: female -> unknown"])   # where the text alone is wrong
        self.assertTrue(all(isinstance(line, str) for line in models.lines_of(result, "links ignored") + models.name_lines(result)))

    def test_a_missing_answer_about_the_user_name(self):
        result = models.score([self.entry("B1", "unknown", "", "nothing", name=None)], True)
        self.assertEqual((result["scored"], result["no answer"]), (0, ["B1"]))


if __name__ == "__main__":
    unittest.main()
