"""Step 16: the power calculation, by simulation on the lists of the cells.

What it answers: with a quota of so many qualifying comments per cell (a group in a year), how often
does each test of the analysis plan (../../F-analysis/analysis_plan.txt) find a difference of the
size it is sized for, and how many comments have to be read for it. Nothing here reads a comment's
text or anything about anaphora: the lists give the authors and the subreddits, everything else is
assumed and named below.

A simulated data set
- The lists are the real ones (draw_packages.py), so the users and the subreddits of a cell, how
  much a subreddit has of it and which subreddits two groups share are those of the material.
- A comment of a list qualifies with the probability YIELD (measured on the author's benchmarks);
  a cell is read from the top of its list until it has its quota or the list ends.
- Whether a qualifying comment has "they" is drawn once per comment: the further anaphora of a
  comment are counted as adding nothing, which is the cautious reading of "the anaphora of one
  comment are mostly alike". The probability is the share that the scenario gives the cell, moved
  by a random effect of the user and one of the subreddit (normal on the logit scale, SD_USER and
  the scenario's value for the subreddits); the shares of the scenario hold on average over them.
- The shares: SHARES for the level; a rise of TREND over the twelve years in every group; the
  difference of the test (DIFFERENCE) split evenly around the level.

The tests (TESTS): as in the analysis plan, with two ways of fitting.
- clustered: a logistic regression whose standard errors allow for users and for subreddits
  (two-way cluster-robust). It is fast and runs over the whole grid (the command `run`).
- mixed: the plan's own test, a logistic model with random intercepts for users and subreddits
  (gpboost). It is slow and runs on a smaller grid, on the same data sets as the first (`mixed`).

Commands
- lists: writes data/power/lists_cap_N.npz for the caps per user in design.CANDIDATE_CAPS.
- run: power.tsv, the grid GRID with the clustered regression.
- mixed: power_mixed.tsv, the grid MIXED_GRID with both fits.
- summary: power_summary.txt from power.tsv: per test and scenario, the smallest quota with which the
  difference is found in at least POWER of the data sets, with what it takes.
The tables and the summary are tracked. Every line has its own seed, made from what the line says, so a line comes
out the same whatever else is run.
"""

from __future__ import annotations

import argparse
import math
import os
import sys
import zlib
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

for name in ("OMP_NUM_THREADS", "VECLIB_MAXIMUM_THREADS", "OPENBLAS_NUM_THREADS"):  # one thread per worker: the workers are the parallel part
    os.environ.setdefault(name, "1")

import duckdb  # noqa: E402
import numpy as np  # noqa: E402

HERE = Path(__file__).resolve().parent
MAIN = HERE.parents[1]
sys.path[:0] = [str(HERE), str(MAIN / "shared")]
import design  # noqa: E402
from draw_packages import TARGETS, load_lists, load_members  # noqa: E402

DATA = HERE / "data" / "power"
YEARS = design.YEARS
DEPTH = 30_000  # how far down a list the simulation can read

# What is measured (notes.txt, "The power calculation: the simulation").
YIELD = {"measured": 17 / 258, "low": 0.04}  # qualifying comments per comment read; "low" is the lower end of the interval
KNOWN_GENERATION = {"L1": 0.60, "L2": 0.41}  # users whose generation is known (analysis plan, H5)
GENERATIONS = {"L1": (0.15, 0.696, 0.132, 0.022), "L2": (0.29, 0.631, 0.068, 0.011)}  # Z, millennial, X, boomer among them

# What is assumed.
SHARES = (0.12, 0.20)  # the share of "they"
SD_USER = 0.5
SD_SUBREDDIT = (0.0, 0.25, 0.5)
DIFFERENCE = 0.05  # every comparison is sized for 5 points (the author, 2026-12-08)
TREND = 0.05  # the rise over the twelve years, in every scenario
STEP = 0.025  # per generation, where the generation is in the model
QUOTAS = (25, 50, 75, 100, 125, 150, 200)
POWER = 0.80
REPLICATES, MIXED_REPLICATES = 400, 200

FLAIR = tuple(group for group in design.GROUPS if group != "baseline")
PROGRESSIVE = ("political_progressive", "gender_political_progressive")
CONSERVATIVE = ("political_conservative", "gender_political_conservative")
# name: the groups of the first side, those of the second, the kind of model
TESTS = {
    "H1 trend": (design.GROUPS, (), "trend"),
    "H1 trend, baseline 4 times": (design.GROUPS, (), "trend"),
    "H3 women, men": (("gender_female",), ("gender_male",), "sides"),
    "H4 generations": (("age_Z", "age_millennial", "age_X", "age_boomer"), (), "order"),
    "H4 Z, millennial": (("age_Z",), ("age_millennial",), "sides"),
    "H4 millennial, X": (("age_millennial",), ("age_X",), "sides"),
    "H7 young, old": (("age_Z", "age_millennial"), ("age_X", "age_boomer"), "sides"),
    "H5 L1, L2": (("L1",), ("L2",), "language"),
    "H6 progressive, conservative": (PROGRESSIVE, CONSERVATIVE, "families"),
    "H8 user names, 1 per 5 unknown": (design.GROUPS, (), "names"),
    "H8 user names, 1 per 10 unknown": (design.GROUPS, (), "names"),
}
# H8: the contexts with a clearly gendered user name per context with an unknown gender, both with qualifying comments (the benchmark
# has 5 beside 17, of which about two thirds would be clearly gendered); the commenters whose age is known as young; the margin
NAMES_PER_UNKNOWN = {"H8 user names, 1 per 5 unknown": 0.2, "H8 user names, 1 per 10 unknown": 0.1}
YOUNG = 0.5
MARGIN = 0.05
NAME_SHARES = (0.2, 0.4)  # the share of gendered anaphora, which H8 is about
BASELINE_TIMES = {"H1 trend, baseline 4 times": 4}  # the baseline's quota as a multiple of the other groups': its lists are long, and the trend uses every comment
ONE_CAP = ("H1 trend", "H5 L1, L2") + tuple(BASELINE_TIMES) + tuple(NAMES_PER_UNKNOWN)  # tests of all groups or of the language groups: run with a cap of 1

_lists: dict[int, dict] = {}


# ---------- the lists

def lists_path(cap: int) -> Path:
    return DATA / f"lists_cap_{cap}.npz"


def write_lists(cap: int, targets: Path = TARGETS, depth: int = DEPTH) -> str:
    """The top of every cell's list under one cap per user and year (the baseline always has 1), as numbers."""
    con = duckdb.connect()
    load_members(con, str(targets))
    load_lists(con, {group: (1 if group == "baseline" else cap) for group in design.GROUPS})
    rows = con.execute("SELECT grp, year, author, subreddit FROM lists WHERE place <= ? ORDER BY grp, year, place", [depth]).fetchnumpy()
    lengths = con.execute("SELECT grp, year, count(*) FROM lists GROUP BY ALL").fetchall()
    cells = np.array([f"{group} {year}" for group, year in zip(rows["grp"], rows["year"])])
    DATA.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(lists_path(cap), cell=np.unique(cells, return_inverse=True)[1].astype(np.int32), names=np.unique(cells),
                        user=np.unique(rows["author"].astype(str), return_inverse=True)[1].astype(np.int32),
                        subreddit=np.unique(rows["subreddit"].astype(str), return_inverse=True)[1].astype(np.int32),
                        length_names=np.array([f"{group} {year}" for group, year, _ in lengths]), lengths=np.array([n for _, _, n in lengths]))
    return f"at most {cap} per user and year: {len(cells):,} places of {sum(n for _, _, n in lengths):,} on the lists"


def stored_lists(path: Path) -> dict[tuple[str, str], tuple[np.ndarray, np.ndarray, int]]:
    """The lists of one file: (group, year) -> the users and the subreddits of the list's top, in its order, and the length of the whole list."""
    with np.load(path) as stored:  # every array is read once: reading it per cell would keep a copy of the whole per cell
        cell, names, user, subreddit = stored["cell"], stored["names"], stored["user"], stored["subreddit"]
        lengths = dict(zip(stored["length_names"].tolist(), stored["lengths"].tolist()))
    borders = np.flatnonzero(np.diff(cell)) + 1
    starts, ends = np.concatenate([[0], borders]), np.concatenate([borders, [len(cell)]])
    lists = {}
    for start, end in zip(starts, ends):
        name = str(names[cell[start]])
        lists[tuple(name.split(" "))] = (user[start:end], subreddit[start:end], lengths[name])
    return lists


def read_lists(cap: int) -> dict[tuple[str, str], tuple[np.ndarray, np.ndarray, int]]:
    """The lists under one cap per user and year, read once per process."""
    if cap not in _lists:
        _lists[cap] = stored_lists(lists_path(cap))
    return _lists[cap]


# ---------- a data set

def qualifying(rng: np.random.Generator, listed: int, quota: int, rate: float) -> np.ndarray:
    """The places (from 0) of the first `quota` qualifying comments among `listed`; fewer if the list ends before."""
    if not listed or not quota:
        return np.empty(0, dtype=np.int64)
    places = np.cumsum(rng.geometric(rate, size=quota)) - 1
    return places[places < listed]


def sample(rng: np.random.Generator, lists: dict, groups: tuple[str, ...], quota: int | dict[str, int], rates: dict[str, float]) -> dict[str, np.ndarray]:
    """The qualifying comments of the cells of `groups`: group (its place in `groups`), year, user, subreddit; and what was read per group.

    quota: per cell, one number for all groups or a number per group.
    """
    quotas = {group: quota for group in groups} if isinstance(quota, int) else quota
    parts, read = [], np.zeros(len(groups))
    for place, group in enumerate(groups):
        for year in range(len(YEARS)):
            users, subreddits, length = lists.get((group, YEARS[year]), (np.empty(0, np.int32), np.empty(0, np.int32), 0))
            taken = qualifying(rng, len(users), quotas[group], rates[group])
            read[place] += taken[-1] + 1 if len(taken) == quotas[group] else length
            parts.append((np.full(len(taken), place), np.full(len(taken), year), users[taken], subreddits[taken]))
    group, year, user, subreddit = (np.concatenate(column) for column in zip(*parts))
    return {"group": group, "year": year, "user": user, "subreddit": subreddit, "read": read}


_NODES, _WEIGHTS = np.polynomial.hermite_e.hermegauss(40)
_WEIGHTS = _WEIGHTS / _WEIGHTS.sum()


def expit(value: np.ndarray) -> np.ndarray:
    return 1 / (1 + np.exp(-np.clip(value, -35, 35)))


def intercepts(shares: np.ndarray, sd: float) -> np.ndarray:
    """For each share the intercept with which a normal effect of standard deviation `sd` on the logit scale leaves that share on average."""
    values, back = np.unique(np.clip(shares, 0.005, 0.995), return_inverse=True)
    low, high = np.full(len(values), -20.0), np.full(len(values), 20.0)
    for _ in range(60):
        middle = (low + high) / 2
        above = expit(middle[:, None] + sd * _NODES[None, :]) @ _WEIGHTS > values
        low, high = np.where(above, low, middle), np.where(above, middle, high)
    return ((low + high) / 2)[back]


def outcomes(rng: np.random.Generator, shares: np.ndarray, user: np.ndarray, subreddit: np.ndarray, sd_subreddit: float, sd_user: float = SD_USER) -> np.ndarray:
    """One outcome per comment with the given shares on average; a user's and a subreddit's comments share an effect."""
    users, of_user = np.unique(user, return_inverse=True)
    places, of_subreddit = np.unique(subreddit, return_inverse=True)
    effect = rng.normal(0, sd_user, len(users))[of_user] + rng.normal(0, sd_subreddit, len(places))[of_subreddit]
    return (rng.random(len(shares)) < expit(intercepts(shares, math.hypot(sd_user, sd_subreddit)) + effect)).astype(float)


def indicators(values: np.ndarray, count: int) -> list[np.ndarray]:
    """One column for each value from 1 on that occurs (0 is the reference)."""
    return [(values == value).astype(float) for value in range(1, count) if (values == value).any()]


# ---------- the two fits

def logistic(X: np.ndarray, y: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """A logistic regression: the coefficients, the fitted shares and the inverse of the information."""
    beta = np.zeros(X.shape[1])
    for _ in range(30):
        fitted = expit(X @ beta)
        information = X.T @ (X * (fitted * (1 - fitted))[:, None]) + 1e-8 * np.eye(X.shape[1])
        step = np.linalg.solve(information, X.T @ (y - fitted))
        beta += step
        if np.abs(step).max() < 1e-8:
            break
    fitted = expit(X @ beta)
    return beta, fitted, np.linalg.inv(X.T @ (X * (fitted * (1 - fitted))[:, None]) + 1e-8 * np.eye(X.shape[1]))


def _meat(scores: np.ndarray, clusters: np.ndarray) -> np.ndarray:
    order = np.argsort(clusters, kind="stable")
    starts = np.concatenate([[0], np.flatnonzero(np.diff(clusters[order])) + 1])
    sums = np.add.reduceat(scores[order], starts, axis=0)
    return sums.T @ sums * (len(starts) / max(len(starts) - 1, 1))


def clustered(X: np.ndarray, y: np.ndarray, user: np.ndarray, subreddit: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """The coefficients and their covariance, allowing for users and for subreddits (two-way cluster-robust)."""
    beta, fitted, bread = logistic(X, y)
    scores = X * (y - fitted)[:, None]
    by_subreddit = _meat(scores, subreddit)
    both = _meat(scores, user) + by_subreddit - _meat(scores, user.astype(np.int64) * (int(subreddit.max()) + 1) + subreddit)
    covariance = bread @ both @ bread
    if (np.diag(covariance) <= 0).any():  # the two-way sum can fail to be a covariance in a small data set
        covariance = bread @ by_subreddit @ bread
    return beta, covariance


def in_points(X: np.ndarray, beta: np.ndarray, covariance: np.ndarray, column: int) -> tuple[float, float]:
    """The difference in the share that a 0/1 column makes, averaged over the comments, and its standard error."""
    with_it, without = X.copy(), X.copy()
    with_it[:, column], without[:, column] = 1, 0
    first, second = expit(with_it @ beta), expit(without @ beta)
    slope = ((first * (1 - first))[:, None] * with_it - (second * (1 - second))[:, None] * without).mean(axis=0)
    return float((first - second).mean()), float(math.sqrt(max(slope @ covariance @ slope, 0)))


def mixed(X: np.ndarray, y: np.ndarray, user: np.ndarray, subreddit: np.ndarray, column: int) -> tuple[float, float]:
    """The plan's test: the coefficient of a column and its standard error in the model with random intercepts for users and subreddits; nan where the fit fails."""
    import gpboost

    try:
        model = gpboost.GPModel(group_data=np.column_stack([user, subreddit]), likelihood="bernoulli_logit", num_parallel_threads=1)
        model.fit(y=y, X=X, params={"trace": False})
        table = np.asarray(model.get_coef(std_err=True))
        return float(table[0, column]), float(table[1, column])
    except Exception:  # noqa: BLE001 - whatever the library raises, the fit gave no test
        return math.nan, math.nan


# ---------- one data set of a test

def data_set(rng: np.random.Generator, lists: dict, test: str, quota: int, rate: float, share: float, sd_subreddit: float, difference: float) -> dict:
    """A data set of one test: X, y, the users and subreddits, the column that is tested and the direction, the qualifying comments and what was read."""
    first, second, kind = TESTS[test]
    groups = first + second
    rates = {group: rate * (KNOWN_GENERATION[group] if kind == "language" else 1) for group in groups}
    drawn = sample(rng, lists, groups, {name: quota * (BASELINE_TIMES.get(test, 1) if name == "baseline" else 1) for name in groups}, rates)
    group, year = drawn["group"], drawn["year"]
    if kind == "names":  # the contexts with a gendered user name are further comments of the same cells; only young commenters count
        more = sample(rng, lists, groups, quota, rates)
        keep, keep_more = rng.random(len(group)) < YOUNG, rng.random(len(more["group"])) < YOUNG * NAMES_PER_UNKNOWN[test]
        drawn = {key: np.concatenate([drawn[key][keep], more[key][keep_more]]) for key in ("group", "year", "user", "subreddit")} | {"read": drawn["read"]}
        group, year = drawn["group"], drawn["year"]
        side = np.concatenate([np.zeros(keep.sum()), np.ones(keep_more.sum())])
    else:
        side = (group < len(first)).astype(float)
    n = len(group)
    shares = share + TREND * (year / (len(YEARS) - 1) - 0.5)
    columns = [np.ones(n)]
    if kind == "trend":
        shares = share + difference * (year / (len(YEARS) - 1) - 0.5)
        columns += [year.astype(float)] + indicators(group, len(groups))
    elif kind == "order":
        shares = shares + difference / 2 * (1 - group)  # `difference` lies between Z and X
        columns += [group.astype(float)] + indicators(year, len(YEARS))
    elif kind == "names":
        shares = shares + difference * side
        columns += [side] + indicators(year, len(YEARS)) + indicators(group, len(groups))
    else:
        shares = shares + difference * (side - 0.5)
        columns += [side] + indicators(year, len(YEARS))
        if kind == "families":
            columns += [np.isin(group, [groups.index(name) for name in groups if name.startswith("gender_political")]).astype(float)]
        if kind == "language":
            generation = np.where(side == 1, rng.choice(4, n, p=GENERATIONS["L1"]), rng.choice(4, n, p=GENERATIONS["L2"]))
            shares = shares + STEP * (1 - generation)
            columns += indicators(generation, 4)
    y = outcomes(rng, shares, drawn["user"], drawn["subreddit"], sd_subreddit)
    return {"X": np.column_stack(columns), "y": y, "user": drawn["user"], "subreddit": drawn["subreddit"], "kind": kind,
            "direction": -1 if kind == "order" else 1, "sides": (int(side.sum()), int(n - side.sum())), "read": float(drawn["read"].sum())}


def line(task: tuple) -> dict:
    """One line of a table: a test under one scenario, over its replicates."""
    test, cap, yield_name, share, sd_subreddit, difference, quota, replicates, with_mixed = task
    rng = np.random.default_rng(zlib.crc32(repr(task).encode()))
    lists = read_lists(cap)
    found = found_mixed = failed = 0
    sides, read, errors, estimates = np.zeros(2), 0.0, [], []
    for _ in range(replicates):
        data = data_set(rng, lists, test, quota, YIELD[yield_name], share, sd_subreddit, difference)
        beta, covariance = clustered(data["X"], data["y"], data["user"], data["subreddit"])
        error = math.sqrt(covariance[1, 1])
        if data["kind"] in ("sides", "families", "language", "names"):
            points, error_points = in_points(data["X"], beta, covariance, 1)
            estimates.append(points)
            errors.append(error_points)
        if data["kind"] == "names":  # confirmed if the upper end of the 90% interval lies below the margin
            found += points + 1.645 * error_points < MARGIN
        else:
            found += data["direction"] * beta[1] / error > 1.96
        if with_mixed:
            coefficient, its_error = mixed(data["X"], data["y"], data["user"], data["subreddit"], 1)
            failed += not (its_error > 0)
            found_mixed += bool(its_error > 0 and data["direction"] * coefficient / its_error > 1.96)
        sides += data["sides"]
        read += data["read"]
    return {"test": test, "cap per user and year": cap, "yield": yield_name, "share": share, "sd of subreddits": sd_subreddit, "difference": difference,
            "quota per cell": quota, "replicates": replicates, "comments of the first side": round(sides[0] / replicates), "of the second": round(sides[1] / replicates),
            "comments read": round(read / replicates), "found": f"{found / replicates:.3f}",
            "error of the difference in points": f"{100 * float(np.mean(errors)):.2f}" if errors else "",
            "spread of the estimates in points": f"{100 * float(np.std(estimates)):.2f}" if estimates else "",
            "found by the mixed model": f"{found_mixed / replicates:.3f}" if with_mixed else "", "fits without a test": failed if with_mixed else ""}


# ---------- the grids

def grid() -> list[tuple]:
    tasks = []
    for test in TESTS:
        if test in BASELINE_TIMES:
            continue  # its lines are at the end, with those for H2
        names = test in NAMES_PER_UNKNOWN
        for cap in ((1,) if test in ONE_CAP else design.CANDIDATE_CAPS):
            for share in (NAME_SHARES if names else SHARES):
                for sd_subreddit in SD_SUBREDDIT:
                    for quota in QUOTAS:
                        differences = (0.0,) if names else (DIFFERENCE,) + ((0.0,) if quota == 100 else ())
                        tasks += [(test, cap, "measured", share, sd_subreddit, difference, quota, REPLICATES, False) for difference in differences]
    # what a lower yield changes: how much is read and which lists run out, so one scenario of each test
    tasks += [(test, 1 if test in ONE_CAP else 5, "low", 0.20, 0.25, 0.0 if test in NAMES_PER_UNKNOWN else DIFFERENCE, quota, REPLICATES, False)
              for test in TESTS if test not in BASELINE_TIMES for quota in QUOTAS]
    # the trend where the share is high, for H2 ("he"), whose share is not known
    tasks += [("H1 trend", 1, "measured", share, sd_subreddit, DIFFERENCE, quota, REPLICATES, False) for share in (0.35, 0.50) for sd_subreddit in SD_SUBREDDIT for quota in QUOTAS[:3]]
    # added on 2026-12-12 after the first results: the same at the larger quotas, and the trend with a larger baseline
    tasks += [("H1 trend", 1, "measured", share, sd_subreddit, DIFFERENCE, quota, REPLICATES, False) for share in (0.35, 0.50) for sd_subreddit in SD_SUBREDDIT for quota in QUOTAS[3:]]
    tasks += [(test, 1, "measured", share, sd_subreddit, difference, quota, REPLICATES, False) for test in BASELINE_TIMES for share in SHARES + (0.35, 0.50)
              for sd_subreddit in SD_SUBREDDIT for quota in QUOTAS[:5] for difference in (DIFFERENCE,) + ((0.0,) if quota == 100 else ())]
    return tasks


def mixed_grid() -> list[tuple]:
    tests = ("H3 women, men", "H4 millennial, X", "H5 L1, L2", "H6 progressive, conservative")
    return [(test, 1 if test in ONE_CAP else 5, "measured", share, sd_subreddit, difference, quota, MIXED_REPLICATES, True)
            for test in tests for share in SHARES for sd_subreddit in (0.25, 0.5) for quota, difference in ((75, DIFFERENCE), (150, DIFFERENCE), (100, 0.0))]


def write(tasks: list[tuple], out: Path, workers: int, line=line) -> None:
    """The table of the tasks, each made by `line`. Every finished line is kept in data/power/ at once, so a run that is cut off goes on where it stopped."""
    import json

    DATA.mkdir(parents=True, exist_ok=True)
    kept = DATA / f"{out.stem}_lines.jsonl"
    done = {}
    if kept.exists():
        for entry in kept.read_text().splitlines():
            task, row = json.loads(entry)
            done[repr(tuple(task))] = row
    waiting = [task for task in tasks if repr(task) not in done]
    print(f"{len(tasks) - len(waiting)} lines kept from an earlier run, {len(waiting)} to do")
    with ProcessPoolExecutor(workers) as pool, kept.open("a") as file:
        for task, row in zip(waiting, pool.map(line, waiting, chunksize=1)):
            done[repr(task)] = row
            file.write(json.dumps([task, row]) + "\n")
            file.flush()
    lines = [done[repr(task)] for task in tasks]
    out.write_text("\n".join("\t".join(str(value) for value in row) for row in [list(lines[0])] + [list(each.values()) for each in lines]) + "\n")
    print(f"{out.name}: {len(lines)} lines")


def read_table(path: Path) -> list[dict]:
    header, *rows = [row.split("\t") for row in path.read_text().splitlines()]
    return [dict(zip(header, row)) for row in rows]


def summary(rows: list[dict]) -> list[str]:
    """Per test, cap and scenario: the smallest quota that reaches POWER, or the most that is reached."""
    said = [f"The smallest quota per cell with which a test finds its difference in at least {POWER:.0%} of the simulated data sets (power.tsv; power.py summary).",
            "Per line: the quota; the qualifying comments of the two sides (or of all groups); the comments read; the error of the difference in points.",
            "A test that does not get there has the most it reaches, with the quota at which it does. `none` is the share of data sets with a finding where there is no difference (2.5% is right).", ""]
    scenarios: dict[tuple, list[dict]] = {}
    for row in rows:
        scenarios.setdefault((row["test"], int(row["cap per user and year"]), row["yield"], row["share"], row["sd of subreddits"]), []).append(row)
    last = None
    for (test, cap, yield_name, share, sd), of_scenario in scenarios.items():
        if (test, cap, yield_name) != last:
            said.append(f"{test}; at most {cap} per user and year; yield {yield_name} ({YIELD[yield_name]:.3f})")
            last = (test, cap, yield_name)
        sized = sorted((row for row in of_scenario if float(row["difference"]) > 0 or test in NAMES_PER_UNKNOWN), key=lambda row: int(row["quota per cell"]))
        none = [row["found"] for row in of_scenario if float(row["difference"]) == 0 and test not in NAMES_PER_UNKNOWN]
        enough = [row for row in sized if float(row["found"]) >= POWER]
        row = enough[0] if enough else max(sized, key=lambda row: float(row["found"]))
        what = f"quota {row['quota per cell']:>3}" if enough else f"not reached: {float(row['found']):.0%} at quota {row['quota per cell']}"
        said.append(f"  share {share}, subreddits {sd}: {what} ({float(row['found']):.0%}); {int(row['comments of the first side']):,} and {int(row['of the second']):,} comments; "
                    f"{int(row['comments read']):,} read" + (f"; error {row['error of the difference in points']} points" if row["error of the difference in points"] else "")
                    + (f"; none {float(none[0]):.1%}" if none else ""))
    return said


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("command", choices=("lists", "run", "mixed", "summary"))
    parser.add_argument("--workers", type=int, default=6)
    args = parser.parse_args()
    if args.command == "lists":
        for cap in design.CANDIDATE_CAPS:
            print(write_lists(cap))
    elif args.command == "run":
        write(grid(), HERE / "power.tsv", args.workers)
    elif args.command == "mixed":
        write(mixed_grid(), HERE / "power_mixed.tsv", args.workers)
    else:
        (HERE / "power_summary.txt").write_text("\n".join(summary(read_table(HERE / "power.tsv"))) + "\n")
        print("power_summary.txt")


if __name__ == "__main__":
    main()
