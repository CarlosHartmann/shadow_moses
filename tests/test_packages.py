"""Tests for step 16 (0-assets/main_study/D-item-selection/16-packages): the counts of what caps would leave. They need no data."""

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

sys.path.insert(0, str(step_dir("16")))
import cap_counts  # noqa: E402


class CapCountTests(unittest.TestCase):
    def table(self, folder: str) -> str:
        # ann: 8 comments in r/a (group g, L1); bob: 2 in r/b (g and h, L2); cy: 1 in r/b (baseline, ambiguous)
        rows = [(f"t1_a{place}", "ann", "a", "2015-03" if place < 6 else "2016-01", ["g"], "L1") for place in range(8)]
        rows += [(f"t1_b{place}", "bob", "b", "2015-07", ["g", "h"], "L2") for place in range(2)]
        rows += [("t1_c0", "cy", "b", "2016-02", ["baseline"], "ambiguous")]
        path = str(Path(folder) / "targets.parquet")
        pq.write_table(pa.table({name: [row[place] for row in rows] for place, name in enumerate(("id", "author", "subreddit", "month", "groups", "language"))}), path)
        return path

    def test_groups(self):
        with tempfile.TemporaryDirectory() as folder:
            con = duckdb.connect()
            cap_counts.load(con, self.table(folder))
            rows = {row[0]: row[1:] for row in cap_counts.groups(con)}
        self.assertEqual(sorted(rows), ["L1", "L2", "baseline", "g", "h"])  # a comment counts in every group of its author; "ambiguous" is no group
        # g: 10 comments, 2 users, 2 subreddits; the heaviest user has 8, which is also the heaviest 1% (at least one user); r/a has 80%
        self.assertEqual(list(rows["g"][:7]), [10, 2, 2, 8, 0.8, "a", 0.8])
        self.assertEqual(list(rows["g"][7:12]), [2, 5, 7, 10, 10])          # at most 1, 3, 5, 10, 20 per user
        # after a cap of 5 per user 7 are left (5 in r/a, 2 in r/b); no subreddit above 5%, 10%, 20% of 7: 0.35 + 0.35, 0.7 + 0.7, 1.4 + 1.4
        self.assertEqual(list(rows["g"][12:]), [1, 1, 3])
        self.assertEqual(list(rows["h"][:3]), [2, 1, 1])
        self.assertEqual(list(rows["L1"][:2]), [8, 1])

    def test_years(self):
        with tempfile.TemporaryDirectory() as folder:
            con = duckdb.connect()
            cap_counts.load(con, self.table(folder))
            rows = {(row[0], row[1]): row[2:] for row in cap_counts.years(con, 5, 0.5)}
        self.assertEqual(rows[("g", "2015")][0], 8)   # 6 of ann, 2 of bob
        self.assertEqual(rows[("g", "2016")][0], 2)
        # ann keeps 5 of her 8 comments, wherever in the two years the order puts them; bob keeps both
        self.assertEqual(rows[("baseline", "2016")], (1, 1))
        self.assertLessEqual(sum(row[1] for key, row in rows.items() if key[0] == "L1"), 5)

    def test_a_cap_per_user_and_year(self):
        with tempfile.TemporaryDirectory() as folder:
            con = duckdb.connect()
            cap_counts.load(con, self.table(folder))
            rows = {(row[0], row[1]): row[2:] for row in cap_counts.user_years(con, (1, 3))}
        # g in 2015: 6 comments of ann and 2 of bob, two users; at most 1 each leaves 2, at most 3 each leaves 5
        self.assertEqual(rows[("g", "2015")], (8, 2, 2, 5))
        self.assertEqual(rows[("g", "2016")], (2, 1, 1, 2))   # ann is sampled again in her second year

    def test_the_order_is_the_same_each_time(self):
        with tempfile.TemporaryDirectory() as folder:
            path, places = self.table(folder), []
            for _ in range(2):
                con = duckdb.connect()
                cap_counts.load(con, path)
                places.append(con.execute("SELECT id, grp, place FROM members ORDER BY 1, 2").fetchall())
        self.assertEqual(places[0], places[1])


if __name__ == "__main__":
    unittest.main()
