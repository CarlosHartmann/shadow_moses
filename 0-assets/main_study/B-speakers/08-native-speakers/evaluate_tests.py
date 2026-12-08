"""The figures of the two tests of the L1/L2 labels, from the files that are tracked in git.

For each test it reads
  annotation/NAME_sample.xlsx   the author's blind labels (sheet "annotate": the label stands on a user's first row)
  evidence/NAME_key.tsv         uid, author, and the label and basis that the rules gave when the sample was drawn
  lists/labels.tsv              the labels of the full run, i.e. of the rules as they are now
and prints two comparisons with the author's labels: the labels of the key (the test proper) and the present
labels of the same users (in-sample, since the last rules were written after the tests). A label is right if
the author gave the same one; it is on the wrong side if the author gave the other of L1 and L2.

The precision per label is weighted by how many users of the test's slice have each basis. The slice is found
from the user names (notes.txt, "How the slices are defined") and counted in lists/labels.tsv, so the weights are
those of the present rules. That is the only state that is kept: the weights of the first test, when residence
still gave L1, cannot be made again, and the script prints that test's weighted figures only for the present labels.

DROPPED names the sampled users whom a rule that was made stricter while the test was being annotated left
without a label; they are not counted for the key (notes.txt, "Second test").

Run (from the repository root; no options; it only reads and prints):
  poetry run python 0-assets/main_study/B-speakers/08-native-speakers/evaluate_tests.py
"""
import csv
import hashlib
from collections import Counter
from pathlib import Path

import openpyxl

HERE = Path(__file__).resolve().parent
TESTS = {"test": (0.50, 0.52), "test2": (0.70, 0.72)}   # the part of the users each sample was drawn from
DROPPED = {"test": set(), "test2": {"N030"}}
LABELLED = ("L1", "L2")


def position(name: str) -> float:
    """Where a user lies in [0, 1): the first 8 hexadecimal digits of the SHA-1 of the name, as a fraction."""
    return int(hashlib.sha1(name.encode()).hexdigest()[:8], 16) / 2 ** 32


def read_key(path: Path) -> list[dict]:
    with open(path, newline="") as handle:
        return list(csv.DictReader(handle, delimiter="\t"))


def read_labels(path: Path) -> dict[str, tuple[str, str]]:
    with open(path, newline="") as handle:
        return {row["author"]: (row["label"], row["basis"]) for row in csv.DictReader(handle, delimiter="\t")}


def read_annotation(path: Path) -> dict[str, str]:
    """The author's label per uid: the label cell of the row whose source is "activity"."""
    sheet = openpyxl.load_workbook(path, read_only=True)["annotate"]
    rows = sheet.iter_rows(values_only=True)
    header = next(rows)
    user, label, source = (header.index(name) for name in ("user", "label", "source"))
    return {row[user]: (row[label] or "").strip() for row in rows if row[source] == "activity"}


def compare(predicted: dict[str, tuple[str, str]], annotated: dict[str, str]) -> dict:
    """Right and all per (label, basis) for the users with a predicted label, and those on the wrong side."""
    cells, wrong_side = {}, []
    for uid, (label, basis) in sorted(predicted.items()):
        if label not in LABELLED:
            continue
        right, total = cells.get((label, basis), (0, 0))
        cells[label, basis] = (right + (annotated[uid] == label), total + 1)
        if annotated[uid] in LABELLED and annotated[uid] != label:
            wrong_side.append(uid)
    return {"cells": cells, "wrong_side": wrong_side}


def weighted(cells: dict, weights: Counter, label: str | None = None) -> float | None:
    """Precision with each basis weighted by its users in the slice; None if a basis has no weight."""
    chosen = {cell: counts for cell, counts in cells.items() if label in (None, cell[0])}
    if not chosen or any(not weights[cell] for cell in chosen):
        return None
    return sum(weights[cell] * right / total for cell, (right, total) in chosen.items()) / sum(weights[cell] for cell in chosen)


def report(title: str, result: dict, weights: Counter, with_weights: bool) -> list[str]:
    cells = result["cells"]
    lines = [title]
    for (label, basis), (right, total) in sorted(cells.items()):
        lines.append(f"  {label} {basis}: {right} of {total}")
    right, total = (sum(counts[i] for counts in cells.values()) for i in (0, 1))
    lines.append(f"  all labels: {right} of {total}; on the wrong side: {len(result['wrong_side'])}"
                 + (f" ({', '.join(result['wrong_side'])})" if result["wrong_side"] else ""))
    if with_weights:
        parts = [(name, weighted(cells, weights, label)) for name, label in (("L1", "L1"), ("L2", "L2"), ("overall", None))]
        lines.append("  weighted by the bases of the slice: " + ", ".join(f"{name} {value:.2f}" for name, value in parts if value is not None))
    return lines


def main() -> None:
    labels = read_labels(HERE / "lists" / "labels.tsv")
    for name, (low, high) in TESTS.items():
        key = read_key(HERE / "evidence" / f"{name}_key.tsv")
        annotated = read_annotation(HERE / "annotation" / f"{name}_sample.xlsx")
        weights = Counter(value for author, value in labels.items() if low <= position(author) < high)
        slice_size = sum(weights.values())
        print(f"{name}: {len(key)} users sampled from the {slice_size:,} of the slice [{low}, {high}); "
              f"the author labelled {sum(annotated[row['uid']] in LABELLED for row in key)} of them L1 or L2")
        at_test = {row["uid"]: (row["label"], row["basis"]) for row in key if row["uid"] not in DROPPED[name]}
        now = {row["uid"]: labels[row["author"]] for row in key}
        known = all(weights[cell] for cell in compare(at_test, annotated)["cells"])
        for line in report("  the labels of the key (the rules when the sample was drawn"
                           + (f"; without {', '.join(sorted(DROPPED[name]))}" if DROPPED[name] else "") + ")",
                           compare(at_test, annotated), weights, known):
            print(line)
        if not known:
            print("  (not weighted: a basis of that time no longer exists, and the slice of that time is not kept)")
        for line in report("  the present labels of the same users (in-sample)", compare(now, annotated), weights, True):
            print(line)
        print("  the slice by its present labels: " + ", ".join(
            f"{label} {sum(n for (l, _), n in weights.items() if l == label):,} "
            f"({sum(n for (l, _), n in weights.items() if l == label) / slice_size:.1%})" for label in ("L1", "L2", "ambiguous")))


if __name__ == "__main__":
    main()
