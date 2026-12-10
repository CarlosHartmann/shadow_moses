"""Step 18, the user names: a random sample of user names of post authors, which the author judges one by one.

Which user names are gendered is the author's own judgment (../../decisions_taken.txt, 2026-12-10):
a model makes a first pass that only sorts out the names without any hint (the question `name_pass`
of op_knowledge_models.py), and the author decides about the rest. How many gendered names such a
first pass loses can only be measured on names that the author judges without it. This script draws
those names; annotate_names.py shows them, the name and nothing else.

How it is drawn: the target comments of step 15 (../15-language-filter/data/target_comments.parquet)
in the order of md5(SEED + comment id); of each, the author of its post (step 13's table of the
posts). A name is taken once, in the spelling of its post. Left out: deleted authors; the user names
of the comments of step 17's sample (the author has judged those beside their posts, on this step's other page);
and, so that no subreddit makes up much of the sample, every further name from a subreddit that
already has CAP of them (without the cap the largest subreddit has 68 of the first 1,000 names and
the second 33; with it 45 names are passed over). So a user name has the more chance the more target
comments stand under its posts, which is how the names weigh in the study. A larger draw contains
the smaller one, and the names are in the order of the draw, so the author can stop after any name.

The sample is on record in annotation/user_name_sample.tsv (item, user name, and the subreddit,
month and ids of the comment and the post through which it was drawn): the labels refer to the item
numbers, so the file is taken as it is, and only if --names asks for more than it has are further
names drawn and added.

Run: poetry run python 0-assets/main_study/D-item-selection/18-op-knowledge/name_sample.py [--names 1000]
"""

from __future__ import annotations

import argparse
import csv
import sys
from collections import Counter
from pathlib import Path

import duckdb
import pyarrow.parquet as pq

HERE = Path(__file__).resolve().parent
MAIN = HERE.parents[1]
sys.path.insert(0, str(MAIN / "shared"))
from steps import step_dir  # noqa: E402

TARGETS = step_dir("15") / "data" / "target_comments.parquet"
POSTS = step_dir("13") / "work" / "texts" / "RS" / "*.parquet"
BENCHMARK = step_dir("17") / "data" / "benchmark" / "items.parquet"
KEY = HERE / "annotation" / "user_name_sample.tsv"
COLUMNS = ("item", "name", "subreddit", "month", "id", "link_id")
SEED = "user-names-2026-12-10:"
CAP = 30          # names per subreddit (3% of 1,000)
DELETED = (None, "", "[deleted]")
STEP = 5_000      # comments looked at per round


def choose(rows: list[tuple], taken: list[dict], wanted: int, left_out: set[str], cap: int = CAP) -> tuple[list[dict], Counter]:
    """Go through `rows` (comment id, post id, subreddit, month, author of the post) in their order and add names to `taken` until it has `wanted`.
    Returns the names and why rows were passed over."""
    names, seen = list(taken), {entry["name"].lower() for entry in taken}
    per_subreddit, passed = Counter(entry["subreddit"].lower() for entry in taken), Counter()
    for comment, post, subreddit, month, author in rows:
        if len(names) >= wanted:
            break
        if author in DELETED:
            passed["the author of the post is deleted"] += 1
        elif author.lower() in seen:
            passed["the name is in the sample already"] += 1
        elif author.lower() in left_out:
            passed["the name is in step 17's sample"] += 1
        elif per_subreddit[subreddit.lower()] >= cap:
            passed[f"the subreddit has {cap} names already"] += 1
        else:
            seen.add(author.lower())
            per_subreddit[subreddit.lower()] += 1
            names.append({"item": f"N{len(names) + 1:04d}", "name": author, "subreddit": subreddit, "month": month, "id": comment, "link_id": post})
    return names, passed


def read() -> list[dict]:
    if not KEY.exists():
        return []
    with KEY.open(newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle, delimiter="\t"))


def benchmark_names(con: duckdb.DuckDBPyConnection) -> set[str]:
    """The user names of the posts of step 17's sample, in small letters."""
    posts = sorted({int(item["link_id"][3:], 36) for item in pq.read_table(BENCHMARK, columns=["link_id"]).to_pylist()})
    return {row[0].lower() for row in con.execute(f"SELECT author FROM read_parquet('{POSTS}') WHERE id IN ({', '.join(map(str, posts))})").fetchall() if row[0] not in DELETED}


def draw(wanted: int) -> None:
    names = read()
    if len(names) >= wanted:
        print(f"{KEY.name} has {len(names)} names; nothing is drawn.")
        return
    con = duckdb.connect()
    left_out, start, passed, known = benchmark_names(con), 0, Counter(), len(names)
    while len(names) < wanted:   # from the start of the order each time: what the file has is passed over as "in the sample already"
        rows = con.execute(f"SELECT id, link_id, subreddit, month FROM read_parquet('{TARGETS}') ORDER BY md5(? || id) LIMIT {STEP} OFFSET {start}", [SEED]).fetchall()
        if not rows:
            break
        posts = sorted({int(row[1][3:], 36) for row in rows})
        authors = dict(con.execute(f"SELECT id, author FROM read_parquet('{POSTS}') WHERE id IN ({', '.join(map(str, posts))})").fetchall())
        names, more = choose([(*row, authors.get(int(row[1][3:], 36))) for row in rows], names, wanted, left_out)
        passed, start = passed + more, start + STEP
    KEY.parent.mkdir(parents=True, exist_ok=True)
    with KEY.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, COLUMNS, delimiter="\t", lineterminator="\n")
        writer.writeheader()
        writer.writerows(names)
    subreddits = Counter(entry["subreddit"] for entry in names)
    print(f"{KEY.name}: {len(names)} names ({len(names) - known} new) from {len(subreddits)} subreddits; {sum(count >= CAP for count in subreddits.values())} subreddits at the cap of {CAP}: "
          + ", ".join(name for name, count in subreddits.most_common() if count >= CAP))
    print("passed over in this draw: " + ("; ".join(f"{reason}: {count}" for reason, count in passed.most_common()) or "nothing"))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--names", type=int, default=1000)
    draw(parser.parse_args().names)


if __name__ == "__main__":
    main()
