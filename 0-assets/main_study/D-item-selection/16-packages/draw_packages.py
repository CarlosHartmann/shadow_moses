"""Step 16: the list of every cell, and the packages that are drawn from the lists.

A cell is a group of speakers in a year (design.py: the groups, the caps, the seeds). The steps
after this one read comments with a language model; they read the comments of a package, and
nothing else. This script says which comments a package has. It reads the ids, authors, subreddits,
months and groups of the target comments (../15-language-filter/data/target_comments.parquet), no
text and nothing about what the comments say.

The list of a cell
- Its members: the target comments of the year whose author is in the group. A comment is a member
  in every group of its author, so it can stand on several lists. An author who is in two groups of
  one family (both political groups) is a member of neither.
- The cap per user: of the comments that a user has in the cell, at most so many stay (design.py,
  USER_CAP); which ones, the order of md5(USER_SEED + id) decides. The cap holds per year: a user
  can stand in every year of a group. The groups of a family have the same cap, so that the groups
  that are compared are treated alike; the cap can differ between families.
- The cap per subreddit: no subreddit has more than a tenth of the list (SUBREDDIT_SHARE). Every
  subreddit keeps at most N comments, N being the largest number that is at most a tenth of what
  the cell has after the cut; which ones, the order of md5(SUBREDDIT_SEED + id) decides. A cell
  with fewer than ten subreddits can have no such N and gets an empty list.
- The order: what is left, in the order of md5(SEED + id).
The three orders are independent of each other, so what a cap keeps is spread evenly over the list:
the first n comments of a list are a random sample of what the caps leave of the cell, whatever n
is. A comment that a cap leaves out is never drawn.

A package
- plan.tsv (tracked; it does not exist before the power calculation has given the quotas) has one
  line per package and cell: package, group, year, up_to. Package p of a cell is the part of its
  list from the place after the last one that an earlier package took up to the place up_to
  ("all": to the end). A cell without a line in a package gives nothing to it.
- packages/package_NN.tsv (tracked): one line per comment and cell, with id, group, year and place.
  A comment that is drawn for two cells has two lines. It is read once, and it counts in a cell only
  if that cell drew it: a comment that was read for another cell is no part of this cell's sample,
  because it would not be a random one of it.
- Before a package is written, every earlier package is drawn again and compared with its file.
  If one differs (the target comments, the design or the plan changed), nothing is written.

Commands
- cells: cells.tsv, what every cell has under each of the caps per user that are considered
  (design.py, CANDIDATE_CAPS): its comments, those left by the cap per user, the number N of the
  cap per subreddit and how many subreddits it cuts, and the length of the list.
- draw --package N: packages/package_NN.tsv.
- check: draws every package of the plan again and compares it with its file.

Run: poetry run python 0-assets/main_study/D-item-selection/16-packages/draw_packages.py cells
     poetry run python 0-assets/main_study/D-item-selection/16-packages/draw_packages.py draw --package 1
     poetry run python 0-assets/main_study/D-item-selection/16-packages/draw_packages.py check
"""

from __future__ import annotations

import argparse
import sys
from bisect import bisect_right
from fractions import Fraction
from itertools import accumulate
from pathlib import Path

import duckdb

HERE = Path(__file__).resolve().parent
MAIN = HERE.parents[1]
sys.path[:0] = [str(HERE), str(MAIN / "shared")]
import design  # noqa: E402
from steps import step_dir  # noqa: E402

TARGETS = step_dir("15") / "data" / "target_comments.parquet"
PLAN = HERE / "plan.tsv"
PACKAGES = HERE / "packages"
HEADER = ["id", "group", "year", "place"]


def load_members(con: duckdb.DuckDBPyConnection, targets: str, families: dict[str, tuple[str, ...]] = design.FAMILIES) -> None:
    """Table `members`: one row per comment and group that has cells, with the comment's place among its author's comments of the cell."""
    con.execute("CREATE OR REPLACE TABLE families (grp VARCHAR, family VARCHAR)")
    con.executemany("INSERT INTO families VALUES (?, ?)", [(group, family) for family, groups in families.items() for group in groups])
    con.execute(f"""
        CREATE OR REPLACE TABLE members AS
        WITH comments AS (
            SELECT id, author, subreddit, left(month, 4) AS year,
                   list_concat(groups, CASE WHEN language IN ('L1', 'L2') THEN [language] ELSE CAST([] AS VARCHAR[]) END) AS names
            FROM read_parquet('{targets}')),
        spread AS (SELECT id, author, subreddit, year, unnest(names) AS grp FROM comments),
        known AS (SELECT spread.*, count(*) OVER (PARTITION BY id, family) AS of_family FROM spread JOIN families USING (grp))
        SELECT id, author, subreddit, year, grp,
               row_number() OVER (PARTITION BY grp, year, author ORDER BY md5('{design.USER_SEED}' || id), id) AS of_user
        FROM known WHERE of_family = 1""")


def allowance(counts: list[int], share: Fraction) -> int:
    """The most comments that one subreddit may give to a cell whose subreddits have `counts` comments.

    The largest number N that is at most `share` of what the cell has once every subreddit is cut to
    N. If no subreddit is above the share, that is the count of the biggest one (nothing is cut); if
    there is no such number (fewer subreddits than 1 / share), 0.
    """
    counts = sorted(counts)
    sums = [0] + list(accumulate(counts))

    def fits(most: int) -> bool:
        below = bisect_right(counts, most)
        return most <= share * (sums[below] + most * (len(counts) - below))

    if fits(counts[-1]):
        return counts[-1]
    low, high = 0, counts[-1]  # low fits, high does not; what the cell has left grows more slowly than N, so one border lies between
    while high - low > 1:
        middle = (low + high) // 2
        low, high = (middle, high) if fits(middle) else (low, middle)
    return low


def load_lists(con: duckdb.DuckDBPyConnection, caps: dict[str, int], share: Fraction = design.SUBREDDIT_SHARE) -> None:
    """Table `lists` from `members`: one row per comment and cell that the caps keep, with its place in the cell's list.

    caps: the cap per user and year of every group that gets lists. Also leaves the tables `capped`
    (what the cap per user keeps) and `allowances` (per cell, the most comments of one subreddit).
    """
    con.execute("CREATE OR REPLACE TABLE caps (grp VARCHAR, cap BIGINT)")
    con.executemany("INSERT INTO caps VALUES (?, ?)", list(caps.items()))
    con.execute(f"""
        CREATE OR REPLACE TABLE capped AS
        SELECT id, author, subreddit, year, grp,
               row_number() OVER (PARTITION BY grp, year, subreddit ORDER BY md5('{design.SUBREDDIT_SEED}' || id), id) AS of_subreddit
        FROM members JOIN caps USING (grp) WHERE of_user <= cap""")
    by_cell: dict[tuple[str, str], list[int]] = {}
    for group, year, count in con.execute("SELECT grp, year, count(*) FROM capped GROUP BY grp, year, subreddit").fetchall():
        by_cell.setdefault((group, year), []).append(count)
    con.execute("CREATE OR REPLACE TABLE allowances (grp VARCHAR, year VARCHAR, allowance BIGINT, subreddits_cut BIGINT)")
    rows = []
    for (group, year), counts in by_cell.items():
        most = allowance(counts, share)
        rows.append((group, year, most, sum(count > most for count in counts)))
    con.executemany("INSERT INTO allowances VALUES (?, ?, ?, ?)", rows)
    con.execute(f"""
        CREATE OR REPLACE TABLE lists AS
        SELECT id, author, subreddit, grp, year, row_number() OVER (PARTITION BY grp, year ORDER BY md5('{design.SEED}' || id), id) AS place
        FROM capped JOIN allowances USING (grp, year) WHERE of_subreddit <= allowance""")


def cell_rows(con: duckdb.DuckDBPyConnection, cap: int) -> list[tuple]:
    """The lines of cells.tsv for one cap per user, after load_lists: (cap, group, year, comments, left by the cap per user, N, subreddits cut, length of the list)."""
    return con.execute(f"""
        WITH whole AS (SELECT grp, year, count(*) AS comments FROM members JOIN caps USING (grp) GROUP BY ALL),
             by_user AS (SELECT grp, year, count(*) AS by_user FROM capped GROUP BY ALL),
             listed AS (SELECT grp, year, count(*) AS listed FROM lists GROUP BY ALL)
        SELECT {cap}, grp, year, comments, by_user, allowance, subreddits_cut, coalesce(listed, 0)
        FROM whole JOIN by_user USING (grp, year) JOIN allowances USING (grp, year) LEFT JOIN listed USING (grp, year)
        ORDER BY grp, year""").fetchall()


def read_plan(path: Path) -> dict[int, dict[tuple[str, str], int | None]]:
    """The plan: per package, per cell (group, year) the place up to which the package takes the cell's list (None: to the end)."""
    plan: dict[int, dict[tuple[str, str], int | None]] = {}
    lines = [line.split("\t") for line in path.read_text().splitlines() if line.strip()]
    if lines[0] != ["package", "group", "year", "up_to"]:
        raise SystemExit(f"{path.name} must begin with the line: package, group, year, up_to (separated by tabs).")
    for package, group, year, up_to in lines[1:]:
        if group not in design.GROUPS or year not in design.YEARS:
            raise SystemExit(f"{path.name}: {group} {year} is no cell (design.py).")
        cells = plan.setdefault(int(package), {})
        if (group, year) in cells:
            raise SystemExit(f"{path.name}: package {package} names {group} {year} twice.")
        cells[(group, year)] = None if up_to == "all" else int(up_to)
    if sorted(plan) != list(range(1, len(plan) + 1)):
        raise SystemExit(f"{path.name}: the packages must be numbered 1, 2, 3, ... without a gap.")
    return plan


def caps_of(plan: dict[int, dict[tuple[str, str], int | None]]) -> dict[str, int]:
    """The cap per user of every group that the plan names; stops if one is not fixed, or if the groups of a family have different caps."""
    groups = sorted({group for cells in plan.values() for group, _ in cells})
    open_caps = [group for group in groups if design.USER_CAP[group] is None]
    if open_caps:
        raise SystemExit("No cap per user is fixed for: " + ", ".join(open_caps) + " (design.py, USER_CAP). Nothing is drawn.")
    for family, members in design.FAMILIES.items():
        if len({design.USER_CAP[group] for group in members if design.USER_CAP[group] is not None}) > 1:
            raise SystemExit(f"The groups of the family {family} have different caps per user (design.py, USER_CAP). Nothing is drawn.")
    return {group: design.USER_CAP[group] for group in groups}


def package_rows(con: duckdb.DuckDBPyConnection, plan: dict[int, dict[tuple[str, str], int | None]], package: int) -> list[tuple]:
    """The lines of a package, after load_lists: (id, group, year, place), by group, year and place.

    Also leaves the tables `bounds` (the part of each list that the package takes) and `before` (how far the earlier packages took each list).
    """
    lengths = {(group, year): length for group, year, length in con.execute("SELECT grp, year, count(*) FROM lists GROUP BY ALL").fetchall()}
    taken: dict[tuple[str, str], int] = {}
    bounds, before = [], []
    for number in range(1, package + 1):
        if number == package:
            before = [(*cell, up_to) for cell, up_to in taken.items()]
        for cell, up_to in sorted(plan[number].items()):
            length = lengths.get(cell, 0)
            up_to = length if up_to is None else up_to
            if up_to > length:
                raise SystemExit(f"Package {number} asks for {cell[0]} {cell[1]} up to place {up_to}; its list has {length}.")
            if up_to < taken.get(cell, 0):
                raise SystemExit(f"Package {number} asks for {cell[0]} {cell[1]} up to place {up_to}; an earlier package took it up to {taken[cell]}.")
            if number == package:
                bounds.append((*cell, taken.get(cell, 0), up_to))
            taken[cell] = up_to
    con.execute("CREATE OR REPLACE TEMP TABLE bounds (grp VARCHAR, year VARCHAR, after BIGINT, up_to BIGINT)")
    con.execute("CREATE OR REPLACE TEMP TABLE before (grp VARCHAR, year VARCHAR, taken BIGINT)")
    if bounds:
        con.executemany("INSERT INTO bounds VALUES (?, ?, ?, ?)", bounds)
    if before:
        con.executemany("INSERT INTO before VALUES (?, ?, ?)", before)
    return con.execute("""SELECT id, grp, year, place FROM lists JOIN bounds USING (grp, year)
                          WHERE place > after AND place <= up_to ORDER BY grp, year, place""").fetchall()


def package_path(folder: Path, package: int) -> Path:
    return folder / f"package_{package:02d}.tsv"


def as_text(rows: list[tuple]) -> str:
    return "\n".join("\t".join(str(value) for value in row) for row in [HEADER] + rows) + "\n"


def draw(targets: Path, plan_path: Path, folder: Path, package: int | None) -> list[str]:
    """Check every package before `package` against its file and write `package`; with None, check every package that has a file. Returns what to print."""
    plan = read_plan(plan_path)
    if package is not None and package not in plan:
        raise SystemExit(f"{plan_path.name} has no package {package}.")
    con = duckdb.connect()
    load_members(con, str(targets))
    load_lists(con, caps_of(plan))
    said = []
    for number in sorted(plan):
        path = package_path(folder, number)
        if package is None and not path.exists():
            continue
        text = as_text(package_rows(con, plan, number))
        if number == package and not path.exists():
            folder.mkdir(exist_ok=True)
            path.write_text(text)
            rows = text.count("\n") - 1
            comments, new = con.execute("""
                SELECT count(DISTINCT id), count(DISTINCT id) FILTER (WHERE id NOT IN (
                    SELECT lists.id FROM lists JOIN before USING (grp, year) WHERE place <= taken))
                FROM lists JOIN bounds USING (grp, year) WHERE place > after AND place <= up_to""").fetchone()
            said.append(f"Package {number}: {rows:,} lines, {comments:,} comments, {new:,} of them in no earlier package. Written to {path.name}.")
            break
        if not path.exists():
            raise SystemExit(f"Package {number} has no file ({path.name}); package {package} cannot be drawn before it.")
        if path.read_text() != text:
            raise SystemExit(f"{path.name} is not what the plan, the design and the target comments give now. Nothing is written.")
        said.append(f"Package {number}: {path.name} is what the plan gives.")
        if number == package:
            break
    return said


def write_cells(targets: Path, out: Path, caps: tuple[int, ...] = design.CANDIDATE_CAPS) -> list[str]:
    """cells.tsv; returns what to print."""
    con = duckdb.connect()
    load_members(con, str(targets))
    rows, said = [], []
    for cap in caps:
        load_lists(con, {group: cap for group in design.GROUPS})
        table = cell_rows(con, cap)
        rows += table
        for group in design.GROUPS:
            of_group = [row for row in table if row[1] == group]
            empty = [row[2] for row in of_group if row[7] == 0]
            said.append(f"at most {cap:>2} per user and year: {group:30} {sum(row[3] for row in of_group):>9,} comments, {sum(row[4] for row in of_group):>9,} "
                        f"left by the cap per user, {sum(row[7] for row in of_group):>9,} on the lists" + (f"; no list in {', '.join(empty)}" if empty else ""))
    header = ["cap per user and year", "group", "year", "comments", "left by the cap per user", "most of one subreddit", "subreddits cut", "on the list"]
    out.write_text("\n".join("\t".join(str(value) for value in row) for row in [header] + rows) + "\n")
    return said


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("cells")
    commands.add_parser("draw").add_argument("--package", type=int, required=True)
    commands.add_parser("check")
    args = parser.parse_args()
    if args.command == "cells":
        said = write_cells(TARGETS, HERE / "cells.tsv")
    else:
        if not PLAN.exists():
            raise SystemExit(f"There is no {PLAN.name}: the plan is made once the power calculation has given the quotas (notes.txt).")
        said = draw(TARGETS, PLAN, PACKAGES, args.package if args.command == "draw" else None)
    print("\n".join(said))


if __name__ == "__main__":
    main()
