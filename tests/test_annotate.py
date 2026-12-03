"""Tests for the annotation page (0-assets/main_study/shared/annotate.py) and the task of step 17. They need no data."""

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

sys.path.insert(0, str(step_dir("17")))
import annotate_knowledge  # noqa: E402

FIELDS = annotate_knowledge.FIELDS


class LabelFileTests(unittest.TestCase):
    def test_round_trip_keeps_tabs_quotes_and_line_breaks(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "sub" / "labels.tsv"
            labels = {"B0002": {"gender": "unclear", "sign": "username", "username": "male", "note": 'a "quoted"\tnote\nwith two lines'},
                      "B0001": {"gender": "female", "sign": "", "username": "", "note": ""},
                      "B0003": {"gender": "", "sign": "", "username": "", "note": ""}}
            self.assertEqual(annotate.write_labels(path, FIELDS, labels, ["B0001", "B0002", "B0003"]), 2)  # an item without any label is not written
            self.assertEqual(path.read_text().splitlines()[0], "item\tgender\tsign\tusername\tnote")
            self.assertEqual(annotate.read_labels(path, FIELDS), {item: labels[item] for item in ("B0001", "B0002")})
            self.assertFalse(list(path.parent.glob("*.tmp")))
            self.assertEqual(annotate.read_labels(Path(folder) / "none.tsv", FIELDS), {})

    def test_checked(self):
        self.assertEqual(annotate.checked(FIELDS, {"gender": "unclear", "sign": "partner", "note": "  x "}),
                         {"gender": "unclear", "sign": "partner", "username": "", "note": "x"})
        # the sign belongs to "unclear": with another gender it is emptied; the user name is kept whatever the gender
        self.assertEqual(annotate.checked(FIELDS, {"gender": "female", "sign": "partner", "username": "male"}),
                         {"gender": "female", "sign": "", "username": "male", "note": ""})
        for wrong in ({"gender": "man"}, {"sign": "username: male"}, {"colour": "red"}):
            with self.assertRaises(ValueError):
                annotate.checked(FIELDS, wrong)


class PageTests(unittest.TestCase):
    def test_the_page_serves_the_task_and_saves_a_label(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "labels.tsv"
            task = {"title": "Test", "guide": "the guide", "fields": FIELDS, "labels": str(path),
                    "items": [{"id": "B0001", "panes": [{"title": "The comment", "text": "OP said so", "role": "target"}]}, {"id": "B0002", "panes": []}]}
            running = annotate.server(task, port=0)
            thread = threading.Thread(target=running.serve_forever, daemon=True)
            thread.start()
            address = f"http://127.0.0.1:{running.server_address[1]}"
            try:
                self.assertIn(b"<title>Annotation</title>", urllib.request.urlopen(address + "/").read())
                state = json.loads(urllib.request.urlopen(address + "/api/task").read())
                self.assertEqual((state["title"], [item["id"] for item in state["items"]], state["labels"]), ("Test", ["B0001", "B0002"], {}))

                def post(body: dict) -> dict:
                    request = urllib.request.Request(address + "/api/label", json.dumps(body).encode(), {"Content-Type": "application/json"})
                    return json.loads(urllib.request.urlopen(request).read())

                self.assertEqual(post({"item": "B0002", "values": {"gender": "unclear", "sign": "username", "username": "female"}})["saved"], 1)
                self.assertEqual(annotate.read_labels(path, FIELDS)["B0002"], {"gender": "unclear", "sign": "username", "username": "female", "note": ""})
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


if __name__ == "__main__":
    unittest.main()
