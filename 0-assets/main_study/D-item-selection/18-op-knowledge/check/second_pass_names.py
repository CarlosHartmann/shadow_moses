"""A second reading of the author's labels of the user names: the names for a second reader, and the comparison.

The author judges first, on the page (../annotate_names.py). A second reader (Claude) then judges the
same names without the author's labels and the two are compared; where they differ the author decides.
This script does both ends of that and scores nothing.

    items FIRST LAST    writes the names number FIRST to LAST of the page (counted from 1), one per line with
                        its item number, as the page shows them: the name and nothing else. Into
                        ../data/second_pass/ (not in git). No label is written there.
    compare FILE        compares a second reader's labels (a file in this folder with the columns item,
                        username, note) with the author's and prints the names on which they differ, how
                        the two readings are spread over male, female and none, and Cohen's kappa. It prints
                        only. The figures describe two independent readings only as long as the author has
                        not changed labels after the comparison.

Run: poetry run python 0-assets/main_study/D-item-selection/18-op-knowledge/check/second_pass_names.py items 1 202
"""
import argparse
import csv
import sys
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import annotate_names as page  # noqa: E402
import name_sample  # noqa: E402

OUT = HERE.parent / "data" / "second_pass"
VALUES = ("male", "female", "none")


def write(first: int, last: int) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    names = name_sample.read()[first - 1:last]
    path = OUT / f"names_{first:03d}-{last:03d}.tsv"
    path.write_text("item\tname\n" + "".join(f"{entry['item']}\t{entry['name']}\n" for entry in names), encoding="utf-8")
    print(f"{path}: {len(names)} names")


def read(path: Path) -> dict[str, dict]:
    with path.open(newline="", encoding="utf-8") as handle:
        return {row["item"]: row for row in csv.DictReader(handle, delimiter="\t")}


def compare(path: Path) -> None:
    second, author = read(path), read(page.LABELS)
    name = {entry["item"]: entry["name"] for entry in name_sample.read()}
    same, table = 0, Counter()
    for item, row in second.items():
        if row["username"] not in VALUES:
            raise SystemExit(f"{item}: the second reader's label is {row['username']!r}")
        if not (author.get(item) or {}).get("username"):
            print(f"{item}: the author has no label"); continue
        mine, theirs = author[item], row
        table[mine["username"], theirs["username"]] += 1
        if mine["username"] == theirs["username"]:
            same += 1; continue
        print(f"{item}  {name[item]}\n  author: {mine['username']} | unsure: {mine['unsure'] or '-'} | note: {mine['note'] or '-'}\n"
              f"  second: {theirs['username']} | note: {theirs['note'] or '-'}")
    total = sum(table.values())
    chance = sum(sum(table[value, other] for other in VALUES) * sum(table[other, value] for other in VALUES) for value in VALUES) / total ** 2
    print(f"{same} of {total} names the same; Cohen's kappa {(same / total - chance) / (1 - chance):.2f}")
    print("author (rows) against second reader (columns): " + ", ".join(VALUES))
    for mine in VALUES:
        print(f"  {mine:<7}" + "".join(f"{table[mine, theirs]:>6}" for theirs in VALUES))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest="command", required=True)
    items = commands.add_parser("items"); items.add_argument("first", type=int); items.add_argument("last", type=int)
    commands.add_parser("compare").add_argument("file", type=Path)
    args = parser.parse_args()
    write(args.first, args.last) if args.command == "items" else compare(args.file)


if __name__ == "__main__":
    main()
