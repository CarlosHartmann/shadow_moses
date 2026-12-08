"""Tests for step 17 (0-assets/main_study/D-item-selection/17-op-meaning): the rules, the benchmark workbook and the scoring of language models; they need no data."""

import sys
import tempfile
import unittest
from pathlib import Path

from openpyxl import load_workbook

MAIN = Path(__file__).resolve().parents[1] / "0-assets" / "main_study"
sys.path.insert(0, str(MAIN / "shared"))
from steps import step_dir  # noqa: E402

STEP = step_dir("17")
sys.path.insert(0, str(STEP))
import benchmark_labels  # noqa: E402
import benchmark_sample  # noqa: E402
import op_meaning_models  # noqa: E402
import op_sense  # noqa: E402


class SenseTests(unittest.TestCase):
    def senses(self, text):
        return op_sense.senses(text)

    def test_poster(self):
        for text in ("OP is an idiot.", "Thanks OP!", "I agree with OP's point.", "Not OP, but I had the same problem.",
                     "I'm not OP.", "Good luck with that OP.", "I feel this too OP! Hang in there.", "So OP, where did you buy it?",
                     "Really OP? Two hours?", "the non-OP dude was wrong", "You are OP now.", "Why is OP using it?",
                     "OP 100% did not tell his nephew.", "the villain here, not OP."):
            self.assertEqual(self.senses(text), ["poster"], text)

    def test_overpowered(self):
        for text in ("That card is way too OP.", "Miniguns are pretty OP.", "AA is OP as fuck.", "the most OP weapon in the game",
                     "She's so OP I managed to win.", "Odin is OP, nerf him.", "buffing it would make it OP. Totally OP.", "Way too OP."):
            self.assertTrue(all(sense == "overpowered" for sense in self.senses(text)), text)

    def test_a_bare_link_needs_a_word_of_games(self):
        self.assertEqual(self.senses("it would make it OP."), ["poster"])  # read as a person unless the comment speaks of a game
        self.assertEqual(self.senses("The nerf would make it OP."), ["overpowered"])
        self.assertEqual(self.senses("I think you are OP, nerf incoming."), ["poster"])  # "you are OP" is said to a person

    def test_post(self):
        for text in ("As it says in the OP, he left.", "I edited my OP to say so.", "Please reread the OP.", "You said so in your OP."):
            self.assertEqual(self.senses(text), ["post"], text)

    def test_other(self):
        for text in ("a new CO-OP mode", "I spy an OP-1", "the second OP and ED are great", "I love this OP song", "pre-OP trans men"):
            self.assertEqual(self.senses(text), ["other"], text)

    def test_one_sense_per_token(self):
        self.assertEqual(self.senses("OP, that build is totally OP, as you say in the OP."), ["poster", "overpowered", "post"])


class BenchmarkTests(unittest.TestCase):
    ITEM = {"item": "B0001", "id": "t1_abc", "link_id": "t3_xyz", "discussion_id": "t1_abc", "number": 2, "subreddit": "test", "month": "2015-06",
            "tokens": 2, "title": "=A title", "parent": "the post", "body": "Thanks OP &amp; co. The OPs agree, OP-ED too.", "text": "the discussion"}

    def test_highlight_marks_one_token(self):
        self.assertEqual(benchmark_sample.highlight("OP said OP's dog is OP.", 2), "OP said [[OP]]'s dog is OP.")

    def test_one_row_per_token(self):
        first, second = benchmark_sample.rows(self.ITEM)
        self.assertEqual(first[:4], ["B0001", "1 of 2", "test", "2015-06"])
        self.assertEqual(first[4], "https://www.reddit.com/r/test/comments/xyz/_/abc/?context=3")
        self.assertEqual(first[7], "Thanks [[OP]] & co. The OPs agree, OP-ED too.")
        self.assertEqual(second[7], "Thanks OP & co. The OPs agree, [[OP]]-ED too.")
        self.assertEqual(first[8:], [None, None])  # the author's columns are empty: nobody's answer is shown

    def test_workbook(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "book.xlsx"
            self.assertEqual(benchmark_sample.write([self.ITEM], path), 2)
            book = load_workbook(path)
            sheet = book["tokens"]
            self.assertEqual([cell.value for cell in sheet[1]], benchmark_sample.HEADERS)
            self.assertEqual((sheet["A3"].value, sheet["G2"].value, sheet["G2"].data_type), (2, "=A title", "s"))
            self.assertEqual(str(sheet.data_validations.dataValidation[0].sqref), "J2:J3")
            self.assertIn("unclear,not_english", sheet.data_validations.dataValidation[0].formula1)
            self.assertEqual(book["texts"]["C2"].value, 2)
            self.assertIn("poster", book["guide"]["A7"].value)

    def test_the_sample_is_kept_on_record(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "sample.tsv"
            self.assertEqual(benchmark_sample.read_key(path), [])  # no record yet: the sample is drawn
            benchmark_sample.write_key(path, [self.ITEM])
            self.assertEqual(benchmark_sample.read_key(path), [("t1_abc", "t3_xyz", "t1_abc", "test", "2015-06")])
            self.assertEqual(path.read_text().splitlines()[0], "item\tid\tlink_id\tdiscussion_id\tsubreddit\tmonth")

    def test_clean(self):
        self.assertEqual(benchmark_sample.clean("a &gt; b\x0b"), "a > b")



class LabelTests(unittest.TestCase):
    def test_which_comments_go_on(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "book.xlsx"
            items = [dict(BenchmarkTests.ITEM, item=name, tokens=tokens, body=" ".join(["OP"] * tokens))
                     for name, tokens in (("B0001", 2), ("B0002", 1), ("B0003", 1), ("B0004", 2), ("B0005", 1))]
            benchmark_sample.write(items, path)
            book = load_workbook(path)
            sheet = book["tokens"]
            for row, (meaning, note) in enumerate((("overpowered", None), ("poster", None), ("post", None), ("other", "Not English, I think"),
                                                   ("poster", None), (None, None), (None, None)), start=2):
                sheet.cell(row, 10).value, sheet.cell(row, 11).value = meaning, note
            book.save(path)
            labels = benchmark_labels.read(path)
            self.assertEqual(labels["B0001"], {"meanings": ["overpowered", "poster"], "not_english": False})
            self.assertTrue(labels["B0003"]["not_english"])
            # B0001: its second token is the first that means the poster. B0002 has no poster, B0003 is not English,
            # B0004 is not labelled completely, B0005 not at all.
            self.assertEqual(benchmark_labels.passing(labels), {"B0001": 2})

class ModelTests(unittest.TestCase):
    def test_tokens_are_marked_in_order(self):
        self.assertEqual(op_meaning_models.marked("OP is right. OP's dog, though, is OP; the op is not."),
                         "[[OP1]] is right. [[OP2]]'s dog, though, is [[OP3]]; the op is not.")
        self.assertEqual(op_meaning_models.marked("nothing here"), "nothing here")

    def test_the_rules_decide_what_is_sent(self):
        self.assertTrue(op_meaning_models.passes_rules("Thanks OP!"))
        self.assertTrue(op_meaning_models.passes_rules("That card is so OP. Thanks OP!"))
        self.assertFalse(op_meaning_models.passes_rules("That card is so OP."))

    def test_request(self):
        text = op_meaning_models.request_text({"text": "Discussion: x\n[4] u/a: `Thanks OP &amp; OP's dog`", "number": 4, "body": "Thanks OP &amp; OP's dog"})
        self.assertTrue(text.startswith("Discussion: x"))
        self.assertIn("comment [4] of this discussion", text)
        self.assertIn("its 2 tokens marked", text)
        self.assertTrue(text.endswith("Thanks [[OP1]] & [[OP2]]'s dog"))
        self.assertIn("its 1 token marked", op_meaning_models.request_text({"text": "", "number": 1, "body": "OP?"}))

    def test_answers(self):
        self.assertEqual(op_meaning_models.parse('{"meanings": ["poster", "post"]}'), ({"meanings": ["poster", "post"]}, ""))
        self.assertEqual(op_meaning_models.parse('I think: {"meanings": ["other_person"]}')[0], {"meanings": ["other_person"]})
        for answer in ("", "poster", '{"meanings": []}', '{"meanings": ["the poster"]}', '{"meanings": "poster"}'):
            self.assertIsNone(op_meaning_models.parse(answer)[0], answer)

    def test_which_comments_are_scored(self):
        items = [{"item": name, "id": f"t1_{name}", "body": body} for name, body in (
            ("B1", "Thanks OP!"), ("B2", "That card is so OP."), ("B3", "Thanks OP!"), ("B4", "Thanks OP!"), ("B5", "Thanks OP!"), ("B6", "Thanks OP!"))]
        labels = {"B1": {"meanings": ["poster"], "not_english": False}, "B2": {"meanings": ["overpowered"], "not_english": False},
                  "B3": {"meanings": ["poster"], "not_english": True}, "B4": {"meanings": [None], "not_english": False},
                  "B5": {"meanings": ["poster"], "not_english": False}}
        usable = op_meaning_models.benchmark(items, labels, {"t1_B1", "t1_B2", "t1_B3", "t1_B4", "t1_B6"})
        # B3 is not English, B4 has no label, B5 is no longer a target comment, B6 was never labelled.
        self.assertEqual([(item["item"], item["gold"], item["sent"]) for item in usable], [("B1", ["poster"], True), ("B2", ["overpowered"], False)])

    def test_the_reserve_is_what_has_no_label(self):
        items = [{"item": name, "id": f"t1_{name}", "body": body} for name, body in (
            ("B1", "Thanks OP!"), ("B2", "Thanks OP!"), ("B3", "That card is so OP."), ("B4", "Thanks OP!"), ("B5", "OP and OP"))]
        labels = {"B1": {"meanings": ["poster"], "not_english": False}, "B2": {"meanings": [None], "not_english": False},
                  "B5": {"meanings": [None, "poster"], "not_english": False}}
        # B1 is labelled, B5 in part; B4 is no target comment; B2 (a row without a label) and B3 (no row) are the reserve.
        self.assertEqual([(item["item"], item["sent"]) for item in op_meaning_models.reserve(items, labels, {"t1_B1", "t1_B2", "t1_B3", "t1_B5"})],
                         [("B2", True), ("B3", False)])

    def test_first_poster(self):
        self.assertEqual(op_meaning_models.first_poster(["post", "poster", "poster"]), 2)
        self.assertEqual(op_meaning_models.first_poster(["post"]), 0)
        self.assertEqual(op_meaning_models.first_poster(None), 0)

    def test_score(self):
        def item(name, gold, sent=True):
            return {"item": name, "gold": gold, "sent": sent}

        def record(*meanings):
            return {"parsed": {"meanings": list(meanings)}}

        usable = [item("same", ["poster", "post"]), item("dropped", ["poster"]), item("later", ["poster", "poster"]),
                  item("kept", ["other_person"]), item("found", ["other_person"]), item("rules", ["overpowered"], sent=False),
                  item("short", ["poster", "poster"]), item("unread", ["poster"]), item("missing", ["post"])]
        records = {"same": record("poster", "post"), "dropped": record("other_person"), "later": record("post", "poster"),
                   "kept": record("poster"), "found": record("other_person"), "short": record("poster"), "unread": {"parsed": None},
                   "rules": record("poster")}  # an answer for a comment that was not sent counts for nothing
        result = op_meaning_models.score(usable, records)
        self.assertEqual((result["sent"], result["answered"], result["dropped by the rules"]), (8, 7, 1))
        self.assertEqual(result["unusable"], ["short", "unread", "missing"])
        self.assertEqual((result["tokens"], result["tokens same"]), (7, 4))
        self.assertEqual(result["differences"], {"poster -> other_person": 1, "poster -> post": 1, "other_person -> poster": 1})
        self.assertEqual((result["poster comments"], result["other comments"]), (5, 4))
        self.assertEqual(result["dropped wrongly"], ["dropped", "short", "unread"])
        self.assertEqual(result["other first token"], ["later"])
        self.assertEqual(result["kept wrongly"], ["kept"])
        self.assertEqual((result["other_person tokens"], result["other_person found"]), (2, 1))

    def test_usage(self):
        used = op_meaning_models.usage({"a": {"prompt_tokens": 1000, "completion_tokens": 20, "reasoning_tokens": 10, "cost": 0.002, "seconds": 1.0},
                                        "b": {"prompt_tokens": 3000, "completion_tokens": 40, "reasoning_tokens": None, "cost": 0.004, "seconds": 2.0},
                                        "c": {"prompt_tokens": None}})
        self.assertEqual((used["prompt tokens"], used["answer tokens"], used["reasoning tokens"], used["seconds"]), (2000, 30, 5, 1.5))
        self.assertAlmostEqual(used["dollars per 1,000"], 3.0)

    def test_prompt_mark(self):
        self.assertRegex(op_meaning_models.prompt_mark("one wording"), r"^prompt-[0-9a-f]{8}$")
        self.assertNotEqual(op_meaning_models.prompt_mark("one wording"), op_meaning_models.prompt_mark("another wording"))


if __name__ == "__main__":
    unittest.main()
