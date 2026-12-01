import sys
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path

import duckdb
import pyarrow as pa
import pyarrow.parquet as pq

MAIN = Path(__file__).resolve().parents[1] / "0-assets" / "main_study"
sys.path.insert(0, str(MAIN / "shared"))
from steps import step_dir  # noqa: E402
sys.path.insert(0, str(step_dir("12")))

import find_display_discussions as display  # noqa: E402

IN_2016 = int(datetime(2016, 3, 1, tzinfo=timezone.utc).timestamp())
IN_2014 = int(datetime(2014, 3, 1, tzinfo=timezone.utc).timestamp())


def base36(number: int) -> str:
    digits = ""
    while number:
        number, digit = divmod(number, 36)
        digits = "0123456789abcdefghijklmnopqrstuvwxyz"[digit] + digits
    return digits


class FamilyTests(unittest.TestCase):
    def test_family_of_a_group(self):
        self.assertEqual([display.family_of(group) for group in ("age", "age_Z", "gender_male", "gender_political_progressive",
                                                                 "political_conservative", "baseline")],
                         ["age", "age", "gender", "gender_political", "political", None])

    def test_users_per_family(self):
        rows = display.user_rows([{"author": "ann", "groups": ["gender_female", "age_Z", "age_young"]}, {"author": "bob", "groups": ["baseline"]}])
        self.assertEqual(rows, [{"author": "ann", "family": "gender", "groups": ["gender_female"]},
                                {"author": "ann", "family": "age", "groups": ["age_Z", "age_young"]}])

    def test_what_a_flair_shows(self):
        relevant = {"gender_female": {("askwomen", "♀")}, "age": {("teenagers", "16")}}
        lists = {"gender_female": {"askwomen"}, "age": {"teenagers"}}
        rows = display.flair_rows([("AskWomen", " ♀ "), ("AskWomen", "Mod"), ("teenagers", "16"), ("AskReddit", "♀")], relevant, lists)
        self.assertEqual([(row["subreddit"], row["family"], row["shown"]) for row in rows],
                         [("AskWomen", "gender", "gender_female"), ("teenagers", "age", "age")])


class LevelTests(unittest.TestCase):
    def test_levels_of_comments(self):
        comments = [  # id, author, subreddit, flair, created
            (101, "Ann", "AskWomen", "♀", IN_2016),        # level 1: her flair is on the comment
            (102, "ann", "AskReddit", None, IN_2016),      # level 2: no flair, a subreddit of no group
            (103, "ann", "AskWomen", None, IN_2016),       # neither: the subreddit of the flair, without it
            (104, "ann", "AskMen", "Male", IN_2016),       # neither: a flair of the other group
            (105, "ann", "AskReddit", None, IN_2014),      # before June 2015
            (106, "bob", "AskReddit", None, IN_2016),      # no group
            (107, "ann", "teenagers", None, IN_2016),      # neither: a subreddit of another family's group
            (108, "ann", "AskReddit", None, IN_2016),      # not shown in a discussion
            (109, "cat", "AskReddit", "\u200b", IN_2016),  # level 2 only: cat never shows her flair
        ]
        with tempfile.TemporaryDirectory() as folder:
            folder = Path(folder)
            pq.write_table(pa.table({"id": [c[0] for c in comments], "author": [c[1] for c in comments],
                                     "subreddit": [c[2] for c in comments], "flair_text": pa.array([c[3] for c in comments], pa.string()),
                                     "created_utc": [c[4] for c in comments], "link_id": [900 + c[0] % 2 for c in comments]}),
                           folder / "texts.parquet")
            shown = lambda *ids: [f"t1_{base36(number)}" for number in ids]  # noqa: E731
            pq.write_table(pa.table({"discussion_id": ["t1_a", "t1_b"], "link_id": ["t3_x", "t3_y"], "subreddit": ["AskWomen", "AskReddit"],
                                     "comment_ids": [shown(101, 103, 104, 107), shown(102, 105, 106, 109, 101)]}), folder / "discussions.parquet")
            pq.write_table(pa.table({"id": [102, 103]}), folder / "op_ids.parquet")
            users = [{"author": "ann", "family": "gender", "groups": ["gender_female"]},
                     {"author": "cat", "family": "gender", "groups": ["gender_female"]}]
            relevant = {"gender_female": {("askwomen", "♀")}, "gender_male": {("askmen", "Male")}, "age": {("teenagers", "16")}}
            lists = {"gender_female": {"askwomen"}, "gender_male": {"askmen"}, "age": {"teenagers"}}
            con = duckdb.connect()
            display.build(con, str(folder / "texts.parquet"), str(folder / "discussions.parquet"), str(folder / "op_ids.parquet"),
                          users, relevant, lists, display.START, folder / "out")
            rows = con.execute("SELECT id, author, level, flair, with_op, both_levels, discussion_ids FROM display_comments ORDER BY id").fetchall()
            self.assertEqual(rows, [(f"t1_{base36(101)}", "ann", 1, "♀", False, True, ["t1_a", "t1_b"]),
                                    (f"t1_{base36(102)}", "ann", 2, None, True, True, ["t1_b"]),
                                    (f"t1_{base36(109)}", "cat", 2, None, False, False, ["t1_b"])])
            places = dict(con.execute("SELECT id, place FROM levels").fetchall())
            self.assertEqual((places[103], places[104], places[107]),
                             ("group subreddit without the flair", "flair of the other group", "group subreddit without the flair"))
            self.assertEqual(con.execute("SELECT discussion_id, level, comments, comments_with_op, users FROM display_discussions "
                                         "ORDER BY 1, 2").fetchall(), [("t1_a", 1, 1, 0, 1), ("t1_b", 1, 1, 0, 1), ("t1_b", 2, 2, 1, 2)])
            self.assertTrue((folder / "out" / "display_comments.parquet").exists())
            self.assertGreater(len(display.summary(con, display.START)), 10)


if __name__ == "__main__":
    unittest.main()
