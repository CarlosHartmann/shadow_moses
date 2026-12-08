"""Tests for step 16 (0-assets/main_study/D-item-selection/16-packages): the counts of what caps would leave, the lists of the cells and the packages. They need no data."""

import sys
import tempfile
import unittest
from fractions import Fraction
from pathlib import Path
from unittest import mock

import duckdb
import pyarrow as pa
import pyarrow.parquet as pq

MAIN = Path(__file__).resolve().parents[1] / "0-assets" / "main_study"
sys.path.insert(0, str(MAIN / "shared"))
from steps import step_dir  # noqa: E402

sys.path.insert(0, str(step_dir("16")))
import cap_counts  # noqa: E402
import design  # noqa: E402
import draw_packages  # noqa: E402
import package_counts  # noqa: E402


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


def write_targets(folder: str, rows: list[tuple]) -> Path:
    """A table of target comments from rows of (id, author, subreddit, month, groups, language)."""
    path = Path(folder) / "targets.parquet"
    names = ("id", "author", "subreddit", "month", "groups", "language")
    pq.write_table(pa.table({name: [row[place] for row in rows] for place, name in enumerate(names)}), str(path))
    return path


class AllowanceTests(unittest.TestCase):
    def test_nothing_is_cut_if_no_subreddit_is_above_the_share(self):
        self.assertEqual(draw_packages.allowance([10] * 10, Fraction(1, 10)), 10)
        self.assertEqual(draw_packages.allowance([3, 2, 2, 1], Fraction(1, 2)), 3)

    def test_the_share_holds_after_the_cut(self):
        # one subreddit with 100 comments and eleven with 10: cut to 12, the cell has 122 and 12 is at most a tenth of it; 13 of 123 is not
        self.assertEqual(draw_packages.allowance([100] + [10] * 11, Fraction(1, 10)), 12)
        for counts in ([500, 40, 30, 30, 20, 20, 10, 10, 5, 5, 5, 1], [7] * 9 + [900, 800], [1] * 30 + [50]):
            most = draw_packages.allowance(counts, Fraction(1, 10))
            left = lambda number: sum(min(count, number) for count in counts)  # noqa: E731
            self.assertLessEqual(most * 10, left(most))
            self.assertGreater((most + 1) * 10, left(most + 1))   # and it is the largest such number

    def test_a_cell_with_too_few_subreddits_has_none(self):
        self.assertEqual(draw_packages.allowance([5, 3, 2], Fraction(1, 10)), 0)


class ListTests(unittest.TestCase):
    """Groups and a share of the test's own, so that the cells are small: g and h are one family, k another."""

    FAMILIES = {"one": ("g", "h"), "other": ("k",), "language": ("L1", "L2")}

    def lists(self, rows: list[tuple], caps: dict[str, int], share: Fraction = Fraction(1, 2)) -> duckdb.DuckDBPyConnection:
        with tempfile.TemporaryDirectory() as folder:
            con = duckdb.connect()
            draw_packages.load_members(con, str(write_targets(folder, rows)), self.FAMILIES)
            draw_packages.load_lists(con, caps, share)
        return con

    def test_the_cap_per_user_holds_per_year(self):
        rows = [(f"a{place}", "ann", f"s{place % 4}", "2015-03" if place < 6 else "2016-01", ["g"], "ambiguous") for place in range(9)]
        rows += [(f"b{place}", "bob", f"s{place % 4}", "2015-05", ["g"], "ambiguous") for place in range(4)]
        con = self.lists(rows, {"g": 2}, Fraction(1, 1))
        per_user = dict(((author, year), count) for author, year, count in con.execute("SELECT author, year, count(*) FROM lists GROUP BY ALL").fetchall())
        self.assertEqual(per_user, {("ann", "2015"): 2, ("ann", "2016"): 2, ("bob", "2015"): 2})
        places = con.execute("SELECT year, list(place ORDER BY place) FROM lists GROUP BY 1 ORDER BY 1").fetchall()
        self.assertEqual(places, [("2015", [1, 2, 3, 4]), ("2016", [1, 2])])   # every list is numbered from 1

    def test_the_cap_per_subreddit(self):
        # the cell g 2015 has 20 users with one comment each in r/big and three with one each in r/x, r/y and r/z
        rows = [(f"c{place}", f"user{place}", "big", "2015-01", ["g"], "ambiguous") for place in range(20)]
        rows += [(f"d{place}", f"other{place}", name, "2015-01", ["g"], "ambiguous") for place, name in enumerate("xyz")]
        con = self.lists(rows, {"g": 1}, Fraction(1, 2))
        # r/big is cut to 3: 3 of 6 is at most a half, 4 of 7 is not
        self.assertEqual(con.execute("SELECT allowance, subreddits_cut FROM allowances").fetchall(), [(3, 1)])
        self.assertEqual(sorted(con.execute("SELECT subreddit, count(*) FROM lists GROUP BY 1").fetchall()), [("big", 3), ("x", 1), ("y", 1), ("z", 1)])
        self.assertEqual(draw_packages.cell_rows(con, 1), [(1, "g", "2015", 23, 23, 3, 1, 6)])

    def test_a_comment_stands_in_every_cell_of_its_author(self):
        rows = [("a0", "ann", "s", "2015-03", ["g", "k"], "L1"), ("b0", "bob", "s", "2015-03", ["g", "h"], "L2"), ("c0", "cy", "s", "2015-03", ["unlisted"], "ambiguous")]
        con = self.lists(rows, {"g": 1, "h": 1, "k": 1, "L1": 1, "L2": 1}, Fraction(1, 1))
        # bob is in both groups of one family and so in neither; a group without cells and the label "ambiguous" give no list
        self.assertEqual(con.execute("SELECT id, grp FROM lists ORDER BY 1, 2").fetchall(), [("a0", "L1"), ("a0", "g"), ("a0", "k"), ("b0", "L2")])

    def test_a_group_without_a_cap_has_no_list(self):
        rows = [("a0", "ann", "s", "2015-03", ["g", "k"], "ambiguous")]
        self.assertEqual(self.lists(rows, {"k": 1}, Fraction(1, 1)).execute("SELECT grp FROM lists").fetchall(), [("k",)])

    def test_what_a_cap_keeps_does_not_follow_the_order_of_the_draw(self):
        # 400 comments of one user in one cell, a cap of 40: if the cap kept the first of the draw's order, they would be the user's first 40 there
        rows = [(f"a{place}", "ann", f"s{place % 20}", "2015-03", ["g"], "ambiguous") for place in range(400)]
        con = self.lists(rows, {"g": 40}, Fraction(1, 1))
        kept = {row[0] for row in con.execute("SELECT id FROM lists").fetchall()}
        first = {row[0] for row in con.execute(f"SELECT id FROM members ORDER BY md5('{design.SEED}' || id) LIMIT 40").fetchall()}
        self.assertEqual(len(kept), 40)
        self.assertLess(len(kept & first), 20)   # 4 are expected


class PackageTests(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        # 30 users of the baseline and 30 of gender_male, each with one comment in 2015 and one in 2016, in 15 subreddits; the men are L1
        rows = [(f"b{user}_{year}", f"base{user}", f"s{user % 15}", f"{year}-04", ["baseline"], "ambiguous") for user in range(30) for year in (2015, 2016)]
        rows += [(f"m{user}_{year}", f"man{user}", f"s{user % 15}", f"{year}-04", ["gender_male"], "L1") for user in range(30) for year in (2015, 2016)]
        self.targets = write_targets(self.folder.name, rows)
        self.plan = Path(self.folder.name) / "plan.tsv"
        self.packages = Path(self.folder.name) / "packages"
        caps = mock.patch.dict(design.USER_CAP, {"gender_male": 1, "L1": 1})
        caps.start()
        self.addCleanup(caps.stop)

    def write_plan(self, lines: list[str]) -> None:
        self.plan.write_text("\n".join(["package\tgroup\tyear\tup_to"] + lines) + "\n")

    def rows(self, package: int) -> list[list[str]]:
        return [line.split("\t") for line in draw_packages.package_path(self.packages, package).read_text().splitlines()[1:]]

    def test_a_package_goes_on_where_the_last_one_stopped(self):
        self.write_plan(["1\tbaseline\t2015\t10", "1\tgender_male\t2015\t5", "1\tL1\t2015\t20",
                         "2\tbaseline\t2015\t25", "2\tgender_male\t2015\tall", "2\tgender_male\t2016\t3"])
        draw_packages.draw(self.targets, self.plan, self.packages, 1)
        said = draw_packages.draw(self.targets, self.plan, self.packages, 2)
        self.assertIn("Package 1: package_01.tsv is what the plan gives.", said)
        first, second = self.rows(1), self.rows(2)
        places = lambda rows, group, year: [int(row[3]) for row in rows if row[1:3] == [group, year]]  # noqa: E731
        self.assertEqual(places(first, "baseline", "2015"), list(range(1, 11)))
        self.assertEqual(places(second, "baseline", "2015"), list(range(11, 26)))
        self.assertEqual(places(first, "gender_male", "2015") + places(second, "gender_male", "2015"), list(range(1, 31)))
        self.assertEqual(places(second, "gender_male", "2016"), [1, 2, 3])
        self.assertEqual(places(second, "L1", "2015"), [])   # no line in package 2: nothing more of the cell
        # the men's comments are on two lists in the same order, so the five of gender_male are among the twenty of L1: read once
        male, l1 = ({row[0] for row in first if row[1] == group} for group in ("gender_male", "L1"))
        self.assertEqual(len(male), 5)
        self.assertLess(male, l1)
        self.assertIn("Package 2: 43 lines, 43 comments, 28 of them in no earlier package. Written to package_02.tsv.", said)

    def test_the_draw_is_the_same_each_time(self):
        self.write_plan(["1\tbaseline\t2015\t10", "1\tgender_male\t2016\t7"])
        draw_packages.draw(self.targets, self.plan, self.packages, 1)
        text = draw_packages.package_path(self.packages, 1).read_text()
        self.assertEqual(draw_packages.draw(self.targets, self.plan, self.packages, None), ["Package 1: package_01.tsv is what the plan gives."])
        self.assertEqual(draw_packages.package_path(self.packages, 1).read_text(), text)

    def test_nothing_is_written_if_an_earlier_package_is_not_reproduced(self):
        self.write_plan(["1\tbaseline\t2015\t10", "2\tbaseline\t2015\t20"])
        draw_packages.draw(self.targets, self.plan, self.packages, 1)
        self.write_plan(["1\tbaseline\t2015\t12", "2\tbaseline\t2015\t20"])   # the plan of a package that is drawn was changed
        with self.assertRaises(SystemExit):
            draw_packages.draw(self.targets, self.plan, self.packages, 2)
        self.assertFalse(draw_packages.package_path(self.packages, 2).exists())
        with self.assertRaises(SystemExit):
            draw_packages.draw(self.targets, self.plan, self.packages, None)

    def test_a_package_is_not_drawn_before_the_one_before_it(self):
        self.write_plan(["1\tbaseline\t2015\t10", "2\tbaseline\t2015\t20"])
        with self.assertRaises(SystemExit):
            draw_packages.draw(self.targets, self.plan, self.packages, 2)

    def test_a_plan_that_cannot_be_drawn(self):
        for lines in (["1\tbaseline\t2015\t31"],                                   # the list has 30
                      ["1\tbaseline\t2015\t10", "2\tbaseline\t2015\t5"],          # back up the list
                      ["1\tage_X\t2015\t1"],                                       # no cap per user is fixed for the group
                      ["1\tage_old\t2015\t1"],                                     # a group without cells
                      ["1\tbaseline\t2015\t1", "1\tbaseline\t2015\t2"],           # a cell twice
                      ["2\tbaseline\t2015\t1"]):                                   # no package 1
            self.write_plan(lines)
            with self.assertRaises(SystemExit, msg=lines):
                draw_packages.draw(self.targets, self.plan, self.packages, int(lines[-1][0]))

    def test_the_groups_of_a_family_have_one_cap(self):
        self.write_plan(["1\tgender_male\t2015\t1"])
        with mock.patch.dict(design.USER_CAP, {"gender_female": 3}), self.assertRaises(SystemExit):
            draw_packages.draw(self.targets, self.plan, self.packages, 1)
        with mock.patch.dict(design.USER_CAP, {"gender_female": 1, "age_X": 5}):   # another family may differ
            draw_packages.draw(self.targets, self.plan, self.packages, 1)


class PackageCountTests(unittest.TestCase):
    def test_the_counts(self):
        with tempfile.TemporaryDirectory() as name:
            folder = Path(name)
            # six comments of gender_male 2015 (c1 to c6), of which c1 and c2 are also drawn for L1 2015; c7 of gender_male 2016
            rows = [(f"c{place}", "ann" if place < 4 else f"user{place}", "big" if place < 5 else "small", "2015-02" if place < 7 else "2016-02", ["gender_male"], "L1") for place in range(1, 8)]
            targets = write_targets(name, rows)
            (folder / "packages").mkdir()
            lines = [f"c{place}\tgender_male\t2015\t{place}" for place in range(1, 7)] + ["c1\tL1\t2015\t1", "c2\tL1\t2015\t2"]
            (folder / "packages" / "package_01.tsv").write_text("\n".join(["id\tgroup\tyear\tplace"] + lines) + "\n")
            (folder / "packages" / "package_02.tsv").write_text("id\tgroup\tyear\tplace\nc7\tgender_male\t2016\t1\n")
            steps = {step: folder / step for step in ("17a", "17b", "18", "19")}

            def judged(step: str, name: str, verdicts: dict[str, bool], more: dict | None = None) -> None:
                steps[step].mkdir(exist_ok=True)
                columns = {"id": list(verdicts), "kept": list(verdicts.values())}
                pq.write_table(pa.table({**columns, **(more or {})}), str(steps[step] / name))

            judged("17a", "one.parquet", {"c1": True, "c2": True, "c3": True, "c4": True, "c5": False})   # c6 and c7 are not judged yet
            judged("17b", "one.parquet", {"c1": True, "c2": True, "c3": True})                             # c4 waits here
            judged("17b", "two.parquet", {"c3": True})                                                     # the same verdict twice is one
            judged("18", "one.parquet", {"c1": True, "c2": True, "c3": False})
            judged("19", "one.parquet", {"c1": True, "c2": True}, {"anaphor": ["they", "he"]})             # a column that the counts do not read
            con = duckdb.connect()
            package_counts.load(con, folder / "packages", steps, targets)
            rows = {(row[0], row[1]): row[2:] for row in package_counts.count_rows(con, list(steps), {("gender_male", "2015"): 4, ("gender_male", "2016"): 3})}
            # drawn; left after 17a, 17b, 18, 19; waiting; most of one user, of one subreddit; quota
            self.assertEqual(rows[("gender_male", "2015")], [6, 4, 3, 2, 2, 2, 2, 2, 4])   # c4 and c6 wait; c1 and c2 are both ann's and both in r/big
            self.assertEqual(rows[("gender_male", "2016")], [1, 0, 0, 0, 0, 1, 0, 0, 3])
            self.assertEqual(rows[("gender_male", "all")], [7, 4, 3, 2, 2, 3, 2, 2, 7])
            self.assertEqual(rows[("L1", "2015")], [2, 2, 2, 2, 2, 0, 2, 2, ""])         # a comment counts in every cell that drew it
            self.assertEqual(len(package_counts.header(list(steps))), 2 + len(rows[("L1", "2015")]))
            self.assertEqual(con.execute("SELECT * FROM state LIMIT 0").description[5:][0][0], "17a")   # the table has the verdicts and no other column of the steps
            self.assertEqual(len(con.execute("SELECT * FROM state LIMIT 0").description), 9)

            judged("18", "two.parquet", {"c2": False})   # two verdicts for one comment
            with self.assertRaises(SystemExit):
                package_counts.load(duckdb.connect(), folder / "packages", steps, targets)

    def test_before_anything_is_drawn(self):
        with tempfile.TemporaryDirectory() as name:
            folder = Path(name)
            con = duckdb.connect()
            package_counts.load(con, folder / "packages", {step: folder / step for step in ("17a", "17b")}, write_targets(name, [("c1", "ann", "s", "2015-01", ["baseline"], "L1")]))
            self.assertEqual(package_counts.count_rows(con, ["17a", "17b"]), [])


if __name__ == "__main__":
    unittest.main()
