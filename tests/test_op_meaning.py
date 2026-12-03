"""Tests for step 16 (0-assets/main_study/D-item-selection/16-op-meaning): the rules and the benchmark workbook; they need no data."""

import sys
import tempfile
import unittest
from pathlib import Path

from openpyxl import load_workbook

MAIN = Path(__file__).resolve().parents[1] / "0-assets" / "main_study"
sys.path.insert(0, str(MAIN / "shared"))
from steps import step_dir  # noqa: E402

STEP = step_dir("16")
sys.path.insert(0, str(STEP))
import benchmark_labels  # noqa: E402
import benchmark_sample  # noqa: E402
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


if __name__ == "__main__":
    unittest.main()
