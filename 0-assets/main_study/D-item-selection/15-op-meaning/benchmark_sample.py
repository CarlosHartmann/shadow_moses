"""Step 15, part 2: a random sample of target comments in which the author says what each "OP" means.

Whatever decides the meaning of "OP" for the whole material (rules, a language model) has to be
measured against the author's own reading. This script draws the sample for that and writes the
workbook in which the author labels every "OP" token. The workbook shows no answer of anybody else:
no rule, no model, no earlier annotation.

The sample: the first --comments target comments (target_comments.py) in the order of
md5(SEED + comment id). Every target comment has the same chance, whatever its group, year or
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
16 and 17 are made from the same items (../16-op-knowledge/knowledge_benchmark.py,
../../E-annotation/17-anaphora-annotation/anaphora_benchmark.py).
Run: poetry run python 0-assets/main_study/D-item-selection/15-op-meaning/benchmark_sample.py [--comments 500]
"""

from __future__ import annotations

import argparse
import html
import sys
from pathlib import Path

import duckdb
import pyarrow as pa
import pyarrow.parquet as pq
from openpyxl import Workbook
from openpyxl.cell.cell import ILLEGAL_CHARACTERS_RE
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.worksheet.datavalidation import DataValidation

HERE = Path(__file__).resolve().parent
MAIN = HERE.parents[1]
sys.path.insert(0, str(MAIN / "shared"))
from steps import step_dir  # noqa: E402
sys.path.insert(0, str(HERE))
from op_sense import OP  # noqa: E402

WORK = step_dir("13") / "work"
SEED = "op-meaning-2026-12-01:"
MEANINGS = ("poster", "post", "other_person", "overpowered", "other", "unclear", "not_english")
MAX_CELL = 32_000
PARENT_CUT = 1_500
HEADERS = ["row", "item", "token", "subreddit", "month", "link", "title of the post", "the comment answers",
           "comment (the token of this row is [[OP]])", "meaning", "note"]


def highlight(body: str, token: int) -> str:
    """The comment with its token number `token` (from 1) written as [[OP]]; the other tokens stay as they are."""
    matches = list(OP.finditer(body))
    match = matches[token - 1]
    return body[:match.start()] + "[[OP]]" + body[match.end():]


def clean(text: str) -> str:
    """A text as it can stand in a cell: entities resolved, no characters that a workbook cannot hold, cut to the cell's size."""
    return ILLEGAL_CHARACTERS_RE.sub("", html.unescape(text or ""))[:MAX_CELL]


def number(comment: str) -> int:
    return int(comment[3:], 36)


def draw(con: duckdb.DuckDBPyConnection, targets: str, texts: str, posts: str, discussions: str, size: int) -> list[dict]:
    picked = con.execute(f"""SELECT id, link_id, discussion_ids[1], subreddit, month FROM read_parquet('{targets}')
                             ORDER BY md5('{SEED}' || id) LIMIT {size}""").fetchall()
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


def save(path: Path, name: str, headers: list[str], table: list[list], own: int, texts: list[list], guide: Path,
         choices: dict[str, tuple[str, ...]], widths: dict[str, int], wrapped: str) -> int:
    """A workbook for the author's annotation; returns the number of rows.

    Sheet `name`: `table` under `headers` with a running number in front; the last `own` columns are the
    author's and are coloured. `choices` gives, per column letter, the values that its cells offer as a list.
    Sheet "texts": `texts` (item, the rendered discussion, the number of the comment in it). Sheet "guide": the
    lines of the file `guide`. `widths` are the column widths, `wrapped` the letters of the columns whose text wraps.
    """
    book = Workbook()
    sheet, discussions, sheet_guide = book.active, book.create_sheet("texts"), book.create_sheet("guide")
    sheet.title = name
    sheet.append(headers)
    for row in table:
        sheet.append([sheet.max_row] + row)
    discussions.append(["item", "discussion, as step 13 rendered it (cut at 32,000 characters); the comment is the one with the number given here", "number"])
    for row in texts:
        discussions.append(row)
    for line in guide.read_text().splitlines():
        sheet_guide.append([line])
    for used in (sheet, discussions, sheet_guide):  # a text that begins with "=" is a text, not a formula
        for row in used.iter_rows():
            for cell in row:
                if isinstance(cell.value, str) and cell.value.startswith("="):
                    cell.data_type = "s"
    for letter, values in choices.items():
        choice = DataValidation(type="list", formula1='"' + ",".join(values) + '"', allow_blank=True, showErrorMessage=True,
                                errorTitle=sheet[f"{letter}1"].value, error="One of: " + ", ".join(values))
        sheet.add_data_validation(choice)
        choice.add(f"{letter}2:{letter}{sheet.max_row}")
    for column, width in widths.items():
        sheet.column_dimensions[column].width = width
    discussions.column_dimensions["A"].width, discussions.column_dimensions["B"].width, sheet_guide.column_dimensions["A"].width = 8, 160, 160
    wrap, top = Alignment(wrap_text=True, vertical="top"), Alignment(vertical="top")
    for cell in sheet[1]:
        cell.font, cell.alignment = Font(bold=True), wrap
    for cell in sheet[1][len(headers) - own:]:
        cell.fill = PatternFill("solid", start_color="FFF2CC")
    for row in sheet.iter_rows(min_row=2):
        for cell in row:
            cell.alignment = wrap if cell.column_letter in wrapped else top
    for row in discussions.iter_rows(min_row=2):
        row[0].alignment, row[1].alignment, row[2].alignment = top, wrap, top
    for row in sheet_guide.iter_rows():
        row[0].alignment = wrap
    sheet.freeze_panes, discussions.freeze_panes = "C2", "B2"
    path.parent.mkdir(exist_ok=True)
    book.save(path)
    return sheet.max_row - 1


def writable(path: Path, force: bool) -> bool:
    """Whether the workbook may be written: not while Excel has it open, and not over an existing one without --force."""
    if (path.parent / ("~$" + path.name)).exists():
        raise SystemExit(f"{path.name} is open in Excel: close it first")
    if path.exists() and not force:
        print(f"{path} exists and is kept: it may hold the author's labels (--force overwrites it).")
        return False
    return True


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
    items = draw(duckdb.connect(), str(HERE / "data" / "target_comments.parquet"), str(WORK / "texts" / "RC" / "*.parquet"),
                 str(WORK / "texts" / "RS" / "*.parquet"), str(WORK / "discussions" / "part-*.parquet"), args.comments)
    (HERE / "data" / "benchmark").mkdir(parents=True, exist_ok=True)
    pq.write_table(pa.Table.from_pylist(items), HERE / "data" / "benchmark" / "items.parquet", compression="zstd")
    print(f"{len(items)} comments, {sum(item['tokens'] for item in items)} 'OP' tokens; {sum(item['tokens'] > 1 for item in items)} comments "
          f"with more than one, {sum(item['tokens'] == 0 for item in items)} without a token")
    if may_write:
        print(f"{path}: {write(items, path)} rows")

if __name__ == "__main__":
    main()
