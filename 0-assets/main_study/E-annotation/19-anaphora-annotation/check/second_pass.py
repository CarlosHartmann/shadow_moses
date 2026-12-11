"""A second reading of the author's labels of step 19: the comments for a second reader, and the comparison.

The author labels first, on the page (../annotate_anaphora.py). A second reader (Claude) then labels the
same comments without the author's labels and the two are compared; where they differ the author decides.
This script does both ends of that and scores nothing.

    items FIRST LAST    writes the comments number FIRST to LAST of the page (counted from 1), as the page shows
                        them: the post, what the comment answers, the writer's other comments, the comment with
                        its numbered words, and the whole discussion in a file of its own. Into
                        ../data/second_pass/ (not in git: it holds the comments' text). No label is written there.
    compare FILE        compares a second reader's labels (a file in this folder with the columns item, anaphora,
                        other, note, as annotation/anaphora_labels.tsv has them) with the author's and prints the
                        comments on which they differ. It prints only.

Run: poetry run python 0-assets/main_study/E-annotation/19-anaphora-annotation/check/second_pass.py items 56 110
"""
import argparse
import csv
import html
import sys
from pathlib import Path

import duckdb
import pyarrow.parquet as pq

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import annotate_anaphora as page  # noqa: E402
from anaphora_benchmark import numbered, places  # noqa: E402

OUT = HERE.parent / "data" / "second_pass"


def items() -> list[tuple[dict, int]]:
    """The comments of the page in its order, each with the number of its first "OP" token that means the original poster."""
    first = page.benchmark_labels.passing(page.benchmark_labels.read())
    screened = {row[0] for row in duckdb.connect().execute(f"SELECT id FROM read_parquet('{page.PASSED}')").fetchall()}
    return [(item, first[item["item"]]) for item in pq.read_table(page.step_dir("17") / "data" / "benchmark" / "items.parquet").to_pylist()
            if item["item"] in first and item["id"] in screened]


def write(first: int, last: int) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    parts = []
    for item, token in items()[first - 1:last]:
        body, post = html.unescape(item["body"]), page.post_part(item["text"])
        line, name = page.author_of(post)
        text, words = numbered(body, name, token)
        pale = page.quoted(body, places(body, name, token)[1])
        (OUT / f"{item['item']}_discussion.txt").write_text(page.clean(item["text"]), encoding="utf-8")
        parts.append("\n".join([
            "=" * 100, f"ITEM {item['item']}   r/{item['subreddit']} · {item['month']} · post by {line or 'unknown'}",
            f"numbered words: {len(words)}" + (f"; in a quoted line (pale on the page): {', '.join(map(str, pale))}" if pale else ""),
            "", "--- THE POST", page.clean(post), "", "--- WHAT THE COMMENT ANSWERS", page.clean(item["parent"]), "",
            "--- OTHER COMMENTS OF THE COMMENT'S WRITER IN THE DISCUSSION", page.clean(page.other_comments(item["text"], item["number"])), "",
            f"--- THE COMMENT (it is [{item['number']}] in {item['item']}_discussion.txt)", text, ""]))
    path = OUT / f"items_{first:03d}-{last:03d}.txt"
    path.write_text("\n".join(parts), encoding="utf-8")
    print(f"{path}: {last - first + 1} comments")


def read(path: Path) -> dict[str, dict]:
    with path.open(newline="", encoding="utf-8") as handle:
        return {row["item"]: row for row in csv.DictReader(handle, delimiter="\t")}


def numbers(value: str) -> list[int]:
    return sorted(int(part) for part in value.replace(",", " ").split() if int(part))


def compare(path: Path) -> None:
    second, author = read(path), read(page.LABELS)
    known = {item["item"]: (item, token) for item, token in items()}
    same = 0
    for name, row in second.items():
        if name not in author or not author[name]["anaphora"]:
            print(f"{name}: the author has no label"); continue
        mine, theirs = numbers(row["anaphora"]), numbers(author[name]["anaphora"])
        other = lambda value: sorted(part.strip().lower() for part in (value or "").split(",") if part.strip())  # noqa: E731
        if mine == theirs and other(row.get("other")) == other(author[name].get("other")):
            same += 1; continue
        item, token = known[name]
        words = numbered(html.unescape(item["body"]), page.author_of(page.post_part(item["text"]))[1], token)[1]
        show = lambda chosen: ", ".join(f"{number}:{words[number - 1]}" for number in chosen) or "none"  # noqa: E731
        print(f"{name}\n  author: {show(theirs)} | other: {author[name].get('other') or '-'} | unsure: {author[name].get('unsure') or '-'} | note: {author[name].get('note') or '-'}"
              f"\n  second: {show(mine)} | other: {row.get('other') or '-'} | note: {row.get('note') or '-'}")
    print(f"{same} of {len(second)} comments the same (words and other expressions)")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest="command", required=True)
    one = commands.add_parser("items"); one.add_argument("first", type=int); one.add_argument("last", type=int)
    two = commands.add_parser("compare"); two.add_argument("file", type=Path)
    args = parser.parse_args()
    write(args.first, args.last) if args.command == "items" else compare(args.file)


if __name__ == "__main__":
    main()
