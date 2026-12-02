"""Workbooks in which the author annotates a sample: what the steps that write one have in common.

A workbook has a sheet of rows to label (the author's columns are the last ones and are coloured; a
column can offer its values as a list), a sheet "texts" with the rendered discussions if the rows
need them, and a sheet "guide" with the guide as the author reads it. The scripts that write such a
workbook never overwrite one that may hold labels (writable).
"""

from __future__ import annotations

import html
from pathlib import Path

from openpyxl import Workbook
from openpyxl.cell.cell import ILLEGAL_CHARACTERS_RE
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.worksheet.datavalidation import DataValidation

MAX_CELL = 32_000


def clean(text: str) -> str:
    """A text as it can stand in a cell: entities resolved, no characters that a workbook cannot hold, cut to the cell's size."""
    return ILLEGAL_CHARACTERS_RE.sub("", html.unescape(text or ""))[:MAX_CELL]


def number(comment: str) -> int:
    return int(comment[3:], 36)


def save(path: Path, name: str, headers: list[str], table: list[list], own: int, texts: list[list] | None, guide: Path,
         choices: dict[str, tuple[str, ...]], widths: dict[str, int], wrapped: str) -> int:
    """A workbook for the author's annotation; returns the number of rows.

    Sheet `name`: `table` under `headers` with a running number in front; the last `own` columns are the
    author's and are coloured. `choices` gives, per column letter, the values that its cells offer as a list.
    Sheet "texts": `texts` (item, the rendered discussion, the number of the comment in it); left out if `texts` is None. Sheet "guide": the
    lines of the file `guide`. `widths` are the column widths, `wrapped` the letters of the columns whose text wraps.
    """
    book = Workbook()
    sheet, discussions, sheet_guide = book.active, book.create_sheet("texts"), book.create_sheet("guide")
    sheet.title = name
    sheet.append(headers)
    for row in table:
        sheet.append([sheet.max_row] + row)
    discussions.append(["item", "discussion, as step 13 rendered it (cut at 32,000 characters); the comment is the one with the number given here", "number"])
    for row in texts or []:
        discussions.append(row)
    if texts is None:
        book.remove(discussions)
    for line in guide.read_text().splitlines():
        sheet_guide.append([line])
    for used in book.worksheets:  # a text that begins with "=" is a text, not a formula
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
    for row in discussions.iter_rows(min_row=2) if texts is not None else []:
        row[0].alignment, row[1].alignment, row[2].alignment = top, wrap, top
    for row in sheet_guide.iter_rows():
        row[0].alignment = wrap
    sheet.freeze_panes = "C2"
    discussions.freeze_panes = "B2"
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
