"""Step 14, part 1: the comments with "OP" that the study can use, before anything is taken out of them.

A comment is taken if it contains "OP" (as step 13 marks it: ../../C-discussion-threads/13-trees-rebuild/work/
op_ids.parquet), is shown in the rendered discussions of step 13, and its author is in step 9's
table (../../B-speakers/09-discussion-users/data/user_groups.parquet): a user of a flair group or a baseline
user. Left out: comments written by the author of the post (they are OP speaking, not somebody
referring to OP) and template comments (step 13's bot filter, work/bots/template_comments.parquet;
bot accounts are not in step 9's table), and comments that a user wrote as a moderator or an
admin (the field "distinguished" of the comment: mostly notices of removal and reminders of the
rules, many of them the same text; decision of the author of 2026-12-03). Comments without "OP" are not part of the study
(decision of the author of 2026-12-01, ../../decisions_taken.txt): an anaphor counts only after an
"OP" in the same comment.

Neither what a comment holds, nor its language, nor what its "OP" means is decided here. The script records, per
comment, what the later parts need to choose and count comments:
- the user's flair groups and route (step 9), their groups in the statement layer (step 11) and
  their L1/L2 label (step 8);
- shown: the families (gender, age, political, gender_political) in which the comment carries a
  relevant flair of the user's own group, decided as in step 12 (find_display_discussions.py), here
  for comments of every year;
- group_subreddit (the subreddit is on one of step 3a's lists) and any_flair (the comment carries
  some flair text);
- tokens (the number of "OP" tokens, step 1's pattern \bOP\b) and study_comment (it is a study
  comment of a rendered discussion of step 13);
- the discussions that show it.

Writes data/comments_with_op.parquet (gitignored): one row per comment. The screen of this step
(local_screen.py, moderation.py, screened_comments.py) and then the language filter of step 15 take
comments out of it; what is left are the target comments (../15-language-filter/target_comments.py).

Run: poetry run python 0-assets/main_study/D-item-selection/14-moderation-filter/comments_with_op.py (about 2 minutes)
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import duckdb
import pyarrow as pa
import pyarrow.parquet as pq

HERE = Path(__file__).resolve().parent
MAIN = HERE.parents[1]
sys.path.insert(0, str(MAIN / "shared"))
from steps import step_dir  # noqa: E402
sys.path.insert(0, str(step_dir("12")))
import find_display_discussions as step12  # noqa: E402
from find_display_discussions import grouping, step9  # noqa: E402

WORK = step_dir("13") / "work"
TABLE = step_dir("09") / "data" / "user_groups.parquet"
LAYER = step_dir("11") / "data" / "all" / "statement_layer.parquet"
LABELS = step_dir("08") / "lists" / "labels.tsv"
FAMILIES = step12.FAMILIES
TOKEN = r"\bOP\b"  # the pattern of step 1's extraction (case-sensitive)
BASE36 = step12.BASE36


def build(con: duckdb.DuckDBPyConnection, texts: str, posts: str, discussions: str, op_ids: str, templates: str,
          users: list[dict], layer: str, labels: str, relevant: dict, subreddits: dict[str, set[str]], out: Path) -> None:
    """data/comments_with_op.parquet, and the table `targets` in con."""
    con.register("users_in", pa.Table.from_pylist(users, schema=pa.schema(
        [("author", pa.string()), ("groups", pa.list_(pa.string())), ("route", pa.string())])))
    con.execute("CREATE TABLE users AS SELECT * FROM users_in")
    con.register("lists_in", pa.table({"subreddit": sorted(set().union(*subreddits.values()))}))
    con.execute("CREATE TABLE listed AS SELECT subreddit FROM lists_in")
    con.execute(f"""CREATE TABLE shown AS
        SELECT {BASE36.format('cid')} AS id, discussion_id
        FROM (SELECT discussion_id, unnest(comment_ids) AS cid FROM read_parquet('{discussions}'))""")
    con.execute("CREATE TABLE shown_in AS SELECT id, list(DISTINCT discussion_id ORDER BY discussion_id) AS discussion_ids FROM shown GROUP BY id")
    con.execute(f"""CREATE TABLE mine AS
        SELECT r.id, r.link_id, r.subreddit, lower(r.author) AS author, r.created_utc, r.flair_text,
               lower(r.subreddit) IN (SELECT subreddit FROM listed) AS group_subreddit,
               length(r.body) AS chars, len(regexp_extract_all(r.body, '{TOKEN}')) AS tokens
        FROM read_parquet('{texts}') r
        JOIN (SELECT id, author FROM read_parquet('{posts}')) p ON p.id = r.link_id
        WHERE r.id IN (SELECT id FROM read_parquet('{op_ids}')) AND lower(r.author) IN (SELECT author FROM users)
          AND r.id IN (SELECT id FROM shown_in)
          AND lower(r.author) <> lower(coalesce(p.author, '')) AND r.id NOT IN (SELECT id FROM read_parquet('{templates}'))
          AND r.distinguished IS NULL""")
    # The families in which the comment carries a relevant flair of the user's own group (step 12's level 1).
    pairs = con.execute("""SELECT DISTINCT subreddit, flair_text FROM mine
                           WHERE group_subreddit AND flair_text IS NOT NULL AND trim(flair_text) <> ''""").fetchall()
    con.register("shows_in", pa.Table.from_pylist(step12.flair_rows(pairs, relevant, subreddits), schema=pa.schema(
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
               m.tokens, e.id IS NOT NULL AS study_comment, m.chars, s.discussion_ids
        FROM mine m
        JOIN users u USING (author)
        JOIN shown_in s USING (id)
        LEFT JOIN shown_families f USING (id)
        LEFT JOIN (SELECT DISTINCT {BASE36.format('cid')} AS id
                   FROM (SELECT unnest(study_comments) AS cid FROM read_parquet('{discussions}'))) e USING (id)
        LEFT JOIN read_parquet('{layer}') y ON y.author = m.author
        LEFT JOIN (SELECT lower(author) AS author, label FROM read_csv('{labels}', delim = '\t', header = true, quote = '', all_varchar = true)) b
               ON b.author = m.author
        ORDER BY m.created_utc, m.id""")
    out.mkdir(parents=True, exist_ok=True)
    con.execute(f"COPY targets TO '{out / 'comments_with_op.parquet'}' (FORMAT parquet, COMPRESSION zstd)")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--work-dir", type=Path, default=WORK)
    parser.add_argument("--out", type=Path, default=HERE)
    args = parser.parse_args()
    users = pq.read_table(TABLE, columns=["author", "groups", "route"]).to_pylist()
    notes = step9.flair_annotations(step9.HERE)
    con = duckdb.connect()
    con.execute(f"SET temp_directory = '{args.out / 'data' / 'duckdb_tmp'}'")
    work = args.work_dir
    build(con, str(work / "texts" / "RC" / "*.parquet"), str(work / "texts" / "RS" / "*.parquet"), str(work / "discussions" / "part-*.parquet"),
          str(work / "op_ids.parquet"), str(work / "bots" / "template_comments.parquet"), users, str(LAYER), str(LABELS), notes["relevant"],
          grouping.GROUP_SUBREDDITS, args.out / "data")
    total, users = con.execute("SELECT count(*), count(DISTINCT author) FROM targets").fetchone()
    print(f"{args.out / 'data' / 'comments_with_op.parquet'}: {total:,} comments by {users:,} users")

if __name__ == "__main__":
    main()
