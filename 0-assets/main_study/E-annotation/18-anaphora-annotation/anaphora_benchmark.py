"""Step 18, part 1: the workbook in which the author marks the anaphora for OP in a random sample of comments.

The comments are those of step 16's benchmark sample (../../D-item-selection/16-op-meaning/benchmark_sample.py,
data/benchmark/items.parquet: a random sample of the target comments), so that the author's labels
of steps 16, 17 and 18 are about the same comments. The workbook shows no answer of anybody else.

What counts is decided by the author (../../decisions_taken.txt, "What the study counts"): the
third-person anaphora for the original poster that follow the first "OP" of the comment that means
the original poster. They are pronouns, a repeated "OP", the user name of the post's author and
other expressions ("this guy").

So that the author does not have to type words and no occurrence is overlooked, the words that can
be such an anaphor are numbered in the text of the comment, and the author gives the numbers of
those that are one. Numbered are, after the first "OP" token of the comment (which is written as
[[OP]]): the forms of he, she and they, their double forms ("he or she", "s/he", "him/her"), every
further "OP" in any spelling of capitals, and the user name of the post's author with or without
"u/". The numbering is a list of places to look at, made by patterns (CANDIDATE), not a judgment:
most numbered words refer to somebody else. Expressions that cannot be listed beforehand (nouns,
names, "it") are typed by the author in a column of their own.

Writes annotation/anaphora_benchmark.xlsx. Sheet "comments": one row per comment, in the order of
the draw, with the subreddit, the month, a link, the post's author, the title of the post, what the
comment answers, the comment with its candidates numbered, and three columns for the author: the
numbers of the anaphora, other expressions, a note. Sheet "texts": the rendered discussion. Sheet
"guide": guide.txt.

An existing workbook is kept unless --force is given, and is never written while Excel has it open.
Run: poetry run python 0-assets/main_study/E-annotation/18-anaphora-annotation/anaphora_benchmark.py
"""

from __future__ import annotations

import argparse
import html
import re
import sys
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
from workbooks import clean, number, save, writable  # noqa: E402
from op_sense import OP  # noqa: E402

PASSED = step_dir("14") / "data" / "comments.parquet"  # the comments that passed the screen of step 14
DELETED = (None, "", "[deleted]")
DOUBLE = (r"\(s\)he|s/he|he\s*/\s*she(?:\s*/\s*they)?|she\s*/\s*he|he\s+or\s+she|she\s+or\s+he|him\s*/\s*her|her\s*/\s*him|"
          r"him\s+or\s+her|her\s+or\s+him|his\s*/\s*hers?|her\s*/\s*his|his\s+or\s+hers?|her\s+or\s+his|himself\s*(?:/|or)\s*herself")
SINGLE = r"he|him|his|himself|she|her|hers|herself|they|them|their|theirs|themself|themselves"
HEADERS = ["row", "item", "subreddit", "month", "link", "the post's author", "title of the post", "the comment answers",
           "comment (the first OP is [[OP]]; the words after it that can be an anaphor are numbered)",
           "anaphora for the original poster (numbers; 0 if none)", "other expressions for the original poster", "note"]


def candidate(author: str | None) -> re.Pattern:
    """The words that can be an anaphor for the post's author: the user name first, then double forms, single pronouns, "OP"."""
    name = [] if author in DELETED else [rf"(?:/?u/)?{re.escape(author)}"]
    return re.compile(r"(?<![A-Za-z0-9_])(?i:" + "|".join(name + [DOUBLE, SINGLE, "op"]) + r")(?![A-Za-z0-9_])")


def numbered(body: str, author: str | None, token: int = 1) -> tuple[str, list[str]]:
    """The comment with its "OP" token number `token` (the first that means the original poster) as [[OP]] and the
    candidates after it as [1:word], [2:word], ...; and the candidates."""
    tokens = list(OP.finditer(body))
    if len(tokens) < token:
        return body, []
    first = tokens[token - 1]
    words: list[str] = []

    def mark(match: re.Match) -> str:
        words.append(match.group())
        return f"[{len(words)}:{match.group()}]"

    return body[:first.start()] + "[[OP]]" + candidate(author).sub(mark, body[first.end():]), words


def rows(items: list[dict], authors: dict[int, str | None], first: dict[str, int] | None = None) -> tuple[list[list], int]:
    table, candidates = [], 0
    for item in items:
        author = authors.get(number(item["link_id"]))
        text, words = numbered(html.unescape(item["body"]), author, (first or {}).get(item["item"], 1))
        candidates += len(words)
        link = f"https://www.reddit.com/r/{item['subreddit']}/comments/{item['link_id'][3:]}/_/{item['id'][3:]}/?context=3"
        table.append([item["item"], item["subreddit"], item["month"], link, "[deleted]" if author in DELETED else f"u/{author}",
                      clean(item["title"]), clean(item["parent"]), clean(text), None, None, None])
    return table, candidates


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--force", action="store_true", help="overwrite an existing workbook")
    args = parser.parse_args()
    path = HERE / "annotation" / "anaphora_benchmark.xlsx"
    if not writable(path, args.force):
        return
    first = benchmark_labels.passing(benchmark_labels.read())
    screened = {row[0] for row in duckdb.connect().execute(f"SELECT id FROM read_parquet('{PASSED}')").fetchall()}
    items = [item for item in pq.read_table(STEP16 / "data" / "benchmark" / "items.parquet").to_pylist()
             if item["item"] in first and item["id"] in screened]
    links = ", ".join(str(number(item["link_id"])) for item in items)
    authors = dict(duckdb.connect().execute(
        f"SELECT id, author FROM read_parquet('{WORK / 'texts' / 'RS' / '*.parquet'}') WHERE id IN ({links})").fetchall())
    table, candidates = rows(items, authors, first)
    count = save(path, "comments", HEADERS, table, 3, [[item["item"], clean(item["text"]), item["number"]] for item in items],
                 HERE / "guide.txt", {},
                 {"A": 6, "B": 8, "C": 18, "D": 9, "E": 12, "F": 18, "G": 36, "H": 46, "I": 90, "J": 18, "K": 28, "L": 36}, "GHIKL")
    print(f"{path}: {count} comments, {candidates} numbered words; {sum('[1:' not in row[7] for row in table)} comments without one")


if __name__ == "__main__":
    main()
