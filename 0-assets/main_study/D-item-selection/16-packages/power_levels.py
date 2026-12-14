"""Step 16: what the test of the display levels (H9) can find, by simulation on the real lists of the two levels.

H9 (../../F-analysis/analysis_plan.txt): progressive users have a larger share of "they" where their
flair is on the comment (level 1) than in unrelated subreddits where nothing stands beside their name
(level 2); the same users in both, from June 2015 on. The other tests are sized by a quota per cell
(power.py). Here the material is the limit: level 1 is read whole, and the question is the smallest
difference that can then be found, and how much of level 2 has to be read beside it.

Nothing here reads a comment's text or anything about anaphora. The lists give the authors and the
subreddits of the comments of the two levels; everything else is assumed as in power.py (the yield,
the share of "they", the rise over the years, the random effects of users and subreddits).

The lists
- Users: those of political_progressive or gender_political_progressive (not also in the conservative
  group of the same family) who have a comment of level 1 in such a family and a comment of level 2.
- Level 1: the comment carries the user's flair of the family (`shown` in step 15's table). Level 2: the
  subreddit is on no list of step 3a and the comment carries no flair at all (the author, 2026-12-08).
- A cell is a level in a year. The order of a cell and what the cap per user keeps are those of
  md5(seed + comment id), with the seeds of design.py. Level 2 is held to a tenth of a cell per subreddit
  as every other list; level 1 cannot be (it lies in a few dozen subreddits) and is not.

A simulated data set: level 1 is read to the end of every cell; level 2 until the quota of qualifying
comments per year or the end. The test is the plan's: "they" on the level with the year as a factor, a
logistic regression with standard errors that allow for users and subreddits; found if level 1 is
significantly above level 2 (2.5% one-sided). Beside it, for comparison and not as a test of the plan:
the same regression with standard errors that allow for users alone.

Commands
- lists: data/power/lists_levels_cap_N.npz for the caps in CAPS (0: no cap), and power_levels_lists.tsv.
- run: power_levels.tsv, the grid.
- summary: power_levels_summary.txt.
"""

from __future__ import annotations

import argparse
import math
import sys
import zlib
from pathlib import Path

import duckdb
import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import design  # noqa: E402
import power  # noqa: E402
from draw_packages import TARGETS, allowance  # noqa: E402

FAMILIES = ("political", "gender_political")
SINCE = "2015-06"  # the display test is made from June 2015 on (../../B-speakers/12-display-test/notes.txt)
LEVELS = ("level_1", "level_2")
CAPS = (0, 10, 5)  # per user, level and year; 0 is no cap
QUOTAS = (200, 400, 800)  # qualifying comments of level 2 per year; level 1 has about 220 a year at the measured yield without a cap
DIFFERENCES = (0.0, 0.02, 0.03, 0.04, 0.05, 0.075)
WHOLE = 10_000  # a quota that no cell of level 1 reaches (read_lists checks it): the cell is read to its end
REPLICATES = 400
_lists: dict[int, dict] = {}


def lists_path(cap: int) -> Path:
    return power.DATA / f"lists_levels_cap_{cap}.npz"


def load_levels(con: duckdb.DuckDBPyConnection, targets: str) -> None:
    """Table `levels`: one row per comment of level 1 or 2 by a user who has both, with its place among the user's comments of the level and year."""
    progressive = " OR ".join(f"(list_contains(groups, '{family}_progressive') AND NOT list_contains(groups, '{family}_conservative'))" for family in FAMILIES)
    shown = " OR ".join(f"(list_contains(shown, '{family}') AND list_contains(groups, '{family}_progressive') AND NOT list_contains(groups, '{family}_conservative'))"
                        for family in FAMILIES)
    con.execute(f"""
        CREATE OR REPLACE TABLE levels AS
        WITH comments AS (
            SELECT id, author, subreddit, left(month, 4) AS year,
                   CASE WHEN {shown} THEN 'level_1' WHEN NOT group_subreddit AND NOT any_flair THEN 'level_2' END AS level
            FROM read_parquet('{targets}') WHERE month >= '{SINCE}' AND ({progressive})),
        paired AS (SELECT author FROM comments GROUP BY author HAVING count(*) FILTER (WHERE level = 'level_1') > 0 AND count(*) FILTER (WHERE level = 'level_2') > 0)
        SELECT id, author, subreddit, year, level,
               row_number() OVER (PARTITION BY level, year, author ORDER BY md5('{design.USER_SEED}' || id), id) AS of_user
        FROM comments JOIN paired USING (author) WHERE level IS NOT NULL""")


def load_lists(con: duckdb.DuckDBPyConnection, cap: int) -> None:
    """Table `lists` from `levels`: what the cap per user (0: none) and, in level 2, the cap per subreddit keep, with the place in the cell's list."""
    con.execute(f"""
        CREATE OR REPLACE TABLE capped AS
        SELECT id, author, subreddit, year, level,
               row_number() OVER (PARTITION BY level, year, subreddit ORDER BY md5('{design.SUBREDDIT_SEED}' || id), id) AS of_subreddit
        FROM levels WHERE {cap} = 0 OR of_user <= {cap}""")
    by_cell: dict[tuple[str, str], list[int]] = {}
    for level, year, count in con.execute("SELECT level, year, count(*) FROM capped GROUP BY level, year, subreddit").fetchall():
        by_cell.setdefault((level, year), []).append(count)
    con.execute("CREATE OR REPLACE TABLE allowances (level VARCHAR, year VARCHAR, allowance BIGINT)")
    con.executemany("INSERT INTO allowances VALUES (?, ?, ?)",
                    [(level, year, allowance(counts, design.SUBREDDIT_SHARE) if level == "level_2" else max(counts)) for (level, year), counts in by_cell.items()])
    con.execute(f"""
        CREATE OR REPLACE TABLE lists AS
        SELECT id, author, subreddit, level, year, row_number() OVER (PARTITION BY level, year ORDER BY md5('{design.SEED}' || id), id) AS place
        FROM capped JOIN allowances USING (level, year) WHERE of_subreddit <= allowance""")


def write_lists(targets: Path = TARGETS, caps: tuple[int, ...] = CAPS, folder: Path | None = None, table: Path | None = None) -> list[str]:
    """The lists of the two levels under each cap, as numbers, and the table of what they hold; returns what to print."""
    folder = folder or power.DATA
    con = duckdb.connect()
    load_levels(con, str(targets))
    users = con.execute("SELECT count(DISTINCT author) FROM levels").fetchone()[0]
    said, rows = [f"{users:,} users with comments of both levels"], []
    for cap in caps:
        load_lists(con, cap)
        listed = con.execute("SELECT level, year, author, subreddit FROM lists ORDER BY level, year, place").fetchnumpy()
        cells = np.array([f"{level} {year}" for level, year in zip(listed["level"], listed["year"])])
        names, lengths = np.unique(cells, return_counts=True)
        folder.mkdir(parents=True, exist_ok=True)
        np.savez_compressed(folder / lists_path(cap).name, cell=np.unique(cells, return_inverse=True)[1].astype(np.int32), names=names,
                            user=np.unique(listed["author"].astype(str), return_inverse=True)[1].astype(np.int32),
                            subreddit=np.unique(listed["subreddit"].astype(str), return_inverse=True)[1].astype(np.int32), length_names=names, lengths=lengths)
        for level, comments, of_users, subreddits, most, top in con.execute("""
                WITH counts AS (SELECT level, subreddit, count(*) AS n FROM lists GROUP BY ALL)
                SELECT level, (SELECT count(*) FROM lists l WHERE l.level = c.level), (SELECT count(DISTINCT author) FROM lists l WHERE l.level = c.level),
                       count(*), max(n), arg_max(subreddit, n) FROM counts c GROUP BY level ORDER BY level""").fetchall():
            effective = con.execute("SELECT sum(n) * sum(n) / sum(n * n) FROM (SELECT count(*) AS n FROM lists WHERE level = ? GROUP BY subreddit)", [level]).fetchone()[0]
            rows.append((cap, level, comments, of_users, subreddits, f"{effective:.1f}", top, f"{most / comments:.3f}"))
            said.append(f"cap {cap or 'none':>4}: {level}: {comments:>7,} comments by {of_users:,} users in {subreddits:,} subreddits "
                        f"(as many as {effective:.1f} of equal size; {top} has {most / comments:.0%})")
    header = ["cap per user, level and year (0: none)", "level", "comments on the lists", "users", "subreddits", "subreddits of equal size that would weigh the same",
              "largest subreddit", "its share"]
    (table or HERE / "power_levels_lists.tsv").write_text("\n".join("\t".join(str(value) for value in row) for row in [header] + rows) + "\n")
    return said


def read_lists(cap: int) -> dict:
    if cap not in _lists:
        _lists[cap] = power.stored_lists(lists_path(cap))
        if max(length for (level, _), (_, _, length) in _lists[cap].items() if level == "level_1") >= WHOLE:
            raise SystemExit("A cell of level 1 is longer than WHOLE: it would not be read to its end.")
    return _lists[cap]


def data_set(rng: np.random.Generator, lists: dict, quota: int, rate: float, share: float, sd_subreddit: float, difference: float) -> dict:
    """A data set of the test: X (constant, level 1, the years), y, the users and subreddits, the qualifying comments of the two levels and what was read."""
    drawn = power.sample(rng, lists, LEVELS, {"level_1": WHOLE, "level_2": quota}, {level: rate for level in LEVELS})
    year = drawn["year"] - drawn["year"].min()  # the first year of the test is the reference
    side = (drawn["group"] == 0).astype(float)
    shares = share + power.TREND * (drawn["year"] / (len(power.YEARS) - 1) - 0.5) + difference * (side - 0.5)
    X = np.column_stack([np.ones(len(side)), side] + power.indicators(year, int(year.max()) + 1))
    y = power.outcomes(rng, shares, drawn["user"], drawn["subreddit"], sd_subreddit)
    in_both = len(np.intersect1d(drawn["user"][side == 1], drawn["user"][side == 0]))
    return {"X": X, "y": y, "user": drawn["user"], "subreddit": drawn["subreddit"], "sides": (int(side.sum()), int(len(side) - side.sum())),
            "read": float(drawn["read"].sum()), "users of both levels": in_both}


def by_users(X: np.ndarray, y: np.ndarray, user: np.ndarray, beta: np.ndarray) -> np.ndarray:
    """The covariance of the coefficients `beta` of the logistic regression if only the users are allowed for."""
    fitted = power.expit(X @ beta)
    bread = np.linalg.inv(X.T @ (X * (fitted * (1 - fitted))[:, None]) + 1e-8 * np.eye(X.shape[1]))
    return bread @ power._meat(X * (y - fitted)[:, None], user) @ bread


def line(task: tuple) -> dict:
    """One line of the table: one scenario over its replicates."""
    cap, yield_name, share, sd_subreddit, difference, quota, replicates = task
    rng = np.random.default_rng(zlib.crc32(repr(("H9 levels", *task)).encode()))
    lists = read_lists(cap)
    found, found_users, sides, read, in_both, errors, estimates = 0, 0, np.zeros(2), 0.0, 0, [], []
    for _ in range(replicates):
        data = data_set(rng, lists, quota, power.YIELD[yield_name], share, sd_subreddit, difference)
        beta, covariance = power.clustered(data["X"], data["y"], data["user"], data["subreddit"])
        points, error_points = power.in_points(data["X"], beta, covariance, 1)
        found += beta[1] / math.sqrt(covariance[1, 1]) > 1.96
        found_users += beta[1] / math.sqrt(by_users(data["X"], data["y"], data["user"], beta)[1, 1]) > 1.96
        estimates.append(points)
        errors.append(error_points)
        sides += data["sides"]
        read += data["read"]
        in_both += data["users of both levels"]
    return {"cap per user, level and year (0: none)": cap, "yield": yield_name, "share": share, "sd of subreddits": sd_subreddit, "difference": difference,
            "quota of level 2 per year": quota, "replicates": replicates, "comments of level 1": round(sides[0] / replicates), "of level 2": round(sides[1] / replicates),
            "users with comments of both levels among them": round(in_both / replicates), "comments read": round(read / replicates), "found": f"{found / replicates:.3f}",
            "found if the errors allow for users alone": f"{found_users / replicates:.3f}",
            "error of the difference in points": f"{100 * float(np.mean(errors)):.2f}", "spread of the estimates in points": f"{100 * float(np.std(estimates)):.2f}"}


def grid() -> list[tuple]:
    return [(cap, yield_name, share, sd_subreddit, difference, quota, REPLICATES)
            for cap in CAPS for yield_name in power.YIELD for share in power.SHARES for sd_subreddit in power.SD_SUBREDDIT for quota in QUOTAS for difference in DIFFERENCES]


def summary(rows: list[dict]) -> list[str]:
    """Per cap, yield and scenario: how often each difference is found, and how often one is found where there is none."""
    said = ["H9, the display levels: how often a difference between level 1 and level 2 is found (power_levels.tsv; power_levels.py summary).",
            "Level 1 is read whole; `quota` is what level 2 is read to, in qualifying comments per year. Per line: the share of the simulated data sets in which",
            "a difference of so many points is found; `none`, the same where there is no difference (2.5% is right); the qualifying comments of level 1 and level 2;",
            "the comments read; the error of the difference that the test reports and, in brackets, how far the estimates really scatter (both in points).",
            "In square brackets: the same shares if the standard errors allow for users alone and not for subreddits.", ""]
    scenarios: dict[tuple, list[dict]] = {}
    for row in rows:
        scenarios.setdefault((int(row["cap per user, level and year (0: none)"]), row["yield"], row["share"], row["sd of subreddits"], int(row["quota of level 2 per year"])), []).append(row)
    last = None
    for (cap, yield_name, share, sd, quota), of_scenario in scenarios.items():
        if (cap, yield_name) != last:
            said.append(f"{'no cap per user' if not cap else f'at most {cap} per user, level and year'}; yield {yield_name} ({power.YIELD[yield_name]:.3f})")
            last = (cap, yield_name)
        by_difference = {float(row["difference"]): row for row in of_scenario}
        first = by_difference[max(by_difference)]
        none, users = by_difference[0.0], "found if the errors allow for users alone"
        found, found_users = (", ".join(f"{100 * difference:g}: {float(row[key]):.0%}" for difference, row in sorted(by_difference.items()) if difference > 0)
                              for key in ("found", users))
        said.append(f"  share {share}, subreddits {sd}, quota {quota:>3}: {found}; none {float(none['found']):.1%}; {int(first['comments of level 1']):,} and "
                    f"{int(first['of level 2']):,} comments; {int(first['comments read']):,} read; error {none['error of the difference in points']} "
                    f"({none['spread of the estimates in points']}) [{found_users}; none {float(none[users]):.1%}]")
    return said


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("command", choices=("lists", "run", "summary"))
    parser.add_argument("--workers", type=int, default=2)
    args = parser.parse_args()
    if args.command == "lists":
        print("\n".join(write_lists()))
    elif args.command == "run":
        power.write(grid(), HERE / "power_levels.tsv", args.workers, line)
    else:
        (HERE / "power_levels_summary.txt").write_text("\n".join(summary(power.read_table(HERE / "power_levels.tsv"))) + "\n")
        print("power_levels_summary.txt")


if __name__ == "__main__":
    main()
