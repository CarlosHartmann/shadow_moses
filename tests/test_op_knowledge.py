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
import op_knowledge_links as links  # noqa: E402
import name_sample  # noqa: E402
import op_knowledge_models as models  # noqa: E402
import name_models  # noqa: E402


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

    def test_what_a_link_that_was_looked_at_adds(self):
        self.assertEqual(models.label("nothing", "none", self.LINK, False, "female"), ("female", ""))
        self.assertEqual(models.label("male", "none", self.LINK, False, "female"), ("male", ""))                  # what the text states comes first
        self.assertEqual(models.label("nothing", "male", self.LINK, False, "partner"), ("unclear", "partner"))
        self.assertEqual(models.label("nothing", "male", self.LINK, False, "not_seen"), ("unclear", "username"))
        self.assertEqual(models.label("other_sign", "none", self.LINK, False, "not_seen"), ("unclear", "media"))  # could not be looked at
        self.assertEqual(models.label("nothing", "none", self.LINK, False, "not_looked"), ("unclear", "media"))   # not looked at by the rule
        self.assertEqual(models.label("nothing", "none", self.LINK, False, "other_sign"), ("unclear", "other"))
        self.assertEqual(models.label("nothing", "none", self.LINK, False, "gone"), ("unclear", "deleted"))
        self.assertEqual(models.label("nothing", "none", self.LINK, False, "nothing"), ("unknown", ""))
        self.assertEqual(models.label("nothing", "none", self.LINK, False, None), ("unknown", ""))                # the question was not put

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

    def test_links_looked_at(self):
        answers = {"B2": "nothing", "B6": "female"}
        entries = [{**entry, "looked": answers.get(entry["item"])} for entry in self.entries()] + [
            {**self.entry("B9", "unknown", "", "nothing", known=LabelTests.LINK), "looked": ""}]            # asked, no answer
        result = models.score(entries, False, True)
        self.assertEqual((result["scored"], result["no answer"]), (7, ["B7", "B9"]))                        # B6 is scored like the others
        self.assertEqual((result["unknown"], result["unknown kept"]), (3, 2))
        self.assertEqual(result["on the link"], ["B6: female -> female"])
        self.assertEqual(result["first row same"], 5)
        self.assertIn("among them", models.lines_of(result, "links looked at", True)[-1])

    def test_a_link_is_looked_at_only_where_referred(self):
        link = LabelTests.LINK
        self.assertEqual(models.referred("nothing", "none", link, "yes", "female"), ("female", ""))
        self.assertEqual(models.referred("nothing", "none", link, "no", "female"), ("unknown", ""))           # not referred: the text decides
        self.assertEqual(models.referred("nothing", "none", link, "yes", "not_looked"), ("unclear", "media"))
        self.assertEqual(models.referred("partner", "none", link, "yes", "male"), ("unclear", "partner"))     # not unknown by the text: the link is not looked at
        self.assertEqual(models.referred("nothing", "none", link, None, "female"), ("", ""))                  # no answer on whether to look
        self.assertEqual(models.referred("nothing", "none", LabelTests.PLAIN, None, None), ("unknown", ""))   # no link
        answers = {"B2": ("yes", "nothing"), "B6": ("yes", "female"), "B5": ("yes", "male")}
        entries = [{**entry, "refer": answers.get(entry["item"], (None, None))[0], "looked": answers.get(entry["item"], (None, None))[1]} for entry in self.entries()]
        entries.append({**self.entry("B9", "unknown", "", "nothing", known=link), "refer": "no", "looked": "male"})
        result = models.score(entries, False, True, True)
        self.assertEqual((result["refer requests"], result["link requests"]), (3, ["B2", "B6"]))    # B2, B6 and B9 are unknown by the text and have a link; B9 is not referred
        self.assertEqual(result["on the link"], ["B6: female -> female"])
        self.assertEqual((result["unknown"], result["unknown kept"]), (4, 3))            # B9 stays unknown, B8 goes to the user name
        self.assertIn("2 of the question link", models.lines_of(result, "referred", True)[-1])

    def test_which_runs_are_scored_together(self):
        sonnet, terra, open_weight = "anthropic_sonnet__reasoning-low__host-anthropic", "openai_terra", "tencent_hy4__reasoning-none__host-deepinfra-fp8"
        shown = [f"{run}__prompt-aaaa1111" for run in (sonnet, terra, open_weight, "qwen_q__reasoning-low")]
        names = [f"{run}__prompt-bbbb2222" for run in (terra, open_weight, sonnet, "tencent_hy4__reasoning-low__host-deepinfra-fp8")]
        together, alone = models.paired(shown, names)
        self.assertEqual(together, [(shown[0], names[2]), (shown[1], names[0]), (shown[2], names[1])])
        self.assertEqual(alone, [f"shown/{shown[3]}", f"username/{names[3]}"])  # another reasoning is another run
        refer = ["anthropic_sonnet__prompt-cccc3333", "openai_terra__prompt-cccc3333", "tencent_hy4__reasoning-none__prompt-cccc3333", "z-ai_glm__prompt-cccc3333"]
        link = ["anthropic_sonnet__prompt-dddd4444"]
        self.assertEqual(models.selectors_for(shown[2], refer, link), [refer[0], refer[2]])  # its own, and that of the model that looks at links
        self.assertEqual(models.selectors_for(shown[0], refer, link), [refer[0]])
        self.assertEqual(models.selectors_for(shown[1], refer, []), [refer[1]])

    def test_which_user_names_are_drawn(self):
        rows = [("t1_a", "t3_1", "cats", "2015-01", "Anna_b"), ("t1_b", "t3_2", "cats", "2015-01", "[deleted]"), ("t1_c", "t3_1", "cats", "2015-02", "anna_b"),
                ("t1_d", "t3_3", "Cats", "2015-02", "kettle"), ("t1_e", "t3_4", "cats", "2015-03", "third"), ("t1_f", "t3_5", "dogs", "2015-03", "Judged"),
                ("t1_g", "t3_6", "dogs", "2015-03", "rex"), ("t1_h", "t3_7", "dogs", "2015-03", "never_reached")]
        names, passed = name_sample.choose(rows, [], 3, {"judged"}, cap=2)
        self.assertEqual([(entry["item"], entry["name"], entry["id"]) for entry in names], [("N0001", "Anna_b", "t1_a"), ("N0002", "kettle", "t1_d"), ("N0003", "rex", "t1_g")])
        self.assertEqual(dict(passed), {"the author of the post is deleted": 1, "the name is in the sample already": 1, "the subreddit has 2 names already": 1, "the name is in step 17's sample": 1})
        more, _ = name_sample.choose(rows, names, 4, {"judged"}, cap=2)   # a larger draw keeps what there is
        self.assertEqual([entry["name"] for entry in more], ["Anna_b", "kettle", "rex", "never_reached"])

    def test_the_first_pass_over_the_user_names(self):
        names = {"itsbecca": "female", "tom_h": "male", "kettle": "none", "mr_x": "none", "quiet": "none"}
        records = {"itsbecca": {"parsed": {"gendered": "maybe"}}, "tom_h": {"parsed": {"gendered": "no"}}, "kettle": {"parsed": {"gendered": "no"}},
                   "mr_x": {"parsed": {"gendered": "maybe"}}}
        result = models.first_pass(records, names)
        self.assertEqual((result["flagged"], result["found"], result["missed"], result["flagged for nothing"], result["unanswered"]), (3, 1, ["tom_h"], 2, 1))
        self.assertIn("flags 3 of 5 user names (60%; 1 of them without an answer)", models.first_pass_line("run", result))

    def test_a_missing_answer_about_the_user_name(self):
        result = models.score([self.entry("B1", "unknown", "", "nothing", name=None)], True)
        self.assertEqual((result["scored"], result["no answer"]), (0, ["B1"]))


class LinkTests(unittest.TestCase):
    POST = ("Post subreddit: test\nAuthor: u/someone\nPosted: 2015-06-01 10:00 UTC\nTitle: A title\nLink: https://i.redd.it/abc.jpg\n"
            "Content: ```see [this](https://imgur.com/a/Xy12z), https://example.org/a\\_b. and again https://i.redd.it/abc.jpg and http://d.example/4 and http://e.example/5```")

    def test_the_addresses_of_a_post(self):
        self.assertEqual(links.addresses(self.POST), ["https://i.redd.it/abc.jpg", "https://imgur.com/a/Xy12z", "https://example.org/a_b"])   # each once, at most three
        self.assertEqual(links.addresses("Post subreddit: test\nAuthor: u/someone\nTitle: A title\nContent: `text`"), [])

    def test_which_posts_are_asked_about(self):
        self.assertTrue(links.asked(LabelTests.PLAIN, ["https://i.redd.it/abc.jpg"]))
        self.assertTrue(links.asked(LabelTests.GONE, []))
        self.assertTrue(links.asked({"name": None, "link": False, "content gone": False}, []))
        self.assertFalse(links.asked(LabelTests.PLAIN, []))

    def test_which_links_are_not_looked_at(self):
        items = [{"item": "B1", "discussion": "adult"}, {"item": "B2", "discussion": "plain"}, {"item": "B3", "discussion": "missing"}]
        self.assertEqual(links.reasons_for(items, {"adult": True, "plain": False}),   # a subreddit for teenagers alone is no reason: the rule reads only the mark
                         {"B1": "the post is marked over 18", "B3": "the discussion is not in the screen of step 14"})

    def test_videos_and_pages_of_imgur(self):
        self.assertTrue(links.VIDEO.search(links.host("https://www.youtube.com/watch?v=x")))
        self.assertTrue(links.VIDEO.search(links.host("https://v.redd.it/abc")))
        self.assertFalse(links.VIDEO.search(links.host("https://i.redd.it/abc.jpg")))
        self.assertEqual(links.IMGUR_PAGE.match("/WUWy6lR").group(1), "WUWy6lR")
        self.assertEqual(links.IMGUR_PAGE.match("/a/ad01x").group(1), "ad01x")

    def test_an_image_as_it_is_sent(self):
        import io
        from PIL import Image
        big = io.BytesIO()
        Image.new("RGBA", (4000, 1000), "red").save(big, "PNG")
        sent = Image.open(io.BytesIO(links.for_sending(big.getvalue())))
        self.assertEqual((sent.format, sent.size), ("JPEG", (links.SIDE, links.SIDE // 4)))

    def test_what_is_sent(self):
        item = {"post": self.POST, "earlier": "None in the discussion.", "known": {"name": None, "link": True, "content gone": False}}
        rows = [{"address": "https://i.redd.it/abc.jpg", "kind": "image", "note": "", "file": "B1_1.jpg"},
                {"address": "https://youtu.be/x", "kind": "video", "note": "", "file": ""},
                {"address": "https://i.redd.it/old.jpg", "kind": "image", "note": "gone; copy of the Wayback Machine of 20190526", "file": "B1_3.jpg"},
                {"address": "https://i.redd.it/no.jpg", "kind": "gone", "note": "status 404", "file": ""}]
        text, files = links.what_is_sent(item, rows)
        self.assertEqual(files, ["B1_1.jpg", "B1_3.jpg"])
        self.assertIn("1. https://i.redd.it/abc.jpg: an image, attached as image 1", text)
        self.assertIn("attached as image 2 (gone; copy of the Wayback Machine of 20190526)", text)
        self.assertIn("4. https://i.redd.it/no.jpg: gone", text)
        self.assertIn("Note: the author of the post is deleted.", text)
        self.assertNotIn("u/someone", text)                                       # the user name is left out, as for the other question
        self.assertIn("The post has no address.", links.what_is_sent(item, [])[0])

    def test_the_answers_that_can_be_read(self):
        self.assertEqual(links.parse('I looked.\n{"link": "not_seen", "reason": "a video"}'), ({"link": "not_seen", "why": "a video"}, ""))
        self.assertIsNone(links.parse('{"link": "unknown"}')[0])
        response = {"output": [{"type": "reasoning", "encrypted_content": "x", "summary": []}, {"type": "openrouter:web_search", "id": "1", "action": {"query": "q"}},
                               {"type": "message", "content": [{"type": "output_text", "text": "{}"}]}]}
        answer, others = links.answer_of(response)
        self.assertEqual((answer, links.uses(others)), ("{}", 1))
        self.assertNotIn("encrypted_content", others[0])


class NameQuestionTests(unittest.TestCase):
    def test_the_authors_label_with_the_arguable_names(self):
        labels = {"N1": "male", "N2": "female", "N3": "none", "N4": "male", "N5": "arguable", "N6": ""}
        self.assertEqual(name_models.labelled(labels, {"N2", "N3"}),
                         {"N1": "male", "N2": "arguable", "N3": "none", "N4": "male", "N5": "arguable"})   # a name that is none stays none

    def test_what_the_two_answers_make_of_a_name(self):
        self.assertEqual(name_models.taken("no", "male"), "none")          # the strict answer of a name that is not flagged is not used
        self.assertEqual(name_models.taken("maybe", "female"), "female")
        self.assertEqual(name_models.taken("maybe", "unclear"), "review")
        self.assertEqual(name_models.taken("maybe", None), "review")       # no answer to the strict question: the author judges
        self.assertEqual(name_models.taken(None, "male"), "male")          # no answer of the first pass counts as flagged

    def test_the_bars(self):
        entries = [{"item": f"N{n}", "name": f"name{n}", "label": label} for n, label in enumerate(
            ["male"] * 10 + ["female"] * 4 + ["arguable"] * 6 + ["none"] * 20, 1)]
        passed = {entry["item"]: "no" if entry["label"] == "none" else "maybe" for entry in entries}
        strict = {entry["item"]: entry["label"] if entry["label"] in name_models.GENDERS else "unclear" for entry in entries}
        result = name_models.measure(entries, passed, strict)
        self.assertEqual((result["flagged"], result["found"], result["to find"], result["accepted"], result["review"]), (20, 20, 20, 14, 6))
        self.assertEqual((result["wrong"], result["clear accepted"], result["meets"]), ([], 14, True))
        passed["N1"] = passed["N15"] = "no"                                    # two of twenty missed: 90% found
        missed = name_models.measure(entries, passed, strict)
        self.assertEqual(([entry["item"] for entry in missed["missed"]], missed["found"], missed["meets"]), (["N1", "N15"], 18, False))
        passed["N1"] = passed["N15"] = "maybe"
        strict.update({"N15": "male", "N16": "female", "N21": "male"})         # two arguable names and one that is none are taken
        passed["N21"] = "maybe"
        wrong = name_models.measure(entries, passed, strict)
        self.assertEqual(([entry["item"] for entry in wrong["wrong"]], wrong["swapped"], wrong["meets"]), (["N15", "N16", "N21"], [], False))
        strict.update({"N15": "unclear", "N16": "unclear", "N21": "unclear", "N2": "female"})   # one male name taken as female
        swapped = name_models.measure(entries, passed, strict)
        self.assertEqual(([entry["item"] for entry in swapped["swapped"]], len(swapped["wrong"]), swapped["meets"]), (["N2"], 1, False))

    def test_the_halves_and_the_answers_that_can_be_read(self):
        self.assertEqual(name_models.HALVES, {"dev": (1, 500), "test": (501, 1000)})
        self.assertEqual(name_models.parser_for("name_strict")('{"gendered": "unclear", "word": ""}')[0], {"gendered": "unclear", "why": ""})
        self.assertIsNone(name_models.parser_for("name_strict")('{"gendered": "maybe"}')[0])
        self.assertIsNone(name_models.parser_for("name_pass")('{"gendered": "male"}')[0])


if __name__ == "__main__":
    unittest.main()
