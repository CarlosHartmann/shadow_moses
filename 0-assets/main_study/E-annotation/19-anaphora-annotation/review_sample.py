"""Step 19, pilot, part 4: a workbook in which the author checks the pilot's reference annotation.

The reference (annotation/pilot_reference.jsonl) was made by Claude: two annotators and, where they
differed, a third. Two runs of one model agree far more than two people would, so their agreement
says little about whether the answers are right. This workbook puts a sample of the reference
before the author, who marks each answer as right or wrong.

The sample (the order of md5(SEED + item), so it can be drawn again and extended):
- 30 items for which the reference lists a pronoun for the post's author (the variable of the study);
- 15 items with an "OP" token that is not the post's author;
- 15 further items for which the reference gives a stated gender (male, female, other);
- 20 further items.
Sheet "items": one row per item with the target comment, the reference's answers and empty columns
for the author: verdict (right, wrong, unsure) per question and a note. Sheet "texts": the whole
discussion of each item as the annotators read it. Sheet "guide": the questions.

Writes annotation/pilot_review.xlsx. It does not overwrite an existing workbook (the author's
marks would be lost) unless --force is given, and never while Excel has the workbook open.
Run: poetry run python 0-assets/main_study/E-annotation/19-anaphora-annotation/review_sample.py
"""

from __future__ import annotations

import argparse
import hashlib
import html
import sys
from pathlib import Path

import pyarrow.parquet as pq
from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from score import KNOWN, REFERENCE, bag, read_lines  # noqa: E402

SEED = "review-2026-11-30:"
PARTS = (("a pronoun for the author", 30), ("an OP that is not the author", 15), ("a stated gender", 15), ("other", 20))
MAX_CELL = 32_000
HEADERS = ["item", "drawn as", "subreddit", "month", "link", "target comment", "reference: OP tokens", "reference: author spoken to",
           "reference: pronouns for the author", "reference: other words for the author", "reference: gender the writer could know",
           "reference: sign (if unclear)", "reference: note", "decided by",
           "OP tokens right?", "pronouns right?", "gender right?", "what is wrong / comment"]


def part_of(answer: dict) -> str:
    if bag(answer):
        return PARTS[0][0]
    if any(sense != "poster" for sense in answer["op"]):
        return PARTS[1][0]
    return PARTS[2][0] if answer["gender"] in KNOWN else PARTS[3][0]


def draw(gold: dict[str, dict]) -> list[tuple[str, str]]:
    """(item, part) for the sample, in the order in which the rows are shown."""
    order = sorted(gold, key=lambda item: hashlib.md5((SEED + item).encode()).hexdigest())
    left, picked = dict(PARTS), []
    for item in order:
        part = part_of(gold[item])
        if left[part] > 0:
            left[part] -= 1
            picked.append((item, part))
    return picked


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--force", action="store_true", help="overwrite an existing workbook")
    args = parser.parse_args()
    path = HERE / "annotation" / "pilot_review.xlsx"
    if (path.parent / ("~$" + path.name)).exists():
        raise SystemExit(f"{path.name} is open in Excel: close it first")
    if path.exists() and not args.force:
        raise SystemExit(f"{path} exists; it may hold the author's marks. Use --force to overwrite it.")
    gold = read_lines([REFERENCE])
    items = {item["item"]: item for item in pq.read_table(HERE / "data" / "pilot" / "items.parquet").to_pylist()}
    book = Workbook()
    sheet, texts, guide = book.active, book.create_sheet("texts"), book.create_sheet("guide")
    sheet.title = "items"
    sheet.append(HEADERS)
    texts.append(["item", "discussion, as the annotators read it (cut at 32,000 characters)"])
    wrap, top = Alignment(wrap_text=True, vertical="top"), Alignment(vertical="top")
    for item, part in draw(gold):
        answer, row = gold[item], items[item]
        link = f"https://www.reddit.com/r/{row['subreddit']}/comments/{row['link_id'][3:]}/_/{row['id'][3:]}/?context=3"
        sheet.append([item, part, row["subreddit"], row["month"], link, html.unescape(row["body"])[:MAX_CELL], ", ".join(answer["op"]),
                      answer["addressed"], ", ".join(answer["pronouns"]), ", ".join(answer["other_words"]), answer["gender"], answer["sign"],
                      answer["note"], answer.get("basis", ""), None, None, None, None])
        texts.append([item, row["text"][:MAX_CELL]])
    for line in ("How to use this workbook", "",
                 "Each row of the sheet 'items' is one comment (the target comment) with the answers of the reference annotation.",
                 "Read the target comment and, where needed, the discussion (sheet 'texts', same item number, or the link).",
                 "Fill in the three columns on the right with: right, wrong or unsure. Leave a cell empty if you did not check that question.",
                 "If something is wrong, say what the right answer is in the last column.", "",
                 "The questions the annotators answered (the guide they were given):", "",
                 *(HERE / "prompts" / "guide.txt").read_text().splitlines()):
        guide.append([line])
    widths = {"A": 8, "B": 24, "C": 18, "D": 9, "E": 14, "F": 80, "G": 22, "H": 10, "I": 22, "J": 22, "K": 14, "L": 12, "M": 50, "N": 16,
              "O": 12, "P": 12, "Q": 12, "R": 50}
    for column, width in widths.items():
        sheet.column_dimensions[column].width = width
    texts.column_dimensions["A"].width, texts.column_dimensions["B"].width, guide.column_dimensions["A"].width = 8, 160, 160
    for cell in sheet[1]:
        cell.font = Font(bold=True)
        cell.alignment = wrap
    for cell in sheet[1][14:]:
        cell.fill = PatternFill("solid", start_color="FFF2CC")
    for row in sheet.iter_rows(min_row=2):
        for cell in row:
            cell.alignment = wrap if cell.column_letter in "FGIJMR" else top
    for row in texts.iter_rows(min_row=2):
        row[0].alignment, row[1].alignment = top, wrap
    for row in guide.iter_rows():
        row[0].alignment = wrap
    sheet.freeze_panes, texts.freeze_panes = "B2", "B2"
    path.parent.mkdir(exist_ok=True)
    book.save(path)
    print(f"{path}: {sheet.max_row - 1} items ({', '.join(f'{count} {name}' for name, count in PARTS)} at most)")


if __name__ == "__main__":
    main()
