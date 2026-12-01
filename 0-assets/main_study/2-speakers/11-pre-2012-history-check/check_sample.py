"""Step 11: samples for checking the decisions of decide_groups.py by hand.

  check_sample.py make NAME --low A --high B [--per-cell N] [--exclude OTHER ...]
      Samples checked users whose name hashes into [A, B) (sha1, as a fraction), up to N per kind of
      decision (group and what it rests on; users with statements but no group), N/2 per group that
      rests on a flair (those follow the flair annotation of step 10) and 5 users without any
      evidence, and writes annotation/NAME_sample.xlsx (sheets "annotate" and "guide"; users are
      numbered, the decisions are not shown), data/NAME_sheet.txt (the same as plain text) and
      annotation/NAME_key.tsv (number, user name, the decision at the time of sampling; not to be
      opened before the annotation is done). --exclude leaves out the users of earlier samples (by
      their key files).
  check_sample.py score NAME
      Compares the annotation (annotation/NAME_sample.xlsx, or annotation/NAME_sample.tsv if it
      exists) with the current decisions and prints the agreement per kind of decision. It only
      reads. A row of the workbook without any entry counts as not annotated.
"make" refuses to run only if annotation/NAME_sample.xlsx exists. The samples dev and dev2 have no
workbook in annotation/ (their annotations are dev_sample.tsv and dev2_sample.tsv), so "make dev"
or "make dev2" would overwrite their key files and sheets. The three samples dev, dev2 and test
were drawn by the decisions of 2026-11-18 and cannot be drawn again (notes.txt, "Checking"): do
not run "make" under these names. The defaults of --low, --high and --per-cell are not the values
with which they were drawn.

Run with: poetry run python 0-assets/main_study/2-speakers/11-pre-2012-history-check/check_sample.py ...
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import sys
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path

import pyarrow.parquet as pq
from openpyxl import Workbook, load_workbook
from openpyxl.styles import Alignment, Font, PatternFill

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import decide_groups as decide  # noqa: E402
from decide_groups import step10  # noqa: E402

DATA = HERE / "data"
ANNOTATION = HERE / "annotation"
LABELS = ["gender", "trans", "political", "gender_political", "birth", "confidence", "note"]
SHOWN_PER_CLAIM = 6
SHOWN_FLAIRS = 20
GUIDE = """Fill in the blue row of each user. Leave a cell empty if the evidence does not settle it.
Only the evidence shown counts: the user's flairs and what they say about themselves (the match is in ⟦ ⟧). Each kind of statement shows how many comments make it and up to six of them.
Statements about other people, negations, hypotheticals, jokes, role play and quotations do not count. One statement can be enough if it is clearly meant; several weak ones are not.
Flairs count as in the flair workbooks of steps 3 and 10 (grouped_flairs.xlsx, new_flairs.xlsx), in the subreddits of the groups: e.g. "Feminist" in askfeminists is political progressive, a tumblrinaction flair about gender politics is gender_political conservative, "female 30 - 35" on comments of 2020 gives the birth years 1984-1990.
The first line of each user names the group that the pre-2012 subreddit rule had suggested (the user commented in a subreddit of that group before 2012). It is shown for information and is not evidence.

gender: male or female, as the user describes themselves (a trans man: male; a trans woman: female; the next column tells the rest).
trans: mtf (trans woman), ftm (trans man), nb (non-binary, genderqueer, agender, genderfluid; "nb afab" or "nb amab" if they say which), trans (trans, but not said which way), or empty.
political: conservative or progressive, only for clear statements about themselves or a clear flair. conservative: conservative, Republican, right-wing, Tory, Trump supporter. progressive: liberal (in the American sense), progressive, leftist, socialist, communist, Marxist, anarchist, Democrat, social democrat, Sanders supporter.
    Not enough: libertarian, centrist, moderate, independent, feminist alone, an opinion on a single issue, "fiscally conservative, socially liberal", a party they have left.
gender_political: conservative if they call themselves a men's rights activist, anti-feminist, gender-critical or TERF, red pill or MGTOW; otherwise empty. (The progressive side follows from the trans column.)
birth: the birth year or years that their statements about their age settle, e.g. 1985 or 1984-1986. "I'm 30" in a comment of 2015 means born in 1984 or 1985. Empty if the statements disagree or are too vague for a generation.
confidence: sure or likely. note: anything worth knowing, e.g. why a statement does not count.

The decisions for these users are in {name}_key.tsv next to this workbook: do not open it before you are done.

How the groups follow: gender male and not trans: gender_male. gender female and not trans, ftm, or nb afab: gender_female. Any entry in trans: gender_political_progressive. birth: the generation and young (born 1981 or later) or old."""


def fraction(author: str) -> float:
    return int(hashlib.sha1(author.encode()).hexdigest()[:12], 16) / 16**12


def load(data: Path) -> tuple[dict, dict, dict, dict]:
    with open(decide.RULE_USERS, encoding="utf-8", newline="") as handle:
        suggested = defaultdict(set)
        for row in csv.DictReader(handle, delimiter="\t", quoting=csv.QUOTE_NONE):
            suggested[row["author"]].add(row["group"])
    evidence, flairs = defaultdict(list), defaultdict(list)
    for row in pq.read_table(data / "evidence" / "claims.parquet").to_pylist():
        evidence[row["author"]].append(row)
    for row in pq.read_table(data / "evidence" / "flairs.parquet").to_pylist():
        flairs[row["author"]].append(row)
    history = {row["author"]: row for row in pq.read_table(data / "evidence" / "users.parquet").to_pylist()}
    return suggested, evidence, flairs, history


def cells_of(result: dict, rows: list[dict]) -> set[tuple[str, str]]:
    """The kinds of decision a user stands for: (group, basis), with the age groups as one."""
    cells = {("age" if group.startswith("age_") else group, basis) for group, basis in result["groups"].items()}
    if not cells:
        cells.add(("no group", "with statements" if any(row["family"] != "flair" for row in rows) else "no evidence"))
    return cells


def limit(cell: tuple[str, str], per_cell: int) -> int:
    """How many users to sample for a kind of decision."""
    return 5 if cell == ("no group", "no evidence") else per_cell // 2 if cell[1] == decide.FLAIR else per_cell


def evidence_lines(author: str, suggested: set[str], rows: list[dict], flairs: list[dict], history: dict) -> list[tuple[str, str]]:
    """(source, text) lines for one user, in a fixed order."""
    year = lambda utc: datetime.fromtimestamp(utc, tz=timezone.utc).year  # noqa: E731
    lines = [("activity", f"{history['comments']:,} comments, {history['submissions']:,} submissions, "
                          f"{year(history['first_utc'])}-{year(history['last_utc'])}"
                          + (f"; the subreddit rule suggested: {', '.join(sorted(suggested))}" if suggested else ""))]
    for flair in sorted(flairs, key=lambda f: (-f["n"], f["subreddit"], f["flair"]))[:SHOWN_FLAIRS]:
        lines.append((f"flair r/{flair['subreddit']} ({flair['n']})", flair["flair"]))
    if len(flairs) > SHOWN_FLAIRS:
        lines.append(("flairs", f"{len(flairs) - SHOWN_FLAIRS} more, each on fewer comments"))
    by_claim = defaultdict(list)
    for row in rows:
        if row["family"] != "flair":
            by_claim[(row["family"], "" if row["family"] == "age" else row["value"])].append(row)
    for (family, value), claims in sorted(by_claim.items()):
        texts = len({row["name"] for row in claims})
        lines.append((f"{family} {value}".strip(), f"{texts} comment{'s' if texts != 1 else ''}"))
        picked = sorted(claims, key=lambda row: hashlib.sha1((row["name"] + row["rule"]).encode()).hexdigest())[:SHOWN_PER_CLAIM]
        for row in sorted(picked, key=lambda row: row["created_utc"]):
            lines.append((f"  {year(row['created_utc'])} r/{row['subreddit']}", row["context"]))
    return lines


def make(name: str, low: float, high: float, per_cell: int, data: Path, annotation: Path, exclude: list[str]) -> None:
    if (annotation / f"{name}_sample.xlsx").exists():
        raise SystemExit(f"{name}_sample.xlsx exists and may hold annotations; choose another name or move it away first.")
    suggested, evidence, flairs, history = load(data)
    seen = set()
    for other in exclude:
        with open(annotation / f"{other}_key.tsv", encoding="utf-8", newline="") as handle:
            seen.update(row["author"] for row in csv.DictReader(handle, delimiter="\t", quoting=csv.QUOTE_NONE))
    pool = sorted((author for author in suggested
                   if author in history and author not in seen and low <= fraction(author) < high), key=fraction)
    results = {author: decide.history_groups(evidence.get(author, [])) for author in pool}
    by_cell = defaultdict(list)
    for author in pool:
        for cell in cells_of(results[author], evidence.get(author, [])):
            by_cell[cell].append(author)
    picked = set()
    for cell, authors in sorted(by_cell.items()):
        picked.update(authors[:limit(cell, per_cell)])
    users = sorted(picked, key=lambda author: hashlib.sha1(("order" + author).encode()).hexdigest())
    annotation.mkdir(exist_ok=True)
    workbook = Workbook()
    sheet = workbook.active
    sheet.title = "annotate"
    sheet.append(["user", *LABELS, "source", "evidence (match in ⟦ ⟧)"])
    blue, text_lines, key_rows = PatternFill("solid", fgColor="DDEBF7"), [], []
    for number, author in enumerate(users, start=1):
        uid = f"{name[0].upper()}{number:03d}"
        result = results[author]
        key_rows.append((uid, author, "; ".join(f"{group}: {basis}" for group, basis in sorted(result["groups"].items())) or "-",
                         f"{result['birth'][0]}-{result['birth'][1]}" if result["birth"] else ""))
        lines = evidence_lines(author, suggested[author], evidence.get(author, []), flairs.get(author, []), history[author])
        text_lines.append(f"\n=== {uid} ===")
        for index, (source, text) in enumerate(lines):
            sheet.append([uid, *[None] * len(LABELS), source, text])
            if index == 0:
                for cell in sheet[sheet.max_row][:len(LABELS) + 1]:
                    cell.fill = blue
            text_lines.append(f"{source}: {text}")
    sheet.freeze_panes = "B2"
    for column, width in zip("ABCDEFGHIJ", (7, 9, 9, 13, 15, 11, 11, 30, 26, 150)):
        sheet.column_dimensions[column].width = width
    for row in sheet.iter_rows(min_row=1, max_row=1):
        for cell in row:
            cell.font = Font(bold=True)
    guide = workbook.create_sheet("guide")
    for line in GUIDE.format(name=name).split("\n"):
        guide.append([line])
        guide.cell(guide.max_row, 1).alignment = Alignment(wrap_text=True, vertical="top")
    guide.column_dimensions["A"].width = 160
    workbook.save(annotation / f"{name}_sample.xlsx")
    (data / f"{name}_sheet.txt").write_text(GUIDE.format(name=name) + "\n" + "\n".join(text_lines) + "\n", encoding="utf-8")
    with open(annotation / f"{name}_key.tsv", "w", encoding="utf-8") as handle:
        handle.write("uid\tauthor\tdecision\tbirth\n")
        handle.writelines("\t".join(row) + "\n" for row in key_rows)
    print(f"{len(users)} users of {len(pool):,} in the slice; cells: " + ", ".join(
        f"{cell[0]} / {cell[1]} {min(len(authors), limit(cell, per_cell))} of {len(authors)}"
        for cell, authors in sorted(by_cell.items())))


def gold_groups(label: dict) -> tuple[set[str], tuple[int, int] | None]:
    """The groups that an annotation stands for (see the guide)."""
    gender, trans = (label.get("gender") or "").strip().lower(), (label.get("trans") or "").strip().lower()
    groups = set()
    if trans:
        groups.add("gender_political_progressive")
        if trans.startswith("ftm") or "afab" in trans:
            groups.add("gender_female")
    elif gender in ("male", "female"):
        groups.add(f"gender_{gender}")
    political = (label.get("political") or "").strip().lower()
    if political in ("conservative", "progressive"):
        groups.add(f"political_{political}")
    if (label.get("gender_political") or "").strip().lower() == "conservative":
        groups.add("gender_political_conservative")
    birth = None
    years = [int(part) for part in str(label.get("birth") or "").replace("–", "-").split("-") if part.strip().isdigit()]
    if years:
        birth = (min(years), max(years))
        groups.update(step10.age_groups({birth})[0])
    return groups, birth


def read_labels(name: str, annotation: Path) -> dict[str, dict]:
    table = annotation / f"{name}_sample.tsv"
    if table.exists():
        with open(table, encoding="utf-8", newline="") as handle:
            return {row["uid"]: row for row in csv.DictReader(handle, delimiter="\t", quoting=csv.QUOTE_NONE)}
    labels = {}
    rows = load_workbook(annotation / f"{name}_sample.xlsx", read_only=True)["annotate"].iter_rows(values_only=True)
    header = [str(cell) for cell in next(rows)]
    for row in rows:
        if row[0] and row[0] not in labels:
            labels[row[0]] = dict(zip(header[1:len(LABELS) + 1], row[1:len(LABELS) + 1]))
    return labels


def score(name: str, data: Path, annotation: Path) -> None:
    suggested, evidence, _flairs, _history = load(data)
    labels = read_labels(name, annotation)
    with open(annotation / f"{name}_key.tsv", encoding="utf-8", newline="") as handle:
        key = {row["uid"]: row["author"] for row in csv.DictReader(handle, delimiter="\t", quoting=csv.QUOTE_NONE)}
    annotated = {uid: label for uid, label in labels.items()
                 if any(str(label.get(column) or "").strip() for column in LABELS)}
    print(f"{len(annotated)} of {len(key)} users annotated (a row without any entry counts as not annotated)")
    right, wrong, missed, errors = Counter(), Counter(), Counter(), []
    for uid, label in sorted(annotated.items()):
        author = key[uid]
        result = decide.history_groups(evidence.get(author, []))
        gold, _birth = gold_groups(label)
        for group, basis in result["groups"].items():
            cell = ("age" if group.startswith("age_") else group, basis)
            if group in gold:
                right[cell] += 1
            else:
                wrong[cell] += 1
                errors.append(f"  {uid} {author}: decided {group} ({basis}); annotated {sorted(gold) or '-'} "
                              f"[{label.get('confidence') or ''}] {label.get('note') or ''}")
        for group in gold - set(result["groups"]):
            missed["age" if group.startswith("age_") else group] += 1
    print("group\tbasis\tright\twrong\tprecision")
    for cell in sorted(set(right) | set(wrong)):
        total = right[cell] + wrong[cell]
        print(f"{cell[0]}\t{cell[1]}\t{right[cell]}\t{wrong[cell]}\t{right[cell] / total:.2f}")
    all_right, all_wrong = sum(right.values()), sum(wrong.values())
    print(f"all\t\t{all_right}\t{all_wrong}\t{all_right / max(all_right + all_wrong, 1):.2f}")
    print("Groups the annotation has and the decision does not: " + (", ".join(f"{g} {n}" for g, n in sorted(missed.items())) or "none"))
    print("Decisions the annotation does not share:")
    print("\n".join(errors) or "  none")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("command", choices=("make", "score"))
    parser.add_argument("name")
    parser.add_argument("--low", type=float, default=0.0)
    parser.add_argument("--high", type=float, default=0.1)
    parser.add_argument("--per-cell", type=int, default=10)
    parser.add_argument("--exclude", nargs="*", default=[], metavar="OTHER")
    parser.add_argument("--data", type=Path, default=DATA)
    parser.add_argument("--annotation", type=Path, default=ANNOTATION)
    args = parser.parse_args()
    if args.command == "make":
        make(args.name, args.low, args.high, args.per_cell, args.data, args.annotation, args.exclude)
    else:
        score(args.name, args.data, args.annotation)


if __name__ == "__main__":
    main()
