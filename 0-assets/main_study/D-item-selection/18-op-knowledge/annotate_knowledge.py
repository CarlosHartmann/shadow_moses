"""Step 18, part 2: the page on which the author says what a commenter could know about OP's gender.

One comment per screen (../../shared/annotate.py): the post as step 13 rendered it, the comments of
the post's author that are earlier than the comment, the comment itself, and the whole discussion
on demand. The author clicks the gender that was there to be seen, the sign if it is unclear,
whether the user name of the post's author has a gendered name or word, and whether the label
rests on the post's link; every click is saved at once. The page shows no answer of anybody else.

The comments: those that the author labelled in step 17 and in which by those labels an "OP" means
the original poster (../17-op-meaning/benchmark_labels.py), that are in English and that passed
the screen of step 14, in the order of step 17's sample. When step 17 is labelled further, more
comments appear here by themselves.

What is stored, in annotation/op_knowledge_labels.tsv (one line per comment that has a label):
- gender: male, female, other, unknown, unclear (GENDERS);
- sign, only if the gender is unclear: partner, username, subreddit, media, other, deleted (SIGNS,
  the first that applies in this order; "others", what other commenters say, was a sign until
  2026-12-07, when the author decided that it is no evidence);
- username: male or female if the user name of the post's author has a gendered name or word,
  whatever the gender and the sign are. It is asked for every comment because the study looks at
  user names by themselves (../../decisions_taken.txt, 2026-12-03). Choosing the sign "username"
  on the page sets it in the same click;
- link: "yes" if the label rests on what the post's link shows (an image, a video, a page), or on
  what the author found by looking something up (allowed since 2026-12-08), and the text alone does
  not give it. The author opens the links; a method that reads only the text
  cannot, and is not to be judged as if it could (notes.txt, 2026-12-07);
- note.

Run: poetry run python 0-assets/main_study/D-item-selection/18-op-knowledge/annotate_knowledge.py
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

import duckdb
import pyarrow.parquet as pq

HERE = Path(__file__).resolve().parent
MAIN = HERE.parents[1]
sys.path.insert(0, str(MAIN / "shared"))
import annotate  # noqa: E402
from steps import step_dir  # noqa: E402

sys.path[:0] = [str(HERE), str(step_dir("17"))]
import benchmark_labels  # noqa: E402
import knowledge_benchmark  # noqa: E402
from knowledge_benchmark import GENDERS, PASSED, WORK  # noqa: E402

LABELS = HERE / "annotation" / "op_knowledge_labels.tsv"
FIELDS = [
    {"name": "gender", "title": "Gender of the post's author that was there to be seen",
     "options": [{"value": value, "key": str(place)} for place, value in enumerate(GENDERS, start=1)]},
    {"name": "sign", "title": "If unclear: the sign (the first that applies, from left to right)", "only_if": {"gender": ["unclear"]},
     "options": [{"value": "partner", "key": "w"},
                 {"value": "username", "label": "username: male", "key": "r", "sets": {"username": "male"}},
                 {"value": "username", "label": "username: female", "key": "t", "sets": {"username": "female"}},
                 {"value": "subreddit", "key": "y"}, {"value": "media", "key": "u"}, {"value": "other", "key": "i"},
                 {"value": "deleted", "key": "q"}]},
    {"name": "username", "title": "User name of the post's author has a gendered name or word (whatever the label above)",
     "options": [{"value": "male", "key": "z"}, {"value": "female", "key": "x"}]},
    {"name": "link", "title": "The label rests on the post's link (image, video, page) or on something looked up: the text alone does not give it",
     "options": [{"value": "yes", "key": "m"}]},
    {"name": "note", "title": "Note", "text": True},
]
# Labels that do not go together by the guide; the page says so above the labels (the author, 2026-12-09, after
# "unknown" with a user name in the third row had come up in three checks).
WARNINGS = [
    {"when": {"gender": ["unknown"], "username": ["male", "female"]},
     "text": "A gendered user name with nothing else is not unknown: choose unclear, with the sign username."},
]


def author_of(post: str) -> str:
    """The author of the post as the rendered post names them ("u/name (flair: ...)", or "[deleted]")."""
    found = re.search(r"^Author: (.*)$", post, flags=re.M)
    return found.group(1) if found else ""


def entry(row: list, discussion: str, number: int) -> dict:
    """One item of the page from a row of knowledge_benchmark.rows."""
    item, subreddit, month, link, post, earlier, comment = row[:7]
    return {"id": item, "meta": f"r/{subreddit} · {month} · post by {author_of(post) or 'unknown'}", "link": link,
            "panes": [{"title": "The post", "text": post},
                      {"title": "Comments of the post's author before the comment", "text": earlier},
                      {"title": "The comment (what its writer could know is the question)", "text": comment, "role": "target"},
                      {"title": f"The whole discussion (the comment is [{number}])", "text": discussion, "role": "folded"}]}


def task() -> dict:
    first = benchmark_labels.passing(benchmark_labels.read())
    con = duckdb.connect()
    screened = {row[0] for row in con.execute(f"SELECT id FROM read_parquet('{PASSED}')").fetchall()}
    items = [item for item in pq.read_table(step_dir("17") / "data" / "benchmark" / "items.parquet").to_pylist()
             if item["item"] in first and item["id"] in screened]
    table = knowledge_benchmark.rows(con, items, str(WORK / "texts" / "RC" / "*.parquet"), str(WORK / "texts" / "RS" / "*.parquet"),
                                     str(WORK / "discussions" / "part-*.parquet"))
    return {"title": "Step 18: what could be known about OP", "guide": (HERE / "guide.txt").read_text(), "fields": FIELDS, "warnings": WARNINGS, "labels": str(LABELS),
            "items": [entry(row, knowledge_benchmark.clean(item["text"]), item["number"]) for row, item in zip(table, items)]}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--port", type=int, default=annotate.PORT)
    parser.add_argument("--no-browser", action="store_true", help="do not open the page; only print its address")
    args = parser.parse_args()
    annotate.serve(task(), args.port, not args.no_browser)


if __name__ == "__main__":
    main()
