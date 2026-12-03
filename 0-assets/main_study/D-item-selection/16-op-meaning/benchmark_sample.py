"""Step 16, part 2: a random sample of target comments in which the author says what each "OP" means.

Whatever decides the meaning of "OP" for the whole material (rules, a language model) has to be
measured against the author's own reading. This script draws the sample for that and writes the
workbook in which the author labels every "OP" token. The workbook shows no answer of anybody else:
no rule, no model, no earlier annotation.

The sample is on record in annotation/op_meaning_sample.tsv (item, comment id, post, discussion,
subreddit, month): the labels refer to the item numbers, so the comments behind the numbers must
not change when the tables before this step are made anew. The script takes the comments of that
file as they are. Only if --comments asks for more than the file has does it draw further ones,
and it adds them to the file.

How it was drawn: the first --comments comments of step 14's table of all comments with "OP"
(../14-moderation-filter/data/comments_with_op.parquet) in the order of md5(SEED + comment id). That is the
table before anything is taken out of it (the screen of step 14, the language filter of step 15):
the sample was drawn on 2026-12-01, before those steps existed, and has to stay the same. A comment
of the sample that the screen takes out is sent to no model and left out of every figure, and so
is one that the author marks as not in English. Every target comment has the same chance, whatever its group, year or
subreddit; a larger draw contains the smaller one, and the rows of the workbook are in the order of
the draw, so the rows up to any point are a random sample too.

Writes
- annotation/op_meaning_benchmark.xlsx. Sheet "tokens": one row per "OP" token, with the subreddit,
  the month, a link, the title of the post, what the comment answers, the comment with the token of
  the row marked as [[OP]], and two columns for the author: the meaning (MEANINGS; the cell offers
  them as a list) and a note. Sheet "texts": the discussion of each item as step 13 rendered it.
  Sheet "guide": guide.txt.
- data/benchmark/items.parquet (gitignored): item (B0001 ...), id, link_id, discussion_id, number
  (of the comment in the rendered text), subreddit, month, tokens, title, parent, body, text.

An existing workbook is kept (the author's labels would be lost) unless --force is given, and is
never written while Excel has it open; the items are written in either case. The workbooks of steps
17 and 18 are made from the same items (../17-op-knowledge/knowledge_benchmark.py,
../../E-annotation/18-anaphora-annotation/anaphora_benchmark.py).
Run: poetry run python 0-assets/main_study/D-item-selection/16-op-meaning/benchmark_sample.py [--comments 500]
"""

from __future__ import annotations

import argparse
import csv
import html
import sys
from pathlib import Path

import duckdb
import pyarrow as pa
import pyarrow.parquet as pq

HERE = Path(__file__).resolve().parent
MAIN = HERE.parents[1]
sys.path.insert(0, str(MAIN / "shared"))
from steps import step_dir  # noqa: E402
from workbooks import MAX_CELL, clean, number, save, writable  # noqa: E402,F401
sys.path.insert(0, str(HERE))
from op_sense import OP  # noqa: E402

WORK = step_dir("13") / "work"
COMMENTS = step_dir("14") / "data" / "comments_with_op.parquet"  # before the screen and the language filter, see the description
SEED = "op-meaning-2026-12-01:"
KEY = HERE / "annotation" / "op_meaning_sample.tsv"
KEY_COLUMNS = ("item", "id", "link_id", "discussion_id", "subreddit", "month")
MEANINGS = ("poster", "post", "other_person", "overpowered", "other", "unclear", "not_english")
PARENT_CUT = 1_500
HEADERS = ["row", "item", "token", "subreddit", "month", "link", "title of the post", "the comment answers",
           "comment (the token of this row is [[OP]])", "meaning", "note"]


def highlight(body: str, token: int) -> str:
    """The comment with its token number `token` (from 1) written as [[OP]]; the other tokens stay as they are."""
    matches = list(OP.finditer(body))
    match = matches[token - 1]
    return body[:match.start()] + "[[OP]]" + body[match.end():]


def read_key(path: Path) -> list[tuple]:
    """The comments of the sample as the key file names them: (id, link_id, discussion_id, subreddit, month), in the order of the items."""
    if not path.exists():
        return []
    with path.open(newline="", encoding="utf-8") as handle:
        return [(row["id"], row["link_id"], row["discussion_id"], row["subreddit"], row["month"]) for row in csv.DictReader(handle, delimiter="\t")]


def write_key(path: Path, items: list[dict]) -> None:
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle, delimiter="\t", lineterminator="\n")
        writer.writerow(KEY_COLUMNS)
        writer.writerows([item[name] for name in KEY_COLUMNS] for item in items)


def draw(con: duckdb.DuckDBPyConnection, targets: str, texts: str, posts: str, discussions: str, size: int, key: list[tuple] = ()) -> list[dict]:
    """The items of the sample: the comments of the key first, as they are; then, if `size` asks for more, further
    comments of the table in the order of md5(SEED + comment id)."""
    picked = list(key)
    if size > len(picked):
        known = ", ".join(f"'{row[0]}'" for row in picked) or "''"
        picked += con.execute(f"""SELECT id, link_id, discussion_ids[1], subreddit, month FROM read_parquet('{targets}')
                                  WHERE id NOT IN ({known}) ORDER BY md5('{SEED}' || id) LIMIT {size - len(picked)}""").fetchall()
    ids = ", ".join(str(number(row[0])) for row in picked)
    bodies = {row[0]: row[1:] for row in con.execute(f"SELECT id, body, parent_id FROM read_parquet('{texts}') WHERE id IN ({ids})").fetchall()}
    above = ", ".join(str(number(parent)) for _, parent in bodies.values() if parent.startswith("t1_")) or "NULL"
    parents = {row[0]: row[1:] for row in con.execute(f"SELECT id, author, body FROM read_parquet('{texts}') WHERE id IN ({above})").fetchall()}
    links = ", ".join(str(number(row[1])) for row in picked)
    titles = dict(con.execute(f"SELECT id, title FROM read_parquet('{posts}') WHERE id IN ({links})").fetchall())
    shown = ", ".join(f"'{row[2]}'" for row in picked)
    rendered = {row[0]: row[1:] for row in con.execute(
        f"SELECT discussion_id, text, comment_ids FROM read_parquet('{discussions}') WHERE discussion_id IN ({shown})").fetchall()}
    items = []
    for place, (comment, link, discussion, subreddit, month) in enumerate(picked, start=1):
        body, parent = bodies[number(comment)]
        if parent.startswith("t3_"):
            answers = "the post"
        elif number(parent) in parents:
            author, text = parents[number(parent)]
            answers = f"u/{author}: {html.unescape(text)[:PARENT_CUT]}"
        else:
            answers = "a comment that is not in the data"
        text, comment_ids = rendered[discussion]
        items.append({"item": f"B{place:04d}", "id": comment, "link_id": link, "discussion_id": discussion,
                      "number": comment_ids.index(comment) + 1, "subreddit": subreddit, "month": month,
                      "tokens": len(OP.findall(html.unescape(body))), "title": titles.get(number(link)) or "", "parent": answers,
                      "body": body, "text": text})
    return items


def rows(item: dict) -> list[list]:
    """The rows of the sheet "tokens" for one item, without the running number of the row."""
    body = html.unescape(item["body"])
    link = f"https://www.reddit.com/r/{item['subreddit']}/comments/{item['link_id'][3:]}/_/{item['id'][3:]}/?context=3"
    return [[item["item"], f"{token} of {item['tokens']}", item["subreddit"], item["month"], link, clean(item["title"]),
             clean(item["parent"]), clean(highlight(body, token)), None, None] for token in range(1, item["tokens"] + 1)]


def write(items: list[dict], path: Path) -> int:
    return save(path, "tokens", HEADERS, [row for item in items for row in rows(item)], 2,
                [[item["item"], clean(item["text"]), item["number"]] for item in items], HERE / "guide.txt", {"J": MEANINGS},
                {"A": 6, "B": 8, "C": 8, "D": 18, "E": 9, "F": 12, "G": 40, "H": 50, "I": 90, "J": 14, "K": 40}, "GHIK")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--comments", type=int, default=500)
    parser.add_argument("--force", action="store_true", help="overwrite an existing workbook")
    args = parser.parse_args()
    path = HERE / "annotation" / "op_meaning_benchmark.xlsx"
    may_write = writable(path, args.force)
    items = draw(duckdb.connect(), str(COMMENTS), str(WORK / "texts" / "RC" / "*.parquet"),
                 str(WORK / "texts" / "RS" / "*.parquet"), str(WORK / "discussions" / "part-*.parquet"), args.comments, read_key(KEY))
    write_key(KEY, items)
    (HERE / "data" / "benchmark").mkdir(parents=True, exist_ok=True)
    pq.write_table(pa.Table.from_pylist(items), HERE / "data" / "benchmark" / "items.parquet", compression="zstd")
    print(f"{len(items)} comments, {sum(item['tokens'] for item in items)} 'OP' tokens; {sum(item['tokens'] > 1 for item in items)} comments "
          f"with more than one, {sum(item['tokens'] == 0 for item in items)} without a token")
    if may_write:
        print(f"{path}: {write(items, path)} rows")

if __name__ == "__main__":
    main()
