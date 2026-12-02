"""Step 18, pilot, part 1: the pilot sample, as items that a person or a model can annotate.

Part of the pilot of 2026-11-30, which was made before the decisions of 2026-12-01 (../../decisions_taken.txt;
notes.txt, "State"): it also holds comments without "OP", asks whether OP is spoken to, and counts only
pronouns as references. It is kept as the record of what was tested.

An item is one target comment in one discussion (step 13). The target comments are read from
data/pilot/target_comments_2026-11-30.parquet: the table of ../../D-item-selection/14-moderation-filter/comments_with_op.py (then target_comments.py) as it was when the
pilot was drawn (commit bb30dd3), which also held the comments without "OP"; the present table does not. Its text is the
rendered discussion, followed by the target comment once more with its "OP" tokens numbered, so
that the first question of the guide (prompts/guide.txt) can be answered per token.

The sample is drawn without regard to groups, so that its rates describe the target comments as
they are (more than half are comments of baseline users):
- stratum "op": target comments that contain "OP";
- stratum "pronoun": target comments without "OP" that contain a third-person pronoun. A comment
  with neither can hold no third-person pronoun for OP and is not sampled.
The order is that of md5(SEED + comment id), so the draw can be repeated and extended: a larger
sample contains the smaller one. One comment per discussion; where a comment is shown in several
discussions, the first one is taken.

Writes (data/ is gitignored)
- data/pilot/items.parquet: item (P0001 ...), stratum, id, link_id, discussion_id, number (of the target in
  the text), subreddit, month, tokens (the number of "OP" tokens), body, text (what the annotator
  reads);
- data/pilot/batches/batch_NN.txt: the items in batches, for annotators who read files.

Run: poetry run python 0-assets/main_study/E-annotation/18-anaphora-annotation/pilot_items.py [--op 480 --pronoun 160]
"""

from __future__ import annotations

import argparse
import html
import re
import sys
from pathlib import Path

import duckdb
import pyarrow as pa
import pyarrow.parquet as pq

HERE = Path(__file__).resolve().parent
MAIN = HERE.parents[1]
sys.path.insert(0, str(MAIN / "shared"))
from steps import step_dir  # noqa: E402

TARGETS = HERE / "data" / "pilot" / "target_comments_2026-11-30.parquet"  # see the description above
WORK = step_dir("13") / "work"
SEED = "pilot-2026-11-30:"
OP = re.compile(r"\bOP\b")  # the pattern of step 1's extraction (../../A-raw/01-extraction_stage; case-sensitive)
BATCH = 40
LINE = "=" * 100


def mark(body: str) -> tuple[str, int]:
    """The comment with its "OP" tokens numbered ([OP#1], [OP#2], ...), and their number."""
    count = 0

    def numbered(_: re.Match) -> str:
        nonlocal count
        count += 1
        return f"[OP#{count}]"

    return OP.sub(numbered, body), count


def item_text(discussion: str, number: int, body: str) -> str:
    marked, count = mark(html.unescape(body))
    tokens = (f"Its \"OP\" tokens are numbered ({count})" if count else "It has no \"OP\" token")
    return (f"{discussion.rstrip()}\n\n{LINE}\nThe target comment is [{number}]. {tokens}:\n\n{marked}\n")


def draw(con: duckdb.DuckDBPyConnection, targets: str, texts: str, discussions: str, sizes: dict[str, int]) -> list[dict]:
    where = {"op": "with_op", "pronoun": "NOT with_op AND (he OR she OR they)"}
    con.execute(f"""CREATE TABLE picked AS
        SELECT stratum, id, link_id, discussion_ids[1] AS discussion_id, subreddit, month, key
        FROM (SELECT *, row_number() OVER (PARTITION BY stratum ORDER BY key) AS place
              FROM (SELECT CASE WHEN with_op THEN 'op' ELSE 'pronoun' END AS stratum, id, link_id, discussion_ids, subreddit, month,
                           md5('{SEED}' || id) AS key,
                           row_number() OVER (PARTITION BY discussion_ids[1] ORDER BY md5('{SEED}' || id)) AS in_discussion
                    FROM read_parquet('{targets}') WHERE {where['op']} OR {where['pronoun']})
              WHERE in_discussion = 1)
        WHERE (stratum = 'op' AND place <= {sizes['op']}) OR (stratum = 'pronoun' AND place <= {sizes['pronoun']})""")
    rows = con.execute(f"""
        SELECT p.stratum, p.id, p.link_id, p.discussion_id, p.subreddit, p.month, r.body, d.text,
               list_position(d.comment_ids, p.id) AS number
        FROM picked p
        JOIN (SELECT 't1_' || lower(to_base(id, 36)) AS id, body FROM read_parquet('{texts}')
              WHERE id IN (SELECT {BASE36} FROM picked)) r USING (id)
        JOIN (SELECT discussion_id, text, comment_ids FROM read_parquet('{discussions}')
              WHERE discussion_id IN (SELECT discussion_id FROM picked)) d USING (discussion_id)
        ORDER BY p.stratum, p.key""").fetchall()
    items = []
    for place, (stratum, comment, link, discussion_id, subreddit, month, body, text, number) in enumerate(rows, start=1):
        items.append({"item": f"P{place:04d}", "stratum": stratum, "id": comment, "link_id": link, "discussion_id": discussion_id, "number": number,
                      "subreddit": subreddit, "month": month, "tokens": mark(html.unescape(body))[1], "body": body,
                      "text": item_text(text, number, body)})
    return items


BASE36 = ("list_reduce(list_transform(string_split(substr(id, 4), ''), c -> CAST(strpos('0123456789abcdefghijklmnopqrstuvwxyz', c) - 1 "
          "AS BIGINT)), (acc, d) -> acc * 36 + d)")


def write_batches(items: list[dict], folder: Path, size: int = BATCH) -> int:
    """The items in a fixed mixed order (by comment id key, i.e. not by stratum), `size` per file."""
    folder.mkdir(parents=True, exist_ok=True)
    for old in folder.glob("batch_*.txt"):
        old.unlink()
    mixed = sorted(items, key=lambda item: item["id"][::-1])
    for start in range(0, len(mixed), size):
        part = mixed[start:start + size]
        (folder / f"batch_{start // size + 1:02d}.txt").write_text(
            "".join(f"{LINE}\nITEM {item['item']}\n{LINE}\n{item['text']}\n" for item in part))
    return (len(mixed) + size - 1) // size


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--op", type=int, default=480)
    parser.add_argument("--pronoun", type=int, default=160)
    parser.add_argument("--out", type=Path, default=HERE / "data" / "pilot")
    args = parser.parse_args()
    con = duckdb.connect()
    items = draw(con, str(TARGETS), str(WORK / "texts" / "RC" / "*.parquet"),
                 str(WORK / "discussions" / "part-*.parquet"), {"op": args.op, "pronoun": args.pronoun})
    args.out.mkdir(parents=True, exist_ok=True)
    pq.write_table(pa.Table.from_pylist(items), args.out / "items.parquet", compression="zstd")
    batches = write_batches(items, args.out / "batches")
    lengths = sorted(len(item["text"]) for item in items)
    print(f"{len(items)} items ({sum(item['stratum'] == 'op' for item in items)} with OP, "
          f"{sum(item['stratum'] == 'pronoun' for item in items)} without OP and with a pronoun) in {batches} batches; "
          f"characters per item: median {lengths[len(lengths) // 2]:,}, mean {sum(lengths) // len(lengths):,}, longest {lengths[-1]:,}")


if __name__ == "__main__":
    main()
