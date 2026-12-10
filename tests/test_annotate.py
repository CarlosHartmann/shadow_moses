"""Tests for the annotation page (0-assets/main_study/shared/annotate.py) and the tasks of steps 18 and 19. They need no data."""

import json
import sys
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from pathlib import Path

MAIN = Path(__file__).resolve().parents[1] / "0-assets" / "main_study"
sys.path.insert(0, str(MAIN / "shared"))
import annotate  # noqa: E402
from steps import step_dir  # noqa: E402

sys.path.insert(0, str(step_dir("18")))
import annotate_knowledge  # noqa: E402

sys.path.insert(0, str(step_dir("19")))
import annotate_anaphora  # noqa: E402

FIELDS = annotate_knowledge.FIELDS


class LabelFileTests(unittest.TestCase):
    def test_round_trip_keeps_tabs_quotes_and_line_breaks(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "sub" / "labels.tsv"
            labels = {"B0002": {"gender": "unclear", "sign": "username", "username": "male", "link": "", "note": 'a "quoted"\tnote\nwith two lines'},
                      "B0001": {"gender": "female", "sign": "", "username": "", "link": "yes", "note": ""},
                      "B0003": {"gender": "", "sign": "", "username": "", "link": "", "note": ""}}
            self.assertEqual(annotate.write_labels(path, FIELDS, labels, ["B0001", "B0002", "B0003"]), 2)  # an item without any label is not written
            self.assertEqual(path.read_text().splitlines()[0], "item\tgender\tsign\tusername\tlink\tnote")
            self.assertEqual(annotate.read_labels(path, FIELDS), {item: labels[item] for item in ("B0001", "B0002")})
            self.assertFalse(list(path.parent.glob("*.tmp")))
            self.assertEqual(annotate.read_labels(Path(folder) / "none.tsv", FIELDS), {})

    def test_checked(self):
        self.assertEqual(annotate.checked(FIELDS, {"gender": "unclear", "sign": "partner", "note": "  x "}),
                         {"gender": "unclear", "sign": "partner", "username": "", "link": "", "note": "x"})
        # the sign belongs to "unclear": with another gender it is emptied; the user name is kept whatever the gender
        self.assertEqual(annotate.checked(FIELDS, {"gender": "female", "sign": "partner", "username": "male"}),
                         {"gender": "female", "sign": "", "username": "male", "link": "", "note": ""})
        for wrong in ({"gender": "man"}, {"sign": "username: male"}, {"colour": "red"}):
            with self.assertRaises(ValueError):
                annotate.checked(FIELDS, wrong)


class PageTests(unittest.TestCase):
    def test_the_page_serves_the_task_and_saves_a_label(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "labels.tsv"
            warnings = [{"when": {"gender": ["unknown"]}, "text": "a warning"}]
            task = {"title": "Test", "guide": "the guide", "fields": FIELDS, "labels": str(path), "warnings": warnings,
                    "items": [{"id": "B0001", "panes": [{"title": "The comment", "text": "OP said so", "role": "target"}]}, {"id": "B0002", "panes": []}]}
            running = annotate.server(task, port=0)
            thread = threading.Thread(target=running.serve_forever, daemon=True)
            thread.start()
            address = f"http://127.0.0.1:{running.server_address[1]}"
            try:
                self.assertIn(b"<title>Annotation</title>", urllib.request.urlopen(address + "/").read())
                state = json.loads(urllib.request.urlopen(address + "/api/task").read())
                self.assertEqual((state["title"], [item["id"] for item in state["items"]], state["labels"]), ("Test", ["B0001", "B0002"], {}))
                self.assertEqual(state["warnings"], warnings)   # the page shows them; a task without any gets an empty list

                def post(body: dict) -> dict:
                    request = urllib.request.Request(address + "/api/label", json.dumps(body).encode(), {"Content-Type": "application/json"})
                    return json.loads(urllib.request.urlopen(request).read())

                self.assertEqual(post({"item": "B0002", "values": {"gender": "unclear", "sign": "username", "username": "female"}})["saved"], 1)
                self.assertEqual(annotate.read_labels(path, FIELDS)["B0002"], {"gender": "unclear", "sign": "username", "username": "female", "link": "", "note": ""})
                for wrong in ({"item": "B0009", "values": {}}, {"item": "B0001", "values": {"gender": "man"}}):
                    with self.assertRaises(urllib.error.HTTPError):
                        post(wrong)
                self.assertEqual(list(annotate.read_labels(path, FIELDS)), ["B0002"])  # a refused label changes nothing
                self.assertEqual(json.loads(urllib.request.urlopen(address + "/api/task").read())["labels"]["B0002"]["username"], "female")
            finally:
                running.shutdown()
                running.server_close()


class TaskTests(unittest.TestCase):
    def test_knowledge_item(self):
        row = ["B0002", "test", "2015-06", "https://x", "Post subreddit: test\nAuthor: u/Some_Name (flair: \"F\")\nTitle: T", "None in the discussion.", "OP said so", None, None, None]
        item = annotate_knowledge.entry(row, "the discussion", 3)
        self.assertEqual((item["id"], item["meta"], item["link"]), ("B0002", 'r/test · 2015-06 · post by u/Some_Name (flair: "F")', "https://x"))
        self.assertEqual([(pane["title"][:12], pane.get("role")) for pane in item["panes"]],
                         [("The post", None), ("Comments of ", None), ("The comment ", "target"), ("The whole di", "folded")])
        self.assertIn("[3]", item["panes"][3]["title"])

    def test_the_sign_username_sets_the_user_name(self):
        sign = next(field for field in annotate_knowledge.FIELDS if field["name"] == "sign")
        self.assertEqual([(option.get("label"), option["sets"]) for option in sign["options"] if option["value"] == "username"],
                         [("username: male", {"username": "male"}), ("username: female", {"username": "female"})])
        keys = [option["key"] for field in annotate_knowledge.FIELDS for option in field.get("options", [])]
        self.assertEqual(len(keys), len(set(keys)))  # no key twice
        self.assertFalse(set(keys) & {"n", "g"})      # these two belong to the page

    def test_unknown_with_a_gendered_user_name_gets_a_warning(self):
        fields = {field["name"]: [option["value"] for option in field.get("options", [])] for field in annotate_knowledge.FIELDS}
        for warning in annotate_knowledge.WARNINGS:   # every warning names fields and values that the page has
            self.assertTrue(warning["text"])
            for name, values in warning["when"].items():
                self.assertLessEqual(set(values), set(fields[name]))
        self.assertIn({"gender": ["unknown"], "username": ["male", "female"]}, [warning["when"] for warning in annotate_knowledge.WARNINGS])

    def test_the_signs_and_the_link(self):
        fields = {field["name"]: field for field in annotate_knowledge.FIELDS}
        signs = [option["value"] for option in fields["sign"]["options"]]
        self.assertEqual(list(dict.fromkeys(signs)), list(annotate_knowledge.knowledge_benchmark.SIGNS))  # the order of the buttons is the order of the signs
        self.assertNotIn("others", signs)   # what other commenters say is no evidence (the author, 2026-12-07)
        self.assertEqual(signs[-1], "deleted")
        values = {"gender": "female", "link": "yes", "sign": "partner"}
        self.assertEqual(annotate.checked(annotate_knowledge.FIELDS, values), {"gender": "female", "sign": "", "username": "", "link": "yes", "note": ""})


class MarksTests(unittest.TestCase):
    FIELDS = annotate_anaphora.FIELDS

    def test_the_numbers_as_they_are_stored(self):
        self.assertEqual(annotate.marks("anaphora", "", 3), "")
        self.assertEqual(annotate.marks("anaphora", "0", 3), "0")
        self.assertEqual(annotate.marks("anaphora", "0", 0), "0")       # "none" for a comment without a word to click
        self.assertEqual(annotate.marks("anaphora", "3,1, 3", 3), "1, 3")
        self.assertEqual(annotate.marks("anaphora", "12", None), "12")  # without a limit any number is taken
        for wrong, most in (("1, x", 3), ("0, 2", 3), ("4", 3), ("1", 0), ("-1", 3), ("1.5", 3)):
            with self.assertRaises(ValueError):
                annotate.marks("anaphora", wrong, most)

    def test_checked(self):
        self.assertEqual(annotate.checked(self.FIELDS, {"anaphora": "2,1", "other": " this guy ", "note": ""}, {"anaphora": 2}),
                         {"anaphora": "1, 2", "other": "this guy", "unsure": "", "note": ""})
        self.assertEqual(annotate.checked(self.FIELDS, {"anaphora": "0", "unsure": "yes"}, {"anaphora": 2})["unsure"], "yes")
        for wrong in ({"anaphora": "3"}, {"anaphora": "1", "unsure": "maybe"}):
            with self.assertRaises(ValueError):
                annotate.checked(self.FIELDS, wrong, {"anaphora": 2})
        with self.assertRaises(ValueError):
            annotate.checked(self.FIELDS, {"anaphora": "1"}, {})  # the item has no word to click

    def test_the_page_saves_clicked_words(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "labels.tsv"
            pane = {"title": "The comment", "text": "OP said he is sure", "role": "target", "marks": "anaphora", "spans": [[8, 10]], "anchor": [0, 2]}
            task = {"title": "Test", "fields": self.FIELDS, "labels": str(path), "items": [{"id": "B0001", "panes": [pane]}, {"id": "B0002", "panes": []}]}
            running = annotate.server(task, port=0)
            threading.Thread(target=running.serve_forever, daemon=True).start()
            address = f"http://127.0.0.1:{running.server_address[1]}"
            try:
                def post(body: dict) -> dict:
                    request = urllib.request.Request(address + "/api/label", json.dumps(body).encode(), {"Content-Type": "application/json"})
                    return json.loads(urllib.request.urlopen(request).read())

                self.assertEqual(post({"item": "B0001", "values": {"anaphora": "1", "other": "the guy"}})["values"],
                                 {"anaphora": "1", "other": "the guy", "unsure": "", "note": ""})
                self.assertEqual(post({"item": "B0002", "values": {"anaphora": "0"}})["saved"], 2)
                for wrong in ({"item": "B0001", "values": {"anaphora": "2"}}, {"item": "B0002", "values": {"anaphora": "1"}}):
                    with self.assertRaises(urllib.error.HTTPError):
                        post(wrong)
                self.assertEqual(annotate.read_labels(path, self.FIELDS), {"B0001": {"anaphora": "1", "other": "the guy", "unsure": "", "note": ""},
                                                                          "B0002": {"anaphora": "0", "other": "", "unsure": "", "note": ""}})
            finally:
                running.shutdown()
                running.server_close()


class AnaphoraTaskTests(unittest.TestCase):
    ITEM = {"item": "B0002", "id": "t1_abc", "link_id": "t3_a", "subreddit": "test", "month": "2015-06", "number": 3, "parent": "the post",
            "body": "\U0001F600 He &amp; OP: he said u/Some_Name lost his keys",
            "text": "Discussion: t1_x\nPost subreddit: test\nAuthor: u/Some_Name (flair: \"F\")\nTitle: T\n\nDiscussion:\n\n[3] u/a, 2015-06-01 10:00 UTC, reply to the post:\n`x`\n"}

    def test_item(self):
        page, rows = annotate_anaphora.entry(self.ITEM, 1)
        self.assertEqual((page["id"], page["meta"], page["link"]),
                         ("B0002", 'r/test · 2015-06 · post by u/Some_Name (flair: "F")', "https://www.reddit.com/r/test/comments/a/_/abc/?context=3"))
        self.assertEqual([(pane["title"][:12], pane.get("role")) for pane in page["panes"]],
                         [("The post", None), ("What the com", None), ("The comment ", "target"), ("Other commen", None), ("The whole di", "folded")])
        self.assertEqual(page["panes"][3]["text"], "None in the discussion.")
        self.assertNotIn("Discussion:", page["panes"][0]["text"])
        target = page["panes"][2]
        body = "\U0001F600 He & OP: he said u/Some_Name lost his keys"
        self.assertEqual((target["text"], target["marks"]), (body, "anaphora"))
        # the file has the places as Python counts them; the page gets them as JavaScript counts them (the emoji takes two units)
        self.assertEqual([row[5] for row in rows], ["he", "u/Some_Name", "his"])
        self.assertEqual([body[row[3]:row[4]] for row in rows], ["he", "u/Some_Name", "his"])
        self.assertEqual([row[:3] for row in rows], [["B0002", 1, 1], ["B0002", 1, 2], ["B0002", 1, 3]])
        self.assertEqual(target["spans"], [[row[3] + 1, row[4] + 1] for row in rows])
        self.assertEqual(target["anchor"], [body.index("OP") + 1, body.index("OP") + 3])

    def test_the_writers_other_comments(self):
        discussion = ('Discussion: t1_x\nAuthor: u/P\nTitle: T\n\nContext (the comments above the discussion, only the direct chain):\n\n'
                      '[1] u/a (flair: "x, y"), 2015-06-01 10:00 UTC, reply to the post:\n`first`\n\nDiscussion:\n\n'
                      '[2] u/b, 2015-06-01 11:00 UTC, reply to [1]:\n```two\n\nlines with ``` inside```\n\n'
                      '[3] u/a (the post\'s author), 2015-06-01 12:00 UTC, reply to [2]:\n`OP said so`\n\n'
                      '[4] [deleted], time unknown, reply to a comment not shown:\n`[deleted]`\n\n'
                      '[5] u/a, 2015-06-01 13:00 UTC, reply to [4]:\n(empty)\n\nThe post\'s author, u/P, has no other comments in the thread.\n')
        comments = annotate_anaphora.comments_of(discussion)
        self.assertEqual([(comment["number"], comment["author"], comment["to"]) for comment in comments],
                         [(1, "u/a", "to the post"), (2, "u/b", "to [1]"), (3, "u/a", "to [2]"), (4, "[deleted]", "to a comment not shown"), (5, "u/a", "to [4]")])
        self.assertEqual([comment["body"] for comment in comments], ["first", "two\n\nlines with ``` inside", "OP said so", "[deleted]", "(empty)"])
        self.assertEqual(annotate_anaphora.other_comments(discussion, 3),
                         "2:\n\n[1] 2015-06-01 10:00 UTC, earlier, reply to the post:\nfirst\n\n[5] 2015-06-01 13:00 UTC, later, reply to [4]:\n(empty)")
        self.assertEqual(annotate_anaphora.other_comments(discussion, 2), "None in the discussion.")
        self.assertIn("deleted", annotate_anaphora.other_comments(discussion, 4))
        self.assertIn("not found", annotate_anaphora.other_comments(discussion, 9))

    def test_the_words_in_quoted_lines_are_pale(self):
        body = "&gt; OP said she is sure\n&gt;he agreed\n\nNo, OP thinks they &gt; he\n  &gt; and she\n&gt;!he did it!&lt;"
        page, rows = annotate_anaphora.entry(dict(self.ITEM, body=body), 1)
        self.assertEqual([row[5] for row in rows], ["she", "he", "OP", "they", "he", "she", "he"])
        self.assertEqual(page["panes"][2]["pale"], [1, 2, 6])  # ">" inside a line and ">!" (hidden text) are no quotes
        self.assertEqual(annotate_anaphora.entry(self.ITEM, 1)[0]["panes"][2]["pale"], [])

    def test_an_item_without_a_word_and_a_deleted_author(self):
        page, rows = annotate_anaphora.entry(dict(self.ITEM, body="Thanks OP!", text="Post subreddit: test\nAuthor: [deleted]\nTitle: T"), 1)
        self.assertEqual((page["panes"][2]["spans"], rows), ([], [["B0002", 1, 0, "", "", ""]]))
        self.assertEqual(annotate_anaphora.author_of("Author: [deleted]"), ("[deleted]", None))
        self.assertEqual(annotate_anaphora.author_of("Title: T"), ("", None))

    def test_the_words_on_record_do_not_change_under_a_label(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "sub" / "candidates.tsv"
            _, rows = annotate_anaphora.entry(self.ITEM, 1)
            annotate_anaphora.record(path, rows, set())
            self.assertEqual(path.read_text().splitlines()[:2], ["item\ttoken\tnumber\tstart\tend\tword", "B0002\t1\t1\t11\t13\the"])
            annotate_anaphora.record(path, rows, {"B0002"})                      # the same words: written again
            _, other = annotate_anaphora.entry(dict(self.ITEM, body="OP: he said so"), 1)
            before = path.read_text()
            with self.assertRaises(SystemExit):
                annotate_anaphora.record(path, other, {"B0002"})                 # other words under a label: refused
            self.assertEqual(path.read_text(), before)
            annotate_anaphora.record(path, other, set())                         # without a label the new words are taken
            self.assertEqual(len(annotate_anaphora.read_candidates(path)["B0002"]), 1)

    def test_fields(self):
        fields = annotate_anaphora.FIELDS
        self.assertTrue(fields[0]["marks"])  # the page counts a comment as annotated by its first field
        keys = [field["key"] for field in fields if "key" in field] + [option["key"] for field in fields for option in field.get("options", [])]
        self.assertEqual(sorted(keys), ["a", "u"])
        self.assertFalse(set(keys) & set("ngc0123456789"))  # the page's own keys

    def test_labels_from_before_the_mark_not_sure(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "labels.tsv"
            path.write_text("item\tanaphora\tother\tnote\nB0001\t1, 3\ther husband\ta note\nB0002\t0\t\t\n")
            labels = annotate.read_labels(path, annotate_anaphora.FIELDS)
            self.assertEqual(labels["B0001"], {"anaphora": "1, 3", "other": "her husband", "unsure": "", "note": "a note"})
            annotate.write_labels(path, annotate_anaphora.FIELDS, labels, ["B0001", "B0002"])
            self.assertEqual(path.read_text().splitlines(), ["item\tanaphora\tother\tunsure\tnote", "B0001\t1, 3\ther husband\t\ta note", "B0002\t0\t\t\t"])


if __name__ == "__main__":
    unittest.main()
