"""Step 17, part 1: the workbook in which the author says what a commenter could know about OP's gender.

The comments are those of step 16's benchmark sample (../16-op-meaning/benchmark_sample.py,
data/benchmark/items.parquet: a random sample of the target comments), so that the author's labels
of steps 16, 17 and 18 are about the same comments and the three steps can be measured one after
the other and together. The workbook shows no answer of anybody else.

What was there to be seen is taken from the discussion as step 13 rendered it, which is also what a
method that is measured against the labels gets: the post (author, flair, time, title, content or
link), and the comments of the post's author in the rendered discussion that are earlier than the
comment (by created_utc; step 13 lists the author's comments up to the last study comment of the
discussion, so later ones have to be left aside here).

Writes annotation/op_knowledge_benchmark.xlsx. Sheet "comments": one row per comment, in the order
of the draw, with the subreddit, the month, a link, the post as rendered, the earlier comments of
the post's author, the comment, and three columns for the author: the gender that was there to be
seen (GENDERS), the kind of sign if there are only weak ones (SIGNS), and a note. Sheet "texts":
the rendered discussion. Sheet "guide": guide.txt.

An existing workbook is kept unless --force is given, and is never written while Excel has it open.
Run: poetry run python 0-assets/main_study/D-item-selection/17-op-knowledge/knowledge_benchmark.py
"""

from __future__ import annotations

import argparse
import html
import sys
from datetime import datetime, timezone
from pathlib import Path

import duckdb
import pyarrow.parquet as pq

HERE = Path(__file__).resolve().parent
MAIN = HERE.parents[1]
sys.path.insert(0, str(MAIN / "shared"))
from steps import step_dir  # noqa: E402

STEP16 = step_dir("16")
sys.path.insert(0, str(STEP16))
import benchmark_labels  # noqa: E402
from benchmark_sample import WORK  # noqa: E402
from workbooks import MAX_CELL, clean, number, save, writable  # noqa: E402

PASSED = step_dir("14") / "data" / "comments.parquet"  # the comments that passed the screen of step 14
GENDERS = ("male", "female", "other", "unknown", "unclear")
SIGNS = ("partner", "username", "subreddit", "media", "deleted", "others", "other")
DELETED = (None, "", "[deleted]")
COMMENT_CUT = 2_000
HEADERS = ["row", "item", "subreddit", "month", "link", "the post, as the discussion shows it",
           "comments of the post's author before the comment", "the comment", "gender to be seen", "sign (if unclear)", "note"]


def post_part(text: str) -> str:
    """The post in a rendered discussion: from the subreddit to the content, without the comments."""
    ends = [place for place in (text.find("\n\nContext ("), text.find("\n\nDiscussion:\n")) if place >= 0]
    post = text[:min(ends)] if ends else text
    return post.split("\n", 1)[1] if post.startswith("Discussion: ") and "\n" in post else post


def earlier(comments: list[tuple[int, str, int, str]], post_author: str | None, before: int) -> str:
    """The comments of the post's author that are earlier than `before`, in time order.

    comments: (number in the rendered discussion, author, created_utc, body) of the comments shown there.
    """
    if post_author in DELETED:
        return "The post's author is deleted, so their comments cannot be told from those of others."
    own = sorted((created, place, body) for place, author, created, body in comments if author == post_author and created < before)
    if not own:
        return "None in the discussion."
    lines = [f"[{place}] {datetime.fromtimestamp(created, timezone.utc):%Y-%m-%d %H:%M} UTC: {html.unescape(body or '')[:COMMENT_CUT]}"
             for created, place, body in own]
    return f"{len(own)}:\n\n" + "\n\n".join(lines)


def rows(con: duckdb.DuckDBPyConnection, items: list[dict], texts: str, posts: str, discussions: str) -> list[list]:
    shown = ", ".join(f"'{item['discussion_id']}'" for item in items)
    members = dict(con.execute(f"SELECT discussion_id, comment_ids FROM read_parquet('{discussions}') WHERE discussion_id IN ({shown})").fetchall())
    ids = ", ".join(str(number(comment)) for comment_ids in members.values() for comment in comment_ids)
    comments = {row[0]: row[1:] for row in con.execute(
        f"SELECT id, author, created_utc, body FROM read_parquet('{texts}') WHERE id IN ({ids})").fetchall()}
    links = ", ".join(str(number(item["link_id"])) for item in items)
    authors = dict(con.execute(f"SELECT id, author FROM read_parquet('{posts}') WHERE id IN ({links})").fetchall())
    table = []
    for item in items:
        in_discussion = [(place, *comments[number(comment)]) for place, comment in enumerate(members[item["discussion_id"]], start=1)
                         if number(comment) in comments]
        link = f"https://www.reddit.com/r/{item['subreddit']}/comments/{item['link_id'][3:]}/_/{item['id'][3:]}/?context=3"
        table.append([item["item"], item["subreddit"], item["month"], link, clean(post_part(item["text"])),
                      clean(earlier(in_discussion, authors.get(number(item["link_id"])), comments[number(item["id"])][1])),
                      clean(item["body"]), None, None, None])
    return table


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--force", action="store_true", help="overwrite an existing workbook")
    args = parser.parse_args()
    path = HERE / "annotation" / "op_knowledge_benchmark.xlsx"
    if not writable(path, args.force):
        return
    first = benchmark_labels.passing(benchmark_labels.read())
    screened = {row[0] for row in duckdb.connect().execute(f"SELECT id FROM read_parquet('{PASSED}')").fetchall()}
    items = [item for item in pq.read_table(STEP16 / "data" / "benchmark" / "items.parquet").to_pylist()
             if item["item"] in first and item["id"] in screened]
    table = rows(duckdb.connect(), items, str(WORK / "texts" / "RC" / "*.parquet"), str(WORK / "texts" / "RS" / "*.parquet"),
                 str(WORK / "discussions" / "part-*.parquet"))
    count = save(path, "comments", HEADERS, table, 3, [[item["item"], clean(item["text"]), item["number"]] for item in items],
                 HERE / "guide.txt", {"I": GENDERS, "J": SIGNS},
                 {"A": 6, "B": 8, "C": 18, "D": 9, "E": 12, "F": 70, "G": 60, "H": 60, "I": 12, "J": 12, "K": 40}, "FGHK")
    cut = sum(len(row[4]) >= MAX_CELL or len(row[5]) >= MAX_CELL for row in table)
    print(f"{path}: {count} comments; {sum(row[5].startswith('None') for row in table)} without an earlier comment of the post's author, "
          f"{sum(row[5].startswith('The post') for row in table)} with a deleted author; {cut} with a cell cut at {MAX_CELL:,} characters")


if __name__ == "__main__":
    main()
