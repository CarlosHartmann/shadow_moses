"""Step 17, part 1: what is shown of a comment for the question what its writer could know about OP's gender.

The comments are those of step 16's benchmark sample (../16-op-meaning/benchmark_sample.py,
data/benchmark/items.parquet: a random sample of the comments with "OP"), so that the author's
labels of steps 16, 17 and 18 are about the same comments and the three steps can be measured one
after the other and together.

What was there to be seen is taken from the discussion as step 13 rendered it, which is also what a
method that is measured against the labels gets: the post (author, flair, time, title, content or
link; post_part), and the comments of the post's author in the rendered discussion that are earlier
than the comment (earlier; by created_utc: step 13 lists the author's comments up to the last study
comment of the discussion, so later ones have to be left aside here).

rows() gives these texts per comment. annotate_knowledge.py shows them on the page on which the
author labels. Until 2026-12-03 this script wrote a workbook for that
(annotation/op_knowledge_benchmark.xlsx); the labels entered there were carried over to the page's
file and the workbook was removed.
"""

from __future__ import annotations

import html
import sys
from datetime import datetime, timezone
from pathlib import Path

import duckdb

HERE = Path(__file__).resolve().parent
MAIN = HERE.parents[1]
sys.path.insert(0, str(MAIN / "shared"))
from steps import step_dir  # noqa: E402

STEP16 = step_dir("16")
sys.path.insert(0, str(STEP16))
from benchmark_sample import WORK  # noqa: E402
from workbooks import clean, number  # noqa: E402

PASSED = step_dir("14") / "data" / "comments.parquet"  # the comments that passed the screen of step 14
GENDERS = ("male", "female", "other", "unknown", "unclear")
SIGNS = ("deleted", "partner", "others", "username", "subreddit", "media", "other")  # the weak signs, in the order in which the first that applies is given
DELETED = (None, "", "[deleted]")
COMMENT_CUT = 2_000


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
