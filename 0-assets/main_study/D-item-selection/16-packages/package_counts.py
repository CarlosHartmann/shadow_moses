"""Step 16: how many comments of each cell are left after each step. Counts, and nothing else.

Whether another package is processed depends only on how many comments of a cell qualify, never on
what their anaphora are, and the outcome stays unseen until the processing is through
(../../decisions_taken.txt, "How much is annotated, and how"). This script is what may be looked at
in between. It reads
- the packages that were drawn (packages/package_NN.tsv; draw_packages.py);
- from each step that reads the packages, which comments it judged and which of them it kept. Each
  step writes that into files of its own, with the columns id and kept (true: the comment is left
  after the step), in
      17a: ../17-op-meaning/data/packages/17a/*.parquet    no "OP" of the comment can be the poster: not kept
      17b: ../17-op-meaning/data/packages/17b/*.parquet    kept if an "OP" means the original poster
      18:  ../18-op-knowledge/data/packages/18/*.parquet   kept if OP's gender was unknown
      19:  ../../E-annotation/19-anaphora-annotation/data/packages/19/*.parquet
                                                           kept if the comment has an anaphor that counts
  It reads these two columns and no others, and no other file of those steps. What step 19 found in
  a comment is in other files, which this script does not open;
- the author and the subreddit of the comments that qualify
  (../15-language-filter/data/target_comments.parquet), to say how many of them the heaviest user
  and the biggest subreddit of a cell have;
- quotas.tsv, if there is one (group, year, quota: the qualifying comments at which a cell is full).

A comment qualifies if every step kept it. It waits if a step has not judged it yet and no step
before that one dropped it. A comment that was drawn for several cells counts in each of them.

Writes package_counts.tsv (tracked: it is the record of what was known when the next package was
decided): per cell and per group over all years, the comments drawn, those left after each step,
those waiting, the most qualifying comments of one user and of one subreddit, and the quota.

Run: poetry run python 0-assets/main_study/D-item-selection/16-packages/package_counts.py
"""

from __future__ import annotations

import sys
from pathlib import Path

import duckdb

HERE = Path(__file__).resolve().parent
MAIN = HERE.parents[1]
sys.path[:0] = [str(HERE), str(MAIN / "shared")]
import design  # noqa: E402
from steps import step_dir  # noqa: E402

TARGETS = step_dir("15") / "data" / "target_comments.parquet"
PACKAGES = HERE / "packages"
QUOTAS = HERE / "quotas.tsv"
STEPS = {
    "17a": step_dir("17") / "data" / "packages" / "17a",
    "17b": step_dir("17") / "data" / "packages" / "17b",
    "18": step_dir("18") / "data" / "packages" / "18",
    "19": step_dir("19") / "data" / "packages" / "19",
}


def load(con: duckdb.DuckDBPyConnection, packages: Path, steps: dict[str, Path], targets: Path) -> None:
    """Table `state`: one row per comment and cell that was drawn, with what each step said about the comment, its author and its subreddit."""
    files = sorted(packages.glob("package_*.tsv")) if packages.exists() else []
    con.execute("CREATE TABLE drawn (id VARCHAR, grp VARCHAR, year VARCHAR)")
    for path in files:
        con.execute(f"INSERT INTO drawn SELECT id, \"group\", CAST(year AS VARCHAR) FROM read_csv('{path}', delim='\t', header=true, all_varchar=true)")
    for step, folder in steps.items():
        con.execute(f'CREATE TABLE "judged_{step}" (id VARCHAR, kept BOOLEAN)')
        results = sorted(folder.glob("*.parquet")) if folder.exists() else []
        if results:
            con.execute(f'INSERT INTO "judged_{step}" SELECT DISTINCT id, kept FROM read_parquet({[str(path) for path in results]})')
        twice = con.execute(f'SELECT count(*) - count(DISTINCT id) FROM "judged_{step}"').fetchone()[0]
        if twice:
            raise SystemExit(f"Step {step}: {twice} comments are both kept and not kept in the files of {folder}.")
    kept = ", ".join(f'"judged_{step}".kept AS "{step}"' for step in steps)
    joins = " ".join(f'LEFT JOIN "judged_{step}" USING (id)' for step in steps)
    con.execute(f"""CREATE TABLE state AS SELECT drawn.id, grp, year, author, subreddit, {kept}
                    FROM drawn {joins} LEFT JOIN (SELECT id, author, subreddit FROM read_parquet('{targets}')) USING (id)""")


def count_rows(con: duckdb.DuckDBPyConnection, steps: list[str], quotas: dict[tuple[str, str], int] | None = None) -> list[list]:
    """The lines of package_counts.tsv, after load: per cell, and per group with the year "all"."""
    through = [" AND ".join(f'"{step}"' for step in steps[:place + 1]) for place in range(len(steps))]  # left after each step
    dropped = " OR ".join(f'({" AND ".join([f"{chr(34)}{before}{chr(34)}" for before in steps[:place]] + [f"NOT {chr(34)}{step}{chr(34)}"])})' for place, step in enumerate(steps))
    rows = []
    for year in ("year", "'all'"):
        counted = ", ".join(f"count(*) FILTER (WHERE {condition})" for condition in through)
        table = con.execute(f"""
            WITH cells AS (SELECT grp, {year} AS span, count(*) AS drawn, {counted}, count(*) FILTER (WHERE {dropped}) AS dropped FROM state GROUP BY ALL),
                 users AS (SELECT grp, span, max(n) AS of_user FROM (SELECT grp, {year} AS span, author, count(*) AS n FROM state WHERE {through[-1]} GROUP BY ALL) GROUP BY ALL),
                 subreddits AS (SELECT grp, span, max(n) AS of_subreddit FROM (SELECT grp, {year} AS span, subreddit, count(*) AS n FROM state WHERE {through[-1]} GROUP BY ALL) GROUP BY ALL)
            SELECT cells.*, coalesce(of_user, 0), coalesce(of_subreddit, 0) FROM cells LEFT JOIN users USING (grp, span) LEFT JOIN subreddits USING (grp, span)
            ORDER BY grp, span""").fetchall()
        for group, span, drawn, *rest in table:
            left, (out, of_user, of_subreddit) = rest[:len(steps)], rest[len(steps):]
            quota = "" if quotas is None else (quotas.get((group, span), "") if span != "all" else sum(value for (name, _), value in quotas.items() if name == group))
            rows.append([group, span, drawn, *left, drawn - out - left[-1], of_user, of_subreddit, quota])
    order = {group: place for place, group in enumerate(design.GROUPS)}
    return sorted(rows, key=lambda row: (order.get(row[0], len(order)), row[0], row[1]))


def read_quotas(path: Path) -> dict[tuple[str, str], int] | None:
    if not path.exists():
        return None
    lines = [line.split("\t") for line in path.read_text().splitlines()[1:] if line.strip()]
    return {(group, year): int(quota) for group, year, quota in lines}


def header(steps: list[str]) -> list[str]:
    return (["group", "year", "drawn"] + [f"left after step {step}" for step in steps[:-1]] + [f"left after step {steps[-1]} (qualify)", "waiting",
            "most qualifying of one user", "most qualifying of one subreddit", "quota"])


def main() -> None:
    con = duckdb.connect()
    load(con, PACKAGES, STEPS, TARGETS)
    steps = list(STEPS)
    rows = count_rows(con, steps, read_quotas(QUOTAS))
    if not rows:
        print("No package is drawn yet; nothing is written.")
        return
    (HERE / "package_counts.tsv").write_text("\n".join("\t".join(str(value) for value in row) for row in [header(steps)] + rows) + "\n")
    for row in rows:
        if row[1] == "all":
            quota = f" of a quota of {row[-1]:,}" if row[-1] != "" else ""
            print(f"{row[0]:30} drawn {row[2]:>8,}; left after " + ", ".join(f"{step} {left:>7,}" for step, left in zip(steps, row[3:3 + len(steps)]))
                  + f"{quota}; waiting {row[3 + len(steps)]:>7,}; most of one user {row[-3]}, of one subreddit {row[-2]}")


if __name__ == "__main__":
    main()
