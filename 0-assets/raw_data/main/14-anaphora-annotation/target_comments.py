"""Step 14, part 1: the comments in which a reference to OP can be annotated, and how many there are.

A target comment is a comment shown in the rendered discussions of step 8 whose author is in step
10's table (../10-discussion-users/data/user_groups.parquet): a user of a flair group or a baseline
user. Comments of other people are context. Left out: comments written by the author of the post
(they are OP speaking, not somebody referring to OP) and template comments (step 8's bot filter,
../08-full-contexts/programmatic/work/bots/template_comments.parquet; bot accounts are not in step
10's table).

Nothing about how OP is referred to is decided here. The script only records, per comment, what the
later parts need to choose and count comments:
- the user's flair groups and route (step 10), their groups in the statement layer (step 12) and
  their L1/L2 label (step 9);
- shown: the families (gender, age, political, gender_political) in which the comment carries a
  relevant flair of the user's own group, decided as in step 13 (find_display_discussions.py), here
  for comments of every year;
- group_subreddit (the subreddit is on one of step 3a's lists) and any_flair (the comment carries
  some flair text);
- with_op (the comment contains "OP", as step 8 marks it), study_comment (it is a study comment of a rendered discussion of
  step 8), and he, she, they: the comment contains a form of that third-person pronoun (PRONOUNS).
  A comment without any of them cannot contain a pronoun for OP;
- the discussions that show it.

Writes
- data/target_comments.parquet (gitignored): one row per target comment;
- comments_per_group_month.tsv: per month and column of the table (see count_rows), the users,
  comments, comments with "OP", comments with a third-person pronoun and comments that carry the
  flair of the family;
- summary.txt: the same per year, and the totals.

Run: poetry run python 0-assets/raw_data/main/14-anaphora-annotation/target_comments.py (about 2 minutes)
"""

from __future__ import annotations

import argparse
import sys
from datetime import datetime, timezone
from pathlib import Path

import duckdb
import pyarrow as pa
import pyarrow.parquet as pq

HERE = Path(__file__).resolve().parent
MAIN = HERE.parent
sys.path.insert(0, str(MAIN / "13-display-test"))
import find_display_discussions as step13  # noqa: E402
from find_display_discussions import grouping, step10  # noqa: E402

WORK = MAIN / "08-full-contexts" / "programmatic" / "work"
TABLE = MAIN / "10-discussion-users" / "data" / "user_groups.parquet"
LAYER = MAIN / "12-statement-layer" / "data" / "all" / "statement_layer.parquet"
LABELS = MAIN / "09-native-speakers" / "lists" / "labels.tsv"
FAMILIES = step13.FAMILIES
# Forms of the third-person pronouns that can stand for one person. "s/he", "he/she", "(s)he" and "he or she"
# contain "he" or "she" as words and are found by them.
PRONOUNS = {
    "he": r"(?i)\b(he|him|his|himself)\b",
    "she": r"(?i)\b(she|her|hers|herself)\b",
    "they": r"(?i)\b(they|them|their|theirs|themself|themselves)\b",
}
BASE36 = step13.BASE36


def build(con: duckdb.DuckDBPyConnection, texts: str, posts: str, discussions: str, op_ids: str, templates: str,
          users: list[dict], layer: str, labels: str, relevant: dict, subreddits: dict[str, set[str]], out: Path) -> None:
    """data/target_comments.parquet, and the table `targets` in con."""
    con.register("users_in", pa.Table.from_pylist(users, schema=pa.schema(
        [("author", pa.string()), ("groups", pa.list_(pa.string())), ("route", pa.string())])))
    con.execute("CREATE TABLE users AS SELECT * FROM users_in")
    con.register("lists_in", pa.table({"subreddit": sorted(set().union(*subreddits.values()))}))
    con.execute("CREATE TABLE listed AS SELECT subreddit FROM lists_in")
    con.execute(f"""CREATE TABLE shown AS
        SELECT {BASE36.format('cid')} AS id, discussion_id
        FROM (SELECT discussion_id, unnest(comment_ids) AS cid FROM read_parquet('{discussions}'))""")
    con.execute("CREATE TABLE shown_in AS SELECT id, list(DISTINCT discussion_id ORDER BY discussion_id) AS discussion_ids FROM shown GROUP BY id")
    pronouns = ", ".join(f"regexp_matches(r.body, '{pattern}') AS {name}" for name, pattern in PRONOUNS.items())
    con.execute(f"""CREATE TABLE mine AS
        SELECT r.id, r.link_id, r.subreddit, lower(r.author) AS author, r.created_utc, r.flair_text,
               lower(r.subreddit) IN (SELECT subreddit FROM listed) AS group_subreddit,
               length(r.body) AS chars, {pronouns}
        FROM read_parquet('{texts}') r
        JOIN (SELECT id, author FROM read_parquet('{posts}')) p ON p.id = r.link_id
        WHERE lower(r.author) IN (SELECT author FROM users) AND r.id IN (SELECT id FROM shown_in)
          AND lower(r.author) <> lower(coalesce(p.author, '')) AND r.id NOT IN (SELECT id FROM read_parquet('{templates}'))""")
    # The families in which the comment carries a relevant flair of the user's own group (step 13's level 1).
    pairs = con.execute("""SELECT DISTINCT subreddit, flair_text FROM mine
                           WHERE group_subreddit AND flair_text IS NOT NULL AND trim(flair_text) <> ''""").fetchall()
    con.register("shows_in", pa.Table.from_pylist(step13.flair_rows(pairs, relevant, subreddits), schema=pa.schema(
        [("subreddit", pa.string()), ("flair_text", pa.string()), ("family", pa.string()), ("shown", pa.string())])))
    con.execute("CREATE TABLE shows AS SELECT DISTINCT * FROM shows_in")
    family_of = "CASE " + " ".join(
        f"WHEN g LIKE '{family}\\_%' ESCAPE '\\' THEN '{family}'" for family in ("gender_political", "political", "gender", "age")) + " END"
    con.execute(f"""CREATE TABLE shown_families AS
        SELECT m.id, list(DISTINCT s.family ORDER BY s.family) AS shown
        FROM mine m JOIN shows s ON s.subreddit = m.subreddit AND s.flair_text = m.flair_text
        JOIN users u ON u.author = m.author
        WHERE s.shown = 'age' AND list_bool_or(list_transform(u.groups, g -> {family_of} = 'age'))
           OR s.shown <> 'age' AND list_contains(u.groups, s.shown)
        GROUP BY m.id""")
    con.execute(f"""CREATE TABLE targets AS
        SELECT 't1_' || lower(to_base(m.id, 36)) AS id, 't3_' || lower(to_base(m.link_id, 36)) AS link_id, m.subreddit, m.author,
               m.created_utc, strftime(to_timestamp(m.created_utc) AT TIME ZONE 'UTC', '%Y-%m') AS month,
               u.groups, u.route, coalesce(y.groups, []) AS layer_groups, coalesce(b.label, 'ambiguous') AS language,
               coalesce(f.shown, []) AS shown, m.group_subreddit,
               nullif(trim(regexp_replace(m.flair_text, '[​‌‍﻿]', '', 'g')), '') IS NOT NULL AS any_flair,
               o.id IS NOT NULL AS with_op, e.id IS NOT NULL AS study_comment, m.he, m.she, m.they, m.chars, s.discussion_ids
        FROM mine m
        JOIN users u USING (author)
        JOIN shown_in s USING (id)
        LEFT JOIN shown_families f USING (id)
        LEFT JOIN (SELECT DISTINCT id FROM read_parquet('{op_ids}')) o USING (id)
        LEFT JOIN (SELECT DISTINCT {BASE36.format('cid')} AS id
                   FROM (SELECT unnest(study_comments) AS cid FROM read_parquet('{discussions}'))) e USING (id)
        LEFT JOIN read_parquet('{layer}') y ON y.author = m.author
        LEFT JOIN (SELECT lower(author) AS author, label FROM read_csv('{labels}', delim = '\t', header = true, quote = '', all_varchar = true)) b
               ON b.author = m.author
        ORDER BY m.created_utc, m.id""")
    out.mkdir(parents=True, exist_ok=True)
    con.execute(f"COPY targets TO '{out / 'target_comments.parquet'}' (FORMAT parquet, COMPRESSION zstd)")


def count_rows(con: duckdb.DuckDBPyConnection, span: str = "month") -> list[tuple]:
    """(period, kind, column, users, comments, with OP, with a pronoun, with the flair) for every column of the table.

    span: the SQL expression of the period ("month", "substr(month, 1, 4)" for years, "'all'").
    The columns (decisions of the author of 2026-11-26, ../decisions_taken.txt):
    - kind "flair group": every flair group of step 10. All comments of the group's users, wherever they are;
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
    cells = "count(DISTINCT author), count(*), count(*) FILTER (WHERE with_op), count(*) FILTER (WHERE he OR she OR they)"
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


HEADER = "kind\tcolumn\tusers\tcomments\twith 'OP'\twith a third-person pronoun\twith the flair of the family"


def summary(con: duckdb.DuckDBPyConnection) -> list[str]:
    one = lambda query: con.execute(query).fetchone()  # noqa: E731
    total, users, with_op, seeds, pronoun, both = one("""
        SELECT count(*), count(DISTINCT author), count(*) FILTER (WHERE with_op), count(*) FILTER (WHERE study_comment),
               count(*) FILTER (WHERE he OR she OR they), count(*) FILTER (WHERE with_op AND (he OR she OR they)) FROM targets""")
    lines = [f"Run of {datetime.now(timezone.utc):%Y-%m-%d %H:%M} UTC.",
             f"Target comments (shown in the discussions, by a user of step 10's table, not by the post's author, no template): {total:,}, by {users:,} users.",
             f"With 'OP': {with_op:,} (study comments of step 8: {seeds:,}). With a third-person pronoun (he, she or they): {pronoun:,}; "
             f"with 'OP' and such a pronoun: {both:,}.",
             f"In {one('SELECT count(DISTINCT d) FROM (SELECT unnest(discussion_ids) AS d FROM targets)')[0]:,} discussions; "
             f"{one('SELECT count(DISTINCT d) FROM (SELECT unnest(discussion_ids) AS d FROM targets WHERE he OR she OR they)')[0]:,} of them "
             "show a target comment with a third-person pronoun.",
             "", "All years", HEADER]
    for _, kind, column, *cells in count_rows(con, "'all'"):
        lines.append(f"{kind}\t{column}\t" + "\t".join(f"{cell:,}" for cell in cells))
    lines += ["", "Per year", "year\t" + HEADER]
    for year, kind, column, *cells in count_rows(con, "substr(month, 1, 4)"):
        lines.append(f"{year}\t{kind}\t{column}\t" + "\t".join(f"{cell:,}" for cell in cells))
    lines += ["", "By language label of step 9 (comments, with 'OP', with a third-person pronoun, users)"]
    for label, *cells in con.execute("""SELECT language, count(*), count(*) FILTER (WHERE with_op), count(*) FILTER (WHERE he OR she OR they),
                                               count(DISTINCT author) FROM targets GROUP BY 1 ORDER BY 1""").fetchall():
        lines.append(f"{label}\t" + "\t".join(f"{cell:,}" for cell in cells))
    return lines


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--work-dir", type=Path, default=WORK)
    parser.add_argument("--out", type=Path, default=HERE)
    args = parser.parse_args()
    users = pq.read_table(TABLE, columns=["author", "groups", "route"]).to_pylist()
    notes = step10.flair_annotations(step10.HERE)
    con = duckdb.connect()
    con.execute(f"SET temp_directory = '{args.out / 'data' / 'duckdb_tmp'}'")
    work = args.work_dir
    build(con, str(work / "texts" / "RC" / "*.parquet"), str(work / "texts" / "RS" / "*.parquet"), str(work / "discussions" / "part-*.parquet"),
          str(work / "op_ids.parquet"), str(work / "bots" / "template_comments.parquet"), users, str(LAYER), str(LABELS), notes["relevant"],
          grouping.GROUP_SUBREDDITS, args.out / "data")
    rows = count_rows(con)
    (args.out / "comments_per_group_month.tsv").write_text(
        "month\t" + HEADER + "\n" + "".join("\t".join(str(cell) for cell in row) + "\n" for row in rows))
    lines = summary(con)
    (args.out / "summary.txt").write_text("\n".join(lines) + "\n")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
