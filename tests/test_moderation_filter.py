"""Tests for step 14 (0-assets/main_study/D-item-selection/14-moderation-filter): the patterns and rules of the first
stage, what is kept of the endpoint's answers, and which comments pass. They need no data and no service."""

import sys
import tempfile
import unittest
from pathlib import Path

import duckdb
import pyarrow as pa
import pyarrow.parquet as pq

MAIN = Path(__file__).resolve().parents[1] / "0-assets" / "main_study"
sys.path.insert(0, str(MAIN / "shared"))
from steps import step_dir  # noqa: E402

sys.path.insert(0, str(step_dir("14")))
import local_screen  # noqa: E402
import moderation  # noqa: E402
import screened_comments  # noqa: E402

FAR = " and so on" * 20  # 200 characters: farther than CLOSE, nearer than WIDE
TEXTS = {
    "t1_close": "She is 16 and they had sex, he says.",
    "t1_wide": "They had sex." + FAR + " My kids were at school.",
    "t1_far": "They had sex." + FAR * 3 + " My kids were at school.",
    "t1_adult": "We had sex and it was fine. I am 34.",
    "t1_age": "My 14 year old plays football and I'm proud.",
    "t1_teen_explicit": "lol that is so nsfw",
    "t1_teen_marked": "nothing to see here",
    "t1_marked_age": "A long story. I was 15 then. Nothing else.",
    "t1_abuse": "He was molested as a child and never told anybody.",
}
SUBREDDITS = {"t1_teen_explicit": "teenagers", "t1_teen_marked": "AskTeenGirls"}
OVER_18 = {"t1_teen_marked", "t1_marked_age", "t1_adult"}


class PatternTests(unittest.TestCase):
    def matches(self, sql: str, text: str) -> bool:
        return duckdb.execute(f"SELECT {sql} FROM (SELECT ? AS text)", [text]).fetchone()[0]

    def test_words(self):
        self.assertTrue(self.matches(local_screen.has(local_screen.EXPLICIT), "They HAD SEX."))
        self.assertFalse(self.matches(local_screen.has(local_screen.EXPLICIT), "Essex and Sussex are counties, and the cockpit is small."))
        for text in ("I'm 15", "(16F)", "[m17]", "a 12 year old", "she is only 13.", "was 17,"):
            self.assertTrue(self.matches(local_screen.has(local_screen.AGE), text), text)
        for text in ("I'm 25", "(26F)", "a 30 year old", "17 people came", "in 2015"):
            self.assertFalse(self.matches(local_screen.has(local_screen.AGE), text), text)

    def test_near_works_in_both_orders_and_respects_the_distance(self):
        near = local_screen.near(local_screen.EXPLICIT, local_screen.AGE, 30)
        self.assertTrue(self.matches(near, "They had sex when she was 16."))
        self.assertTrue(self.matches(near, "She was 16 when they had sex."))
        self.assertFalse(self.matches(near, "They had sex. " + "x" * 40 + " She was 16."))

    def test_teen_subreddits(self):
        is_teen = lambda name: duckdb.execute(f"SELECT {local_screen.teen_subreddit('s')} FROM (SELECT ? AS s)", [name]).fetchone()[0]  # noqa: E731
        for name in ("teenagers", "AskTeenGirls", "LGBTeens", "askteenboys"):
            self.assertTrue(is_teen(name), name)
        for name in ("TeenMomOGandTeenMom2", "seventeen", "canteen", "AskReddit"):
            self.assertFalse(is_teen(name), name)


class ScanTests(unittest.TestCase):
    def test_rules_and_candidates(self):
        with tempfile.TemporaryDirectory() as name:
            folder = Path(name)
            ids = list(TEXTS)
            pq.write_table(pa.table({"id": [i.replace("t1_", "t1_c") for i in ids], "discussion_ids": [[i] for i in ids],
                                     "subreddit": [SUBREDDITS.get(i, "AskReddit") for i in ids], "link_id": [f"t3_{n}" for n in range(len(ids))]}),
                           folder / "comments.parquet")
            pq.write_table(pa.table({"discussion_id": ids, "text": list(TEXTS.values())}), folder / "discussions.parquet")
            pq.write_table(pa.table({"id": list(range(len(ids))), "over_18": [i in OVER_18 for i in ids]}), folder / "posts.parquet")
            con = duckdb.connect()
            local_screen.scan(con, str(folder / "comments.parquet"), str(folder / "discussions.parquet"), str(folder / "posts.parquet"))
            found = {row[0]: row[1:] for row in con.execute("SELECT discussion_id, rule, candidate FROM screen").fetchall()}
            self.assertEqual(found, {
                "t1_close": ("close", False),
                "t1_wide": ("", True),                                        # near enough for stage 2, not for stage 1
                "t1_far": ("", False),
                "t1_adult": ("", False),                                      # adult content without a sign of a minor stays
                "t1_age": ("", False),
                "t1_teen_explicit": ("", True),                               # the author's decision of 2026-12-02: checked by the endpoint
                "t1_teen_marked": ("teen subreddit, adult-marked post", False),
                "t1_marked_age": ("adult-marked post, age under 18", False),
                "t1_abuse": ("", True),
            })
            lines = local_screen.summary(con)
            self.assertIn("dropped\t3\t3", lines)
            self.assertIn("candidates\t3\t3", lines)


class ModerationTests(unittest.TestCase):
    def test_pieces(self):
        self.assertEqual(moderation.pieces("abcdefg", 3), ["abc", "def", "g"])
        self.assertEqual(moderation.pieces("", 3), [""])

    def test_record(self):
        results = [{"categories": {"sexual": True, "sexual/minors": False, "sexual_minors": False, "violence": False},
                    "category_scores": {"sexual": 0.7, "sexual/minors": 0.02}},
                   {"categories": {"sexual": False, "sexual/minors": True, "sexual_minors": True, "violence": True},
                    "category_scores": {"sexual": 0.1, "sexual/minors": 0.6}}]
        self.assertEqual(moderation.record(results), {"pieces": 2, "categories": ["sexual", "sexual/minors", "violence"], "sexual_minors": 0.6,
                                                      "sexual": 0.7, "dropped": True})
        self.assertFalse(moderation.record(results[:1])["dropped"])  # sexual content alone drops nothing

    def test_summary(self):
        records = {"a": {"pieces": 1, "categories": ["sexual"], "dropped": False}, "b": {"pieces": 1, "categories": ["sexual", "sexual/minors"], "dropped": True},
                   "c": {"error": "RateLimitError"}}
        lines = moderation.summary(5, records)
        self.assertEqual(lines[:4], ["candidates: 5", "asked and answered: 2", "not yet answered: 3", "dropped (sexual/minors named): 1"])
        self.assertEqual(lines[-2:], ["sexual\t2", "sexual/minors\t1"])


class PassTests(unittest.TestCase):
    def test_which_comments_pass(self):
        with tempfile.TemporaryDirectory() as name:
            folder = Path(name)
            rows = [("t1_a", "d_free", "", False), ("t1_b", "d_local", "close", False), ("t1_c", "d_asked_bad", "", True),
                    ("t1_d", "d_asked_fine", "", True), ("t1_e", "d_waiting", "", True), ("t1_f", "d_free", "", False)]
            pq.write_table(pa.table({"id": [r[0] for r in rows], "discussion_ids": [[r[1]] for r in rows], "author": ["u"] * 6, "subreddit": ["s"] * 6,
                                     "groups": [["baseline"]] * 6, "created_utc": [6, 5, 4, 3, 2, 1]}), folder / "comments.parquet")
            screen = {r[1]: r for r in rows}
            pq.write_table(pa.table({"discussion_id": list(screen), "rule": [r[2] for r in screen.values()], "candidate": [r[3] for r in screen.values()]}),
                           folder / "screen.parquet")
            con = duckdb.connect()
            screened_comments.load(con, folder / "comments.parquet", folder / "screen.parquet", {"d_asked_bad": True, "d_asked_fine": False})
            self.assertEqual([row[0] for row in con.execute("SELECT id FROM kept").fetchall()], ["t1_f", "t1_d", "t1_a"])
            self.assertEqual(con.execute("SELECT id, stage, rule FROM out").fetchall(),
                             [("t1_b", "local", "close"), ("t1_c", "moderation", "sexual/minors"), ("t1_e", "not yet asked", "")])
            self.assertIn("Passing the screen: 3 by 1 users. Taken out: 3 (50.00%).", screened_comments.summary(con)[1])


if __name__ == "__main__":
    unittest.main()
