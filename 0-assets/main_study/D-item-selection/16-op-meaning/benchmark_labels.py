"""Step 16: the author's labels of the benchmark sample, as scripts read them.

The labels are in annotation/op_meaning_benchmark.xlsx, one row per "OP" token (benchmark_sample.py
wrote the workbook; notes.txt says how the labels were arrived at). A comment is marked as not
English by the meaning "not_english" or by a note that begins with "not English".

The benchmark workbooks of steps 17 and 18 show only the comments that pass here (passing): every
token has a label, the comment is in English, and at least one token means the original poster.
"""

from __future__ import annotations

from pathlib import Path

from openpyxl import load_workbook

HERE = Path(__file__).resolve().parent
WORKBOOK = HERE / "annotation" / "op_meaning_benchmark.xlsx"


def read(path: Path = WORKBOOK) -> dict[str, dict]:
    """Per item: {"meanings": the labels of its tokens in order (None where there is none), "not_english": bool}."""
    labels: dict[str, dict] = {}
    for row in load_workbook(path, read_only=True)["tokens"].iter_rows(min_row=2, values_only=True):
        cells = list(row) + [None] * (11 - len(row))
        item, meaning, note = cells[1], cells[9] or None, str(cells[10] or "")
        entry = labels.setdefault(item, {"meanings": [], "not_english": False})
        entry["meanings"].append(meaning)
        entry["not_english"] = entry["not_english"] or meaning == "not_english" or note.strip().lower().startswith("not english")
    return labels


def passing(labels: dict[str, dict]) -> dict[str, int]:
    """Per item that goes on to steps 17 and 18: the number (from 1) of its first token that means the original poster."""
    return {item: entry["meanings"].index("poster") + 1 for item, entry in labels.items()
            if all(entry["meanings"]) and not entry["not_english"] and "poster" in entry["meanings"]}
