"""Step 15, part 4: the target comments (the comments with "OP" that are in English), and how many there are.

A target comment is a comment with "OP" that passed the screen of step 14
(../14-moderation-filter/data/comments.parquet) and is not on
the list of comments that are not in English, data/not_english.parquet (review_language.py; column
id). The comments on the list are dropped, not flagged: the later steps read only
data/target_comments.parquet.

As long as the list does not exist (the language filter has not been run over the material), every
comment that passed the screen is taken, and summary.txt says so in its first lines.

Writes
- data/target_comments.parquet (gitignored): one row per target comment, the columns of step 14's
  table;
- comments_per_group_month.tsv: per month and column of the table (see count_rows), the users,
  comments, "OP" tokens and comments that carry the flair of the family;
- summary.txt: the same per year, and the totals.

Run: poetry run python 0-assets/main_study/D-item-selection/15-language-filter/target_comments.py
"""

from __future__ import annotations

import argparse
import sys
from datetime import datetime, timezone
from pathlib import Path

import duckdb

HERE = Path(__file__).resolve().parent
MAIN = HERE.parents[1]
sys.path.insert(0, str(MAIN / "shared"))
from steps import step_dir  # noqa: E402

PASSED = step_dir("14") / "data" / "comments.parquet"


def load(con: duckdb.DuckDBPyConnection, comments: Path, not_english: Path) -> tuple[int, int | None]:
    """The table `targets` in con; returns the number of comments read and of those dropped (None: there is no list)."""
    total = con.execute(f"SELECT count(*) FROM read_parquet('{comments}')").fetchone()[0]
    if not not_english.exists():
        con.execute(f"CREATE TABLE targets AS SELECT * FROM read_parquet('{comments}') ORDER BY created_utc, id")
        return total, None
    con.execute(f"""CREATE TABLE targets AS SELECT * FROM read_parquet('{comments}')
                    WHERE id NOT IN (SELECT id FROM read_parquet('{not_english}')) ORDER BY created_utc, id""")
    return total, total - con.execute("SELECT count(*) FROM targets").fetchone()[0]


def count_rows(con: duckdb.DuckDBPyConnection, span: str = "month") -> list[tuple]:
    """(period, kind, column, users, comments, "OP" tokens, with the flair) for every column of the table.

    span: the SQL expression of the period ("month", "substr(month, 1, 4)" for years, "'all'").
    The columns (decisions of the author of 2026-11-26, ../../decisions_taken.txt):
    - kind "flair group": every flair group of step 9. All comments of the group's users, wherever they are;
      "with the flair" are those that carry the user's relevant flair of the group's family.
    - kind "known, not shown": the groups of the statement layer (gender and age), for users who have no flair
      group of that family (a flair user of another family, or a baseline user).
    - kind "baseline": the baseline users, and "baseline, nothing known" for those of them without any group in
      the statement layer.
    A comment counts once in every column that its author belongs to.
    """
    family_of = lambda name: (f"CASE WHEN {name} LIKE 'gender\\_political\\_%' ESCAPE '\\' THEN 'gender_political' "  # noqa: E731
                              f"WHEN {name} LIKE 'political\\_%' ESCAPE '\\' THEN 'political' "
                              f"WHEN {name} LIKE 'gender\\_%' ESCAPE '\\' THEN 'gender' WHEN {name} LIKE 'age\\_%' ESCAPE '\\' THEN 'age' "
                              f"ELSE '' END")
    cells = "count(DISTINCT author), count(*), sum(tokens)"
    return con.execute(f"""
        SELECT {span} AS period, 'flair group' AS kind, g AS col, {cells}, count(*) FILTER (WHERE list_contains(shown, {family_of('g')}))
        FROM (SELECT unnest(groups) AS g, * FROM targets) WHERE g <> 'baseline' GROUP BY ALL
        UNION ALL
        SELECT {span}, 'known, not shown', g, {cells}, 0
        FROM (SELECT unnest(layer_groups) AS g, * FROM targets)
        WHERE NOT list_contains(list_transform(groups, x -> {family_of('x')}), {family_of('g')}) GROUP BY ALL
        UNION ALL
        SELECT {span}, 'baseline', 'baseline', {cells}, 0 FROM targets WHERE list_contains(groups, 'baseline') GROUP BY ALL
        UNION ALL
        SELECT {span}, 'baseline', 'baseline, nothing known', {cells}, 0 FROM targets
        WHERE list_contains(groups, 'baseline') AND len(layer_groups) = 0 GROUP BY ALL
        ORDER BY 1, 2, 3""").fetchall()


HEADER = "kind\tcolumn\tusers\tcomments\t'OP' tokens\twith the flair of the family"


def summary(con: duckdb.DuckDBPyConnection) -> list[str]:
    one = lambda query: con.execute(query).fetchone()  # noqa: E731
    total, users, tokens, seeds, several = one("""
        SELECT count(*), count(DISTINCT author), sum(tokens), count(*) FILTER (WHERE study_comment), count(*) FILTER (WHERE tokens > 1)
        FROM targets""")
    lines = [f"Run of {datetime.now(timezone.utc):%Y-%m-%d %H:%M} UTC.",
             f"Target comments (with 'OP', shown in the discussions, by a user of step 9's table, not by the post's author, no template): "
             f"{total:,}, by {users:,} users.",
             f"'OP' tokens: {tokens:,}; comments with more than one: {several:,}. Study comments of step 13: {seeds:,}.",
             f"In {one('SELECT count(DISTINCT d) FROM (SELECT unnest(discussion_ids) AS d FROM targets)')[0]:,} discussions.",
             "", "All years", HEADER]
    for _, kind, column, *cells in count_rows(con, "'all'"):
        lines.append(f"{kind}\t{column}\t" + "\t".join(f"{cell:,}" for cell in cells))
    lines += ["", "Per year", "year\t" + HEADER]
    for year, kind, column, *cells in count_rows(con, "substr(month, 1, 4)"):
        lines.append(f"{year}\t{kind}\t{column}\t" + "\t".join(f"{cell:,}" for cell in cells))
    lines += ["", "By language label of step 8 (comments, 'OP' tokens, users)"]
    for label, *cells in con.execute("""SELECT language, count(*), sum(tokens), count(DISTINCT author) FROM targets GROUP BY 1 ORDER BY 1""").fetchall():
        lines.append(f"{label}\t" + "\t".join(f"{cell:,}" for cell in cells))
    return lines


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--out", type=Path, default=HERE)
    args = parser.parse_args()
    con = duckdb.connect()
    total, dropped = load(con, PASSED, args.out / "data" / "not_english.parquet")
    con.execute(f"COPY targets TO '{args.out / 'data' / 'target_comments.parquet'}' (FORMAT parquet, COMPRESSION zstd)")
    rows = count_rows(con)
    (args.out / "comments_per_group_month.tsv").write_text(
        "month\t" + HEADER + "\n" + "".join("\t".join(str(cell) for cell in row) + "\n" for row in rows))
    language = (f"Comments with 'OP' that passed the screen of step 14: {total:,}. The language filter has not been run over the material: "
                "there is no list of comments that are not in English, and every one of these comments is taken."
                if dropped is None else f"Comments with 'OP' that passed the screen of step 14: {total:,}; not in English and dropped: {dropped:,}.")
    lines = summary(con)
    lines[1:1] = [language]
    (args.out / "summary.txt").write_text("\n".join(lines) + "\n")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
