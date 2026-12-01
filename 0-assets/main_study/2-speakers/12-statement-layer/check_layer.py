"""Step 12: samples for checking the layer (decide_layer.py) by hand.

  check_layer.py dev NAME [--low 0 --high 0.025] [--per-cell 15]
      A development sample to be annotated blind (by Claude, as in steps 9 and 11): users whose name
      hashes into [low, high), up to N per kind of decision (gender_female, gender_male and age from
      two or more statements, age from one statement, no decision although there are statements,
      statements that differ from the user's flair group). Writes data/NAME_sheet.txt (per user the
      activity, the flairs and the statements about age and gender; the decisions are not shown),
      annotation/NAME_key.tsv (user names and decisions) and expects the annotation in
      annotation/NAME_sample.tsv (uid, gender, trans, birth, confidence, note: the columns and the
      guide of step 11's check_sample.py, without the political ones).
  check_layer.py test NAME [--low 0.025 --high 0.05] [--per-family 120]
      The test sample for the author: N random users with a gender decision and N with an age
      decision. Writes annotation/NAME_review.xlsx: per decision the decision, statements that
      support it and every statement that speaks against it (up to 12), and the user's flairs. The
      author marks what is wrong. annotation/NAME_key.tsv has the user names.
  check_layer.py score NAME
      Compares the annotation with the current decisions (dev) or counts the author's verdicts
      (test), per family.
The users of the pre-2012 rule (step 11's rules were developed on them) are in no sample.
"test" refuses to run if annotation/NAME_review.xlsx exists. "dev" has no such check: it overwrites
data/NAME_sheet.txt and annotation/NAME_key.tsv, also under an existing annotation. The samples
"dev" and "test" in annotation/ were drawn from evidence that has been replaced since and cannot
be drawn again (notes.txt): do not run "dev dev" or "test test". "score" only reads and prints.
"dev" and "test" need data/evidence/flairs.parquet, which only find_evidence.py of step 11 writes
(not scan_all.py), so samples can be drawn from the slice only.

Run with: poetry run python 0-assets/main_study/2-speakers/12-statement-layer/check_layer.py ...
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import math
import sys
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path

import pyarrow.parquet as pq
from openpyxl import Workbook, load_workbook
from openpyxl.styles import Alignment, Font, PatternFill

HERE = Path(__file__).resolve().parent
MAIN = HERE.parents[1]
sys.path.insert(0, str(MAIN / "shared"))
from steps import step_dir  # noqa: E402
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(step_dir("11")))
import check_sample as step11  # noqa: E402
import decide_layer as layer  # noqa: E402
from decide_layer import decide  # noqa: E402

DATA = HERE / "data"
ANNOTATION = HERE / "annotation"
FAMILIES = ("age", "gender", "trans")  # the statements shown
SUPPORT, AGAINST, FLAIRS_SHOWN = 4, 12, 8
DEV_GUIDE = """One line per user in the annotation table: uid, gender, trans, birth, confidence, note (tab-separated).
Only the evidence shown counts: the user's flairs and what they say about themselves (the match is in ⟦ ⟧). Each kind of statement shows how many comments make it and up to six of them.
Statements about other people, negations, hypotheticals, jokes, role play and quotations do not count. One statement can be enough if it is clearly meant; several weak ones are not.
gender: male or female, as the user describes themselves (a trans man: male; a trans woman: female; the next column tells the rest). Empty if the evidence does not settle it.
trans: mtf (trans woman), ftm (trans man), nb (non-binary, genderqueer, agender, genderfluid; "nb afab" or "nb amab" if they say which), trans (trans, but not said which way), or empty.
birth: the birth year or years that their statements about their age (or an age flair such as "male 30 - 34") settle, e.g. 1985 or 1984-1986. "I'm 30" in a comment of 2015 means born in 1984 or 1985. Empty if the statements disagree or are too vague for a generation (silent 1928-45, boomer 1946-64, X 1965-80, millennial 1981-96, Z 1997-2012).
confidence: sure or likely. note: anything worth knowing, e.g. why a statement does not count."""
TEST_GUIDE = """Each block is one decision about one user: the blue row names it, the rows below show the evidence (the match is in ⟦ ⟧).
verdict (blue row): leave it empty if the decision is right. Write wrong if it is not, unsure if what is shown does not let you tell. note: why, in a few words.
gender_male: a cis man. gender_female: a woman, or a trans man or a non-binary person assigned female (socialised as female, as in the flair workbooks). A trans woman is in neither, so gender_female for her is wrong, and so is gender_male for a trans man.
age: the decision names the birth years and the generation (silent 1928-45, boomer 1946-64, X 1965-80, millennial 1981-96, Z 1997-2012; young: born 1981 or later). It is right if the generation is right; a birth year that is off within the generation does not make it wrong. If the birth years lie on both sides of a generation boundary (1996-1997), the decision names only young or old and is right if that is right. "I'm 30" in a comment of 2015 means born in 1984 or 1985.
"for": statements that support the decision (a few of them, chosen at random; the blue row says how many there are). "against": every statement that speaks against it, up to twelve. "flair": the user's most frequent flairs, for what they are worth.
Statements about other people, negations, hypotheticals, jokes, role play and quotations do not count, so a decision can be right although some of its statements are not the user's own, as long as enough are."""


def order(author: str, salt: str) -> str:
    return hashlib.sha1((salt + author).encode()).hexdigest()


def year(utc: int) -> int:
    return datetime.fromtimestamp(utc, tz=timezone.utc).year


def load(data: Path) -> tuple[dict, dict, dict, dict, dict]:
    with open(data / "slice_users.tsv", encoding="utf-8", newline="") as handle:
        listed = {row["author"]: row for row in csv.DictReader(handle, delimiter="\t", quoting=csv.QUOTE_NONE)}
    evidence, flairs = defaultdict(list), defaultdict(list)
    for row in pq.read_table(data / "evidence" / "claims.parquet").to_pylist():
        evidence[row["author"]].append(row)
    for row in pq.read_table(data / "evidence" / "flairs.parquet").to_pylist():
        flairs[row["author"]].append(row)
    history = {row["author"]: row for row in pq.read_table(data / "evidence" / "users.parquet").to_pylist()}
    table = {row["author"]: row["groups"] for row in pq.read_table(decide.STEP10_TABLE, columns=["author", "groups"]).to_pylist()
             if row["author"] in listed}
    return listed, evidence, flairs, history, table


def pool(listed: dict, history: dict, low: float, high: float) -> list[str]:
    return sorted(author for author, row in listed.items()
                  if author in history and row["rule_user"] != "1" and low <= float(row["fraction"]) < high)


def cells_of(result: dict, rows: list[dict], flair_groups) -> set[str]:
    """The kinds of decision that a user stands for in the development sample."""
    groups = result["groups"]
    cells = {f"{group}: {basis}" for group, basis in groups.items() if group in layer.GENDER}
    cells |= {f"age: {basis}" for group, basis in groups.items() if group in ("age_young", "age_old")}
    if not groups and any(row["family"] in FAMILIES for row in rows):
        cells.add("no decision, with statements")
    if "different" in layer.agreement(flair_groups, groups).values():
        cells.add("differs from the flair")
    return cells


def make_dev(name: str, low: float, high: float, per_cell: int, data: Path, annotation: Path) -> None:
    listed, evidence, flairs, history, table = load(data)
    users = pool(listed, history, low, high)
    results = {author: layer.layer_groups(evidence.get(author, [])) for author in users}
    by_cell = defaultdict(list)
    for author in sorted(users, key=lambda author: order(author, name)):
        for cell in cells_of(results[author], evidence.get(author, []), table.get(author, [])):
            by_cell[cell].append(author)
    picked = {author for authors in by_cell.values() for author in authors[:per_cell]}
    annotation.mkdir(exist_ok=True)
    text, key_rows = [DEV_GUIDE], []
    for number, author in enumerate(sorted(picked, key=lambda author: order(author, "order" + name)), start=1):
        uid, result = f"{name[0].upper()}{number:03d}", results[author]
        key_rows.append((uid, author, "; ".join(f"{group}: {basis}" for group, basis in sorted(result["groups"].items())) or "-",
                         f"{result['birth'][0]}-{result['birth'][1]}" if result["birth"] else ""))
        rows = [row for row in evidence.get(author, []) if row["family"] in FAMILIES]
        text.append(f"\n=== {uid} ===")
        text += [f"{source}: {line}" for source, line in step11.evidence_lines(author, set(), rows, flairs.get(author, []),
                                                                               history[author])]
    (data / f"{name}_sheet.txt").write_text("\n".join(text) + "\n", encoding="utf-8")
    with open(annotation / f"{name}_key.tsv", "w", encoding="utf-8") as handle:
        handle.write("uid\tauthor\tdecision\tbirth\n")
        handle.writelines("\t".join(row) + "\n" for row in key_rows)
    print(f"{len(picked)} users of {len(users):,} in [{low}, {high}); " + ", ".join(
        f"{cell} {min(len(authors), per_cell)} of {len(authors)}" for cell, authors in sorted(by_cell.items())))


def review_lines(family: str, result: dict, rows: list[dict], flairs: list[dict], unit: str) -> tuple[str, list[tuple[str, str]]]:
    """The decision of one family in words, and the (kind, text) lines of evidence for and against it."""
    line = lambda row: f"{year(row['created_utc'])} r/{row['subreddit']}: {row['context']}"  # noqa: E731
    chosen = lambda items, n: sorted(sorted(items, key=lambda row: order(row["name"] + row["rule"], unit))[:n],  # noqa: E731
                                     key=lambda row: row["created_utc"])
    texts = lambda items: len({row["name"] for row in items})  # noqa: E731
    if family == "gender":
        group = next(group for group in layer.GENDER if group in result["groups"])
        own = "female" if group == "gender_female" else "male"
        gender = [row for row in rows if row["family"] == "gender"]
        trans = [row for row in rows if row["family"] == "trans"]
        masc = [row for row in trans if row["value"] in ("trans_masc", "afab")]
        if result["trans"]:  # gender_female for a trans man or a non-binary person assigned female
            support, against = masc, [row for row in trans if row["value"] in ("trans_fem", "amab", "cis")]
            decision = (f"{group}: trans, assigned female: {texts(support)} comments say trans man or assigned female, "
                        f"{texts(against)} say trans woman, assigned male or cis")
        else:
            support = [row for row in gender if row["value"] == own]
            against = [row for row in gender if row["value"] != own] + [row for row in trans if row["value"] != "cis"]
            decision = (f"{group}: {texts(support)} comments say {own}, {texts([r for r in gender if r['value'] != own])} say "
                        f"{'male' if own == 'female' else 'female'}, {texts([r for r in trans if r['value'] != 'cis'])} say trans or non-binary")
    else:
        low, high = result["birth"]
        ages = [row for row in rows if row["family"] == "age"]
        support = [row for row in ages if row["birth_lo"] <= high and low <= row["birth_hi"]]
        against = [row for row in ages if not (row["birth_lo"] <= high and low <= row["birth_hi"])]
        groups = ", ".join(sorted(group for group in result["groups"] if group.startswith("age_")))
        decision = (f"born {low}" + (f"-{high}" if high != low else "") + f": {groups}: {texts(support)} comments fit these "
                    f"years, {texts(against)} do not")
        line = lambda row: f"{year(row['created_utc'])} r/{row['subreddit']} [born {row['value']}]: {row['context']}"  # noqa: E731
    lines = [("for", line(row)) for row in chosen(support, SUPPORT)]
    lines += [("against", line(row)) for row in chosen(against, AGAINST)]
    if texts(against) > AGAINST:
        lines.append(("against", f"{texts(against) - AGAINST} more"))
    top = sorted(flairs, key=lambda flair: (-flair["n"], flair["subreddit"], flair["flair"]))[:FLAIRS_SHOWN]
    lines += [("flair", f"r/{flair['subreddit']} ({flair['n']}): {flair['flair']}") for flair in top]
    return decision, lines


def make_test(name: str, low: float, high: float, per_family: int, data: Path, annotation: Path) -> None:
    if (annotation / f"{name}_review.xlsx").exists():
        raise SystemExit(f"{name}_review.xlsx exists and may hold verdicts; choose another name or move it away first.")
    listed, evidence, flairs, history, _table = load(data)
    users = pool(listed, history, low, high)
    results = {author: layer.layer_groups(evidence.get(author, [])) for author in users}
    units = []
    for family in ("gender", "age"):
        decided = [author for author in users if family in layer.families(results[author]["groups"])]
        units += [(family, author) for author in sorted(decided, key=lambda author: order(author, name + family))[:per_family]]
    units.sort(key=lambda unit: order(unit[1], "order" + name + unit[0]))
    annotation.mkdir(exist_ok=True)
    workbook = Workbook()
    sheet = workbook.active
    sheet.title = "review"
    sheet.append(["decision", "verdict", "note", "kind", "evidence (match in ⟦ ⟧)"])
    blue, key_rows = PatternFill("solid", fgColor="DDEBF7"), []
    for number, (family, author) in enumerate(units, start=1):
        uid = f"{name[0].upper()}{number:03d}"
        rows = [row for row in evidence.get(author, []) if row["family"] in FAMILIES]
        decision, lines = review_lines(family, results[author], rows, flairs.get(author, []), uid)
        key_rows.append((uid, author, family, decision))
        sheet.append([uid, None, None, family, decision])
        for cell in sheet[sheet.max_row]:
            cell.fill = blue
        for kind, text in lines:
            sheet.append([uid, None, None, kind, text])
    sheet.freeze_panes = "B2"
    for column, width in zip("ABCDE", (9, 9, 40, 9, 170)):
        sheet.column_dimensions[column].width = width
    for cell in sheet[1]:
        cell.font = Font(bold=True)
    guide = workbook.create_sheet("guide")
    for line in TEST_GUIDE.split("\n"):
        guide.append([line])
        guide.cell(guide.max_row, 1).alignment = Alignment(wrap_text=True, vertical="top")
    guide.column_dimensions["A"].width = 160
    workbook.save(annotation / f"{name}_review.xlsx")
    with open(annotation / f"{name}_key.tsv", "w", encoding="utf-8") as handle:
        handle.write("uid\tauthor\tfamily\tdecision\n")
        handle.writelines("\t".join(row) + "\n" for row in key_rows)
    count = Counter(family for family, _author in units)
    print(f"{len(units)} decisions of {len({author for _family, author in units})} users of {len(users):,} in [{low}, {high}): "
          + ", ".join(f"{family} {n}" for family, n in sorted(count.items())))


def wilson(right: int, total: int, z: float = 1.96) -> tuple[float, float]:
    """The 95% interval of a share (Wilson)."""
    if not total:
        return 0.0, 1.0
    share, spread = right / total, z * z / total
    centre, half = (share + spread / 2) / (1 + spread), z * math.sqrt(share * (1 - share) / total + spread / (4 * total)) / (1 + spread)
    return max(0.0, centre - half), min(1.0, centre + half)


def score_test(name: str, annotation: Path) -> None:
    rows = load_workbook(annotation / f"{name}_review.xlsx", read_only=True)["review"].iter_rows(values_only=True)
    next(rows)
    verdicts = Counter()
    for unit, verdict, note, kind, text in (row[:5] for row in rows):
        if kind in ("gender", "age"):  # the blue row of a decision
            word = str(verdict or "").strip().lower()
            if word not in ("", "wrong", "unsure"):
                raise SystemExit(f"{unit}: verdict '{verdict}' is neither empty, wrong nor unsure")
            verdicts[(kind, word or "right")] += 1
            if word:
                print(f"  {unit} {word}: {text} [{note or ''}]")
    print("family\tdecisions\tright\twrong\tunsure\tright of all\t95% interval")
    for family in ("gender", "age"):
        right, wrong, unsure = (verdicts[(family, word)] for word in ("right", "wrong", "unsure"))
        total = right + wrong + unsure
        low, high = wilson(right, total)
        print(f"{family}\t{total}\t{right}\t{wrong}\t{unsure}\t{right / max(total, 1):.3f}\t{low:.3f}-{high:.3f}")
    print("A decision counts as right only if its verdict is empty; unsure counts against it.")


def score_dev(name: str, data: Path, annotation: Path) -> None:
    _listed, evidence, _flairs, _history, _table = load(data)
    with open(annotation / f"{name}_sample.tsv", encoding="utf-8", newline="") as handle:
        labels = {row["uid"]: row for row in csv.DictReader(handle, delimiter="\t", quoting=csv.QUOTE_NONE)}
    with open(annotation / f"{name}_key.tsv", encoding="utf-8", newline="") as handle:
        key = {row["uid"]: row["author"] for row in csv.DictReader(handle, delimiter="\t", quoting=csv.QUOTE_NONE)}
    right, wrong, missed, errors = Counter(), Counter(), Counter(), []
    for uid, label in sorted(labels.items()):
        result = layer.layer_groups(evidence.get(key[uid], []))
        gold, _birth = step11.gold_groups(label)
        for group, basis in result["groups"].items():
            if group in ("age_young", "age_old") and layer.generation(result["groups"]):
                continue  # the age is counted once: by its generation, or by young or old where the generation is left open
            cell = ("age" if group.startswith("age_") else group, basis)
            if group in gold:
                right[cell] += 1
            else:
                wrong[cell] += 1
                errors.append(f"  {uid} {key[uid]}: decided {group} ({basis}); annotated {sorted(gold) or '-'} "
                              f"[{label.get('confidence') or ''}] {label.get('note') or ''}")
        for group in gold - set(result["groups"]) - {"age_young", "age_old", layer.TRANS}:
            missed["age" if group.startswith("age_") else group] += 1
    print(f"{len(labels)} of {len(key)} users annotated")
    print("group\tbasis\tright\twrong\tprecision")
    for cell in sorted(set(right) | set(wrong)):
        total = right[cell] + wrong[cell]
        print(f"{cell[0]}\t{cell[1]}\t{right[cell]}\t{wrong[cell]}\t{right[cell] / total:.2f}")
    print(f"all\t\t{sum(right.values())}\t{sum(wrong.values())}\t{sum(right.values()) / max(sum(right.values()) + sum(wrong.values()), 1):.2f}")
    print("Groups the annotation has and the decision does not: " + (", ".join(f"{g} {n}" for g, n in sorted(missed.items())) or "none"))
    print("Decisions the annotation does not share:")
    print("\n".join(errors) or "  none")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("command", choices=("dev", "test", "score"))
    parser.add_argument("name")
    parser.add_argument("--low", type=float)
    parser.add_argument("--high", type=float)
    parser.add_argument("--per-cell", type=int, default=15)
    parser.add_argument("--per-family", type=int, default=120)
    parser.add_argument("--data", type=Path, default=DATA)
    parser.add_argument("--annotation", type=Path, default=ANNOTATION)
    args = parser.parse_args()
    if args.command == "dev":
        make_dev(args.name, 0.0 if args.low is None else args.low, 0.025 if args.high is None else args.high,
                 args.per_cell, args.data, args.annotation)
    elif args.command == "test":
        make_test(args.name, 0.025 if args.low is None else args.low, 0.05 if args.high is None else args.high,
                  args.per_family, args.data, args.annotation)
    elif (args.annotation / f"{args.name}_review.xlsx").exists():
        score_test(args.name, args.annotation)
    else:
        score_dev(args.name, args.data, args.annotation)


if __name__ == "__main__":
    main()
