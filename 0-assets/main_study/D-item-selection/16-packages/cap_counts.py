"""Step 16, a count before anything is drawn: what caps per user and per subreddit would leave of each group.

No one source is to make up too much of the data that are tested: heavy users and big subreddits
are capped when the comments are selected (../../decisions_taken.txt, 2026-12-04). The values of
the caps are the author's to choose. This script gives the figures for the choice. It counts
comments, users and subreddits; it reads no text and nothing about what the comments say.

It reads the target comments (../15-language-filter/data/target_comments.parquet) and counts per
group: every flair group and the baseline (a comment counts in every group of its author), and
the language labels L1 and L2 as groups of their own.

cap_counts.tsv, one line per group:
- comments, users, subreddits;
- how concentrated the group is: the comments of its heaviest user, the share of its comments that
  the heaviest 1% of its users wrote, its biggest subreddit and that subreddit's share;
- the comments that are left if a user gives at most 1, 3, 5, 10 or 20 comments to the group;
- the comments that are left if, after a cap of 5 per user, no subreddit gives more than 5%, 10% or
  20% of what the cap per user left (what a subreddit has beyond that is cut; the shares are of the
  number before the cut, so after it the biggest subreddit has somewhat more than the named share).
cap_counts_by_year.tsv: per group and year, the comments, and those left with a cap of 5 per user
in the group over all years and no subreddit above 10% within the year. A user's comments under a
cap are their first in the order of md5(SEED + comment id), the order in which packages would be
drawn, so the years of a heavy user's comments are a random part of their years.
cap_counts_per_user_and_year.tsv: per group and year, the comments, the users, and the comments
left if a user gives at most 1, 3, 5 or 10 comments to the group in that year (the cap that the
author chose on 2026-12-08: a user may be sampled again in another year, because users may change
how they speak).

Run: poetry run python 0-assets/main_study/D-item-selection/16-packages/cap_counts.py
"""

from __future__ import annotations

import sys
from pathlib import Path

import duckdb

HERE = Path(__file__).resolve().parent
MAIN = HERE.parents[1]
sys.path.insert(0, str(MAIN / "shared"))
from steps import step_dir  # noqa: E402

TARGETS = step_dir("15") / "data" / "target_comments.parquet"
SEED = "packages-2026-12-05:"
USER_CAPS = (1, 3, 5, 10, 20)
SHARES = (0.05, 0.10, 0.20)
BY_YEAR = (5, 0.10)  # the cap per user and the share per subreddit of cap_counts_by_year.tsv
YEAR_CAPS = (1, 3, 5, 10)  # the caps per user and year of cap_counts_per_user_and_year.tsv


def load(con: duckdb.DuckDBPyConnection, targets: str) -> None:
    """Table `members`: one row per comment and group, with the comment's place among its author's comments in the group."""
    con.execute(f"""
        CREATE TABLE members AS
        WITH spread AS (
            SELECT id, author, subreddit, left(month, 4) AS year, unnest(groups) AS grp FROM read_parquet('{targets}')
            UNION ALL
            SELECT id, author, subreddit, left(month, 4), language FROM read_parquet('{targets}') WHERE language IN ('L1', 'L2'))
        SELECT *, row_number() OVER (PARTITION BY grp, author ORDER BY md5('{SEED}' || id)) AS place,
               row_number() OVER (PARTITION BY grp, author, year ORDER BY md5('{SEED}' || id)) AS place_in_year FROM spread""")


def groups(con: duckdb.DuckDBPyConnection) -> list[list]:
    """The lines of cap_counts.tsv."""
    rows = []
    names = [row[0] for row in con.execute("SELECT grp FROM members GROUP BY 1 ORDER BY 1").fetchall()]
    for name in names:
        con.execute("CREATE OR REPLACE TEMP TABLE one AS SELECT * FROM members WHERE grp = ?", [name])
        comments, users, subreddits = con.execute("SELECT count(*), count(DISTINCT author), count(DISTINCT subreddit) FROM one").fetchone()
        per_user = [row[0] for row in con.execute("SELECT count(*) FROM one GROUP BY author ORDER BY 1 DESC").fetchall()]
        top = max(1, round(users / 100))
        biggest, of_biggest = con.execute("SELECT subreddit, count(*) FROM one GROUP BY 1 ORDER BY 2 DESC, 1 LIMIT 1").fetchone()
        row = [name, comments, users, subreddits, per_user[0], round(sum(per_user[:top]) / comments, 4), biggest, round(of_biggest / comments, 4)]
        row += [sum(min(count, cap) for count in per_user) for cap in USER_CAPS]
        capped = [row[0] for row in con.execute("SELECT count(*) FROM one WHERE place <= 5 GROUP BY subreddit").fetchall()]
        row += [round(sum(min(count, share * sum(capped)) for count in capped)) for share in SHARES]
        rows.append(row)
    return rows


def years(con: duckdb.DuckDBPyConnection, cap: int, share: float) -> list[tuple]:
    """The lines of cap_counts_by_year.tsv: group, year, comments, comments left."""
    return con.execute(f"""
        WITH capped AS (SELECT grp, year, subreddit, count(*) AS n FROM members WHERE place <= {cap} GROUP BY 1, 2, 3),
             totals AS (SELECT grp, year, sum(n) AS total FROM capped GROUP BY 1, 2),
             kept AS (SELECT grp, year, cast(round(sum(least(n, {share} * total))) AS BIGINT) AS kept FROM capped JOIN totals USING (grp, year) GROUP BY 1, 2),
             whole AS (SELECT grp, year, count(*) AS comments FROM members GROUP BY 1, 2)
        SELECT grp, year, comments, coalesce(kept, 0) FROM whole LEFT JOIN kept USING (grp, year) ORDER BY 1, 2""").fetchall()


def user_years(con: duckdb.DuckDBPyConnection, caps: tuple[int, ...] = YEAR_CAPS) -> list[tuple]:
    """The lines of cap_counts_per_user_and_year.tsv: group, year, comments, users, and the comments left under each cap per user and year."""
    left = ", ".join(f"count(*) FILTER (WHERE place_in_year <= {cap})" for cap in caps)
    return con.execute(f"SELECT grp, year, count(*), count(DISTINCT author), {left} FROM members GROUP BY 1, 2 ORDER BY 1, 2").fetchall()


def write(path: Path, header: list[str], rows: list) -> None:
    path.write_text("\n".join("\t".join(str(value) for value in row) for row in [header] + list(rows)) + "\n")


def main() -> None:
    con = duckdb.connect()
    load(con, str(TARGETS))
    header = (["group", "comments", "users", "subreddits", "comments of the heaviest user", "share of the heaviest 1% of users", "biggest subreddit", "its share"]
              + [f"left with at most {cap} per user" for cap in USER_CAPS]
              + [f"left with at most 5 per user and {share:.0%} per subreddit" for share in SHARES])
    table = groups(con)
    write(HERE / "cap_counts.tsv", header, table)
    write(HERE / "cap_counts_by_year.tsv", ["group", "year", "comments", f"left with at most {BY_YEAR[0]} per user and {BY_YEAR[1]:.0%} per subreddit and year"], years(con, *BY_YEAR))
    by_user_year = user_years(con)
    write(HERE / "cap_counts_per_user_and_year.tsv", ["group", "year", "comments", "users"] + [f"left with at most {cap} per user and year" for cap in YEAR_CAPS], by_user_year)
    for name in sorted({row[0] for row in by_user_year}):
        sums = [sum(row[place] for row in by_user_year if row[0] == name) for place in range(4, 4 + len(YEAR_CAPS))]
        print(f"{name:32} per user and year, at most " + "; ".join(f"{cap}: {left:>9,}" for cap, left in zip(YEAR_CAPS, sums)))
    for row in table:
        print(f"{row[0]:32} {row[1]:>10,} comments {row[2]:>8,} users; heaviest 1%: {row[5]:.0%}; {row[6]} {row[7]:.0%}; cap 5: {row[10]:>9,}; and 10% per subreddit: {row[14]:>9,}")


if __name__ == "__main__":
    main()
