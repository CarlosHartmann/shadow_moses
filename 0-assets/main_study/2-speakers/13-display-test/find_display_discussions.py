"""Step 13: the comments and discussions for the test of displayed against undisclosed identity.

The test compares what the same kind of user writes when their flair shows who they are and when
nothing shows it (notes.txt; decided by the author on 2026-11-26). Per comment shown in the rendered
discussions of step 8, per family (gender, age, political, gender_political), for users whom step
10's table puts in a group of that family (the groups rest on flairs):
- level 1, displayed: the comment carries a flair that is relevant for the user's group of the
  family (the annotations of steps 3a and 10, as step 10 reads them);
- level 2, undisclosed: the comment carries no such flair and is in a subreddit that is on none of
  the subreddit lists of step 3a, i.e. not a subreddit of any group. Comments without the flair in a
  group subreddit (the subreddit where the flair is set later, or a related one) are in neither.
Only comments from 1 June 2015 (UTC) on: the flair in the data is the one at the time the comment
was collected, and only from about 2015 on is that the time it was written.

Writes (data/ is gitignored)
- data/display_comments.parquet: one row per comment, family and level (1 or 2): id (t1_...),
  link_id (t3_...), subreddit, author, created_utc, month, family, groups (the user's groups of the
  family), level, flair (the text of the flair on the comment, if any), with_op (the comment
  contains "OP", as step 8 marks it), both_levels (the user has comments of both levels in this
  family), discussion_ids (the discussions that show the comment);
- data/display_discussions.parquet: one row per discussion, family and level: discussion_id,
  link_id, subreddit, family, level, comments, comments_with_op, users. These are the discussions
  that can be used for the test;
- summary.txt: the numbers.

Run: poetry run python 0-assets/main_study/2-speakers/13-display-test/find_display_discussions.py (about 40 seconds)
"""

from __future__ import annotations

import argparse
import sys
from datetime import datetime, timezone
from pathlib import Path

import duckdb
import pyarrow as pa

HERE = Path(__file__).resolve().parent
MAIN = HERE.parents[1]
sys.path.insert(0, str(MAIN / "shared"))
from steps import step_dir  # noqa: E402
sys.path.insert(0, str(step_dir("10")))
import discussion_users as step10  # noqa: E402
from discussion_users import grouping  # noqa: E402

WORK = step_dir("08") / "programmatic" / "work"
TABLE = step_dir("10") / "data" / "user_groups.parquet"
START = int(datetime(2015, 6, 1, tzinfo=timezone.utc).timestamp())
FAMILIES = ("gender", "age", "political", "gender_political")
BASE36 = ("list_reduce(list_transform(string_split(substr({0}, 4), ''), c -> CAST(strpos('0123456789abcdefghijklmnopqrstuvwxyz', c) - 1 "
          "AS BIGINT)), (acc, d) -> acc * 36 + d)")  # "t1_" + base 36 -> the integer id of the texts


def family_of(group: str) -> str | None:
    """The family of a group of step 10's table, or of a sheet of the flair workbooks ("age")."""
    if group == "age" or group.startswith("age_"):
        return "age"
    for family in ("gender_political", "political", "gender"):  # the longest name first
        if group.startswith(family + "_"):
            return family
    return None


def user_rows(table: list[dict]) -> list[dict]:
    """(author, family, groups): the families in which a user has a group, with the groups."""
    rows = []
    for user in table:
        by_family: dict[str, list[str]] = {}
        for group in user["groups"]:
            if family_of(group):
                by_family.setdefault(family_of(group), []).append(group)
        rows += [{"author": user["author"], "family": family, "groups": sorted(groups)} for family, groups in by_family.items()]
    return rows


def flair_rows(pairs: list[tuple[str, str]], relevant: dict[str, set[tuple[str, str]]],
               subreddits: dict[str, set[str]]) -> list[dict]:
    """(subreddit, flair_text, family, shown): what a flair text in a subreddit displays, by the workbooks.

    pairs: (subreddit, flair_text) as they stand in the texts. shown: the group of the sheet (for age: "age").
    The score of the comment plays no part: the flair is on display whatever the score.
    """
    rows = []
    for subreddit, flair_text in pairs:
        pair = (str(subreddit).casefold(), grouping.flair_of({"author_flair_text": flair_text}))
        for group, listed in subreddits.items():
            if pair[1] and pair[0] in listed and pair in relevant.get(group, ()):
                rows.append({"subreddit": subreddit, "flair_text": flair_text, "family": family_of(group), "shown": group})
    return rows


def build(con: duckdb.DuckDBPyConnection, texts: str, discussions: str, op_ids: str, users: list[dict], relevant: dict,
          subreddits: dict[str, set[str]], start: int, out: Path) -> None:
    """The two tables in out, and the working tables that the summary reads (in con)."""
    con.register("users_in", pa.Table.from_pylist(users, schema=pa.schema(
        [("author", pa.string()), ("family", pa.string()), ("groups", pa.list_(pa.string()))])))
    con.execute("CREATE TABLE users AS SELECT * FROM users_in")
    targets = sorted(set().union(*subreddits.values()))
    con.register("targets_in", pa.table({"subreddit": targets}))
    con.execute("CREATE TABLE targets AS SELECT subreddit FROM targets_in")
    con.execute(f"""CREATE TABLE shown AS
        SELECT {BASE36.format('cid')} AS id, discussion_id
        FROM (SELECT discussion_id, unnest(comment_ids) AS cid FROM read_parquet('{discussions}'))""")
    con.execute(f"""CREATE TABLE mine AS
        SELECT r.id, r.link_id, r.subreddit, lower(r.author) AS author, r.created_utc, r.flair_text,
               lower(r.subreddit) IN (SELECT subreddit FROM targets) AS group_subreddit
        FROM read_parquet('{texts}') r
        WHERE r.created_utc >= {start} AND lower(r.author) IN (SELECT author FROM users)
          AND r.id IN (SELECT id FROM shown)""")
    pairs = con.execute("""SELECT DISTINCT subreddit, flair_text FROM mine
                           WHERE group_subreddit AND flair_text IS NOT NULL AND trim(flair_text) <> ''""").fetchall()
    shows = flair_rows(pairs, relevant, subreddits)
    con.register("shows_in", pa.Table.from_pylist(shows, schema=pa.schema(
        [("subreddit", pa.string()), ("flair_text", pa.string()), ("family", pa.string()), ("shown", pa.string())])))
    con.execute("CREATE TABLE shows AS SELECT * FROM shows_in")
    # One row per comment and family in which the author has a group. The flair shows the user's own group if a
    # relevant flair of the family is on the comment and it is not for the other group of the family.
    con.execute("""CREATE TABLE judged AS
        SELECT m.*, u.family, u.groups,
               (SELECT count(*) FROM shows s WHERE s.subreddit = m.subreddit AND s.flair_text = m.flair_text
                    AND s.family = u.family) AS relevant_flairs,
               (SELECT count(*) FROM shows s WHERE s.subreddit = m.subreddit AND s.flair_text = m.flair_text
                    AND s.family = u.family AND (s.shown = 'age' OR list_contains(u.groups, s.shown))) AS own_flairs
        FROM mine m JOIN users u USING (author)""")
    con.execute("""CREATE TABLE levels AS
        SELECT *, CASE WHEN own_flairs > 0 THEN '1'
                       WHEN relevant_flairs > 0 THEN 'flair of the other group'
                       WHEN group_subreddit THEN 'group subreddit without the flair'
                       ELSE '2' END AS place
        FROM judged""")
    con.execute("""CREATE TABLE users_of_both AS
        SELECT author, family FROM levels WHERE place IN ('1', '2') GROUP BY author, family HAVING count(DISTINCT place) = 2""")
    con.execute("CREATE TABLE shown_in AS SELECT id, list(DISTINCT discussion_id ORDER BY discussion_id) AS discussion_ids FROM shown GROUP BY id")
    con.execute(f"""CREATE TABLE display_comments AS
        SELECT 't1_' || lower(to_base(l.id, 36)) AS id, 't3_' || lower(to_base(l.link_id, 36)) AS link_id, l.subreddit, l.author,
               l.created_utc, strftime(to_timestamp(l.created_utc) AT TIME ZONE 'UTC', '%Y-%m') AS month, l.family, l.groups,
               CAST(l.place AS INTEGER) AS level,
               nullif(trim(regexp_replace(l.flair_text, '[\u200b\u200c\u200d\ufeff]', '', 'g')), '') AS flair,
               o.id IS NOT NULL AS with_op, b.author IS NOT NULL AS both_levels, s.discussion_ids
        FROM levels l
        LEFT JOIN (SELECT DISTINCT id FROM read_parquet('{op_ids}')) o ON o.id = l.id
        LEFT JOIN users_of_both b ON b.author = l.author AND b.family = l.family
        JOIN shown_in s ON s.id = l.id
        WHERE l.place IN ('1', '2')
        ORDER BY l.family, level, l.created_utc, l.id""")
    out.mkdir(parents=True, exist_ok=True)
    con.execute(f"COPY display_comments TO '{out / 'display_comments.parquet'}' (FORMAT parquet, COMPRESSION zstd)")
    con.execute(f"""CREATE TABLE display_discussions AS
        SELECT d.discussion_id, d.link_id, d.subreddit, c.family, c.level, count(*) AS comments,
               count(*) FILTER (WHERE c.with_op) AS comments_with_op, count(DISTINCT c.author) AS users
        FROM (SELECT unnest(discussion_ids) AS discussion_id, family, level, with_op, author FROM display_comments) c
        JOIN (SELECT discussion_id, link_id, subreddit FROM read_parquet('{discussions}')) d USING (discussion_id)
        GROUP BY ALL ORDER BY family, level, discussion_id""")
    con.execute(f"COPY display_discussions TO '{out / 'display_discussions.parquet'}' (FORMAT parquet, COMPRESSION zstd)")


def summary(con: duckdb.DuckDBPyConnection, start: int) -> list[str]:
    one = lambda query: con.execute(query).fetchone()  # noqa: E731
    lines = [f"Run of {datetime.now(timezone.utc):%Y-%m-%d %H:%M} UTC.",
             f"Comments from {datetime.fromtimestamp(start, timezone.utc):%Y-%m-%d} on that are shown in the discussions and written "
             f"by a user with a group: {one('SELECT count(*) FROM mine')[0]:,}, by {one('SELECT count(DISTINCT author) FROM mine')[0]:,} users.",
             "", "Comments per family (a comment counts in every family in which its author has a group)",
             "family\tlevel 1: flair on the comment\tlevel 2: no flair, unrelated subreddit\tneither: group subreddit without the "
             "flair\tneither: flair of the other group"]
    for family in FAMILIES:
        cells = dict(con.execute("SELECT place, count(*) FROM levels WHERE family = ? GROUP BY 1", [family]).fetchall())
        lines.append("\t".join([family] + [f"{cells.get(place, 0):,}" for place in
                                           ("1", "2", "group subreddit without the flair", "flair of the other group")]))
    lines += ["", "Levels 1 and 2 (with 'OP': comments that contain OP; both levels: users with comments of both levels in the family)",
              "family\tlevel\tcomments\twith 'OP'\tusers\tof them with both levels\ttheir comments\twith 'OP'\tdiscussions"]
    for family in FAMILIES:
        for level in (1, 2):
            comments, with_op, users, both_users, both_comments, both_op = one(f"""
                SELECT count(*), count(*) FILTER (WHERE with_op), count(DISTINCT author), count(DISTINCT author) FILTER (WHERE both_levels),
                       count(*) FILTER (WHERE both_levels), count(*) FILTER (WHERE both_levels AND with_op)
                FROM display_comments WHERE family = '{family}' AND level = {level}""")
            discussions = one(f"SELECT count(*) FROM display_discussions WHERE family = '{family}' AND level = {level}")[0]
            lines.append(f"{family}\t{level}\t{comments:,}\t{with_op:,}\t{users:,}\t{both_users:,}\t{both_comments:,}\t{both_op:,}\t{discussions:,}")
    lines += ["", "Per group (a user's groups of the family; an age user counts under the generation and under young or old)",
              "group\tlevel 1 comments\twith 'OP'\tusers\tlevel 2 comments\twith 'OP'\tusers"]
    for group, *cells in con.execute("""
            SELECT g, count(*) FILTER (WHERE level = 1), count(*) FILTER (WHERE level = 1 AND with_op), count(DISTINCT author) FILTER (WHERE level = 1),
                   count(*) FILTER (WHERE level = 2), count(*) FILTER (WHERE level = 2 AND with_op), count(DISTINCT author) FILTER (WHERE level = 2)
            FROM (SELECT unnest(groups) AS g, level, with_op, author FROM display_comments) GROUP BY 1 ORDER BY 1""").fetchall():
        lines.append(group + "\t" + "\t".join(f"{cell:,}" for cell in cells))
    lines += ["", "Per year", "year\tfamily\tlevel 1 comments (with 'OP')\tlevel 2 comments (with 'OP')"]
    for year, family, first, first_op, second, second_op in con.execute("""
            SELECT substr(month, 1, 4), family, count(*) FILTER (WHERE level = 1), count(*) FILTER (WHERE level = 1 AND with_op),
                   count(*) FILTER (WHERE level = 2), count(*) FILTER (WHERE level = 2 AND with_op)
            FROM display_comments GROUP BY 1, 2 ORDER BY 1, 2""").fetchall():
        lines.append(f"{year}\t{family}\t{first:,} ({first_op:,})\t{second:,} ({second_op:,})")
    with_flair, total = one("SELECT count(*) FILTER (WHERE flair IS NOT NULL), count(*) FROM display_comments WHERE level = 2")
    lines += ["", f"Level 2 comments that carry some flair of their subreddit (not annotated; it may or may not say who the user "
                  f"is): {with_flair:,} of {total:,}.",
              "", "Level 2 without any flair (nothing stands beside the user name), and the users who have such a comment and one of level 1",
              "family\tlevel 2 comments without a flair\twith 'OP'\tusers\tusers who also have level 1\ttheir level 1 comments\twith 'OP'"
              "\ttheir level 2 comments without a flair\twith 'OP'"]
    con.execute("""CREATE OR REPLACE TABLE bare AS
        SELECT family, author, count(*) FILTER (WHERE level = 1) AS first, count(*) FILTER (WHERE level = 1 AND with_op) AS first_op,
               count(*) FILTER (WHERE level = 2 AND flair IS NULL) AS second, count(*) FILTER (WHERE level = 2 AND flair IS NULL AND with_op) AS second_op
        FROM display_comments GROUP BY 1, 2""")
    for family in FAMILIES:
        cells = one(f"""SELECT sum(second), sum(second_op), count(*) FILTER (WHERE second > 0), count(*) FILTER (WHERE first > 0 AND second > 0),
                               sum(first) FILTER (WHERE first > 0 AND second > 0), sum(first_op) FILTER (WHERE first > 0 AND second > 0),
                               sum(second) FILTER (WHERE first > 0 AND second > 0), sum(second_op) FILTER (WHERE first > 0 AND second > 0)
                        FROM bare WHERE family = '{family}'""")
        lines.append(family + "\t" + "\t".join(f"{int(cell or 0):,}" for cell in cells))
    lines += ["", "The same per group", "group\tlevel 1 comments\twith 'OP'\tlevel 2 comments without a flair\twith 'OP'\tusers with level 1\t"
                                        "users with level 2 without a flair\tusers with both"]
    for group, *cells in con.execute("""
            SELECT g, sum(first), sum(first_op), sum(second), sum(second_op), count(*) FILTER (WHERE first > 0), count(*) FILTER (WHERE second > 0),
                   count(*) FILTER (WHERE first > 0 AND second > 0)
            FROM (SELECT g, author, count(*) FILTER (WHERE level = 1) AS first,
                         count(*) FILTER (WHERE level = 1 AND with_op) AS first_op, count(*) FILTER (WHERE level = 2 AND flair IS NULL) AS second,
                         count(*) FILTER (WHERE level = 2 AND flair IS NULL AND with_op) AS second_op
                  FROM (SELECT unnest(groups) AS g, author, level, with_op, flair FROM display_comments) GROUP BY 1, 2)
            GROUP BY 1 ORDER BY 1""").fetchall():
        lines.append(group + "\t" + "\t".join(f"{int(cell):,}" for cell in cells))
    lines += ["", "The subreddits with the most comments, per family and level (level 2: all comments / comments without a flair)"]
    for family in FAMILIES:
        first = con.execute(f"""SELECT subreddit, count(*) FROM display_comments WHERE family = '{family}' AND level = 1
                                GROUP BY 1 ORDER BY 2 DESC, 1 LIMIT 8""").fetchall()
        second = con.execute(f"""SELECT subreddit, count(*), count(*) FILTER (WHERE flair IS NULL) FROM display_comments
                                 WHERE family = '{family}' AND level = 2 GROUP BY 1 ORDER BY 2 DESC, 1 LIMIT 12""").fetchall()
        lines += [f"{family}, level 1: " + ", ".join(f"{subreddit} {count:,}" for subreddit, count in first),
                  f"{family}, level 2: " + ", ".join(f"{subreddit} {count:,} / {bare:,}" for subreddit, count, bare in second)]
    rows, comments, users = one("SELECT count(*), count(DISTINCT id), count(DISTINCT author) FROM display_comments")
    lines += ["", f"Comments of level 1 or 2 in at least one family: {comments:,} ({rows:,} rows of comment and family), by {users:,} users."]
    usable, discussions = one("SELECT count(DISTINCT discussion_id), (SELECT count(DISTINCT discussion_id) FROM shown) FROM display_discussions")
    lines.append(f"Discussions with at least one comment of level 1 or 2: {usable:,} of {discussions:,}.")
    return lines


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--work-dir", type=Path, default=WORK)
    parser.add_argument("--out", type=Path, default=HERE)
    args = parser.parse_args()
    import pyarrow.parquet as pq
    users = user_rows(pq.read_table(TABLE, columns=["author", "groups"]).to_pylist())
    notes = step10.flair_annotations(step10.HERE)
    con = duckdb.connect()
    con.execute(f"SET temp_directory = '{args.out / 'data' / 'duckdb_tmp'}'")
    build(con, str(args.work_dir / "texts" / "RC" / "*.parquet"), str(args.work_dir / "discussions" / "part-*.parquet"),
          str(args.work_dir / "op_ids.parquet"), users, notes["relevant"], grouping.GROUP_SUBREDDITS, START, args.out / "data")
    lines = summary(con, START)
    (args.out / "summary.txt").write_text("\n".join(lines) + "\n")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
