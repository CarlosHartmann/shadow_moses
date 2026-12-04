"""Step 15, part 4: the language filter measured against the author's labels.

The filter takes out a comment if the detectors nominate it (detect_language.py) and the language
model then calls it not English (review_language.py). This script says how close that comes to the
author's judgment, from the benchmark sample (language_benchmark.py; the labels are in
annotation/language_labels.tsv, and notes.txt says how they were arrived at).

What is counted, per part of the sample (both, one, near, rest):
- how many comments the author calls not English;
- in the nominated parts (both, one), what the model does with them: taken out rightly, an English
  comment taken out wrongly, a comment that is not English left in;
- in the other parts (near, rest) the filter looks at nothing, so every comment there that the
  author calls not English is one the filter misses. What the model says about them is given beside
  it; it decides nothing.
The sample is not a simple random one: comments that are not English are rare, and the parts where
they are likely were sampled more densely. The figures for the material are therefore weighted:
the share in each part of the sample times the size of that part in the material as it is on the
day (counted here from data/language.parquet and the comments that passed step 14, not taken from
benchmark_strata.tsv, which has the sizes of the day of the draw).

A sample comment that is no longer in the material (taken out by a later rule of step 14) is left
out and named. A comment that the author marked "unclear" is left out as well.

Where a count is zero, the sample still allows some: with n comments and none found, up to
1 - 0.05 ** (1 / n) of the part can be of that kind (95%). For the part "rest", with 50 comments of
more than three million, that is a wide margin. `--passed RUN` therefore adds a run of the model
over many comments that the detectors let pass (review_language.py ask --passed N): how many it
calls not English, and the margin that leaves. That figure rests on the model, not on the author;
the comments it names are listed so that the author can look at them.

Writes benchmark_scores.txt.
Run: poetry run python 0-assets/main_study/D-item-selection/15-language-filter/score_language.py RUN [--passed RUN]
(RUN: the name of a run over the benchmark, a folder in data/review/)
"""

from __future__ import annotations

import argparse
import csv
import math
import sys
from datetime import datetime, timezone
from pathlib import Path

import duckdb

HERE = Path(__file__).resolve().parent
MAIN = HERE.parents[1]
sys.path.insert(0, str(MAIN / "shared"))
sys.path.insert(0, str(HERE))
import openrouter  # noqa: E402
from language_benchmark import KEY, PASSED, STRATA, read_key, strata  # noqa: E402

LABELS = HERE / "annotation" / "language_labels.tsv"
NOMINATED = ("both", "one")  # the parts that the detectors nominate, and the model therefore reads
COUNTS = ("comments", "not English (author)", "taken out rightly", "taken out wrongly", "left in wrongly", "not English (model)")


def read_labels(path: Path) -> dict[str, str]:
    """The author's label per item."""
    with path.open(newline="", encoding="utf-8") as handle:
        return {row["item"]: row["language"] for row in csv.DictReader(handle, delimiter="\t") if row["language"]}


def verdicts(records: dict[str, dict]) -> dict[str, str]:
    """What a run says per comment: english, not_english, unclear, or unread if the answer could not be read."""
    return {comment: (record.get("parsed") or {}).get("verdict", "unread") for comment, record in records.items()}


def count(sample: list[dict], labels: dict[str, str], said: dict[str, str]) -> dict[str, dict[str, int]]:
    """Per part, the counts named in COUNTS. `sample`: the usable items (item, stratum, id)."""
    counts = {part: dict.fromkeys(COUNTS, 0) for part in STRATA}
    for item in sample:
        row, foreign, named = counts[item["stratum"]], labels[item["item"]] == "not_english", said.get(item["id"]) == "not_english"
        row["comments"] += 1
        row["not English (author)"] += foreign
        row["not English (model)"] += named
        if item["stratum"] in NOMINATED:
            row["taken out rightly"] += foreign and named
            row["taken out wrongly"] += named and not foreign
            row["left in wrongly"] += foreign and not named
        else:
            row["left in wrongly"] += foreign  # nobody reads these comments: what is not English among them stays
    return counts


def weighted(counts: dict[str, dict[str, int]], sizes: dict[str, int], name: str) -> float:
    """The count `name` in the material: per part, its share in the sample times the size of the part."""
    return sum(sizes[part] * row[name] / row["comments"] for part, row in counts.items() if row["comments"])


def margin(found: int, looked: int) -> float | None:
    """With none found among `looked`, the largest share that this still allows (95%); None if some were found or nothing was looked at."""
    return 1 - 0.05 ** (1 / looked) if looked and not found else None


def upper(found: int, looked: int) -> float:
    """The largest share that `found` among `looked` still allows (the upper end of a one-sided 95% interval, exact)."""
    def at_most(share: float) -> float:  # the chance of finding `found` or fewer if the share were `share`
        return sum(math.exp(math.lgamma(looked + 1) - math.lgamma(k + 1) - math.lgamma(looked - k + 1)
                            + k * math.log(share) + (looked - k) * math.log1p(-share)) for k in range(found + 1))
    low, high = found / looked, 1.0
    for _ in range(60):
        middle = (low + high) / 2
        low, high = (middle, high) if middle < 1 and at_most(middle) > 0.05 else (low, middle)
    return high


def report(counts: dict[str, dict[str, int]], sizes: dict[str, int]) -> list[str]:
    lines = ["part\tin the material\t" + "\t".join(COUNTS)]
    lines += [f"{part}\t{sizes[part]:,}\t" + "\t".join(str(counts[part][name]) for name in COUNTS) for part in STRATA]
    material = sum(sizes.values())
    foreign, right, wrong, missed = (weighted(counts, sizes, name) for name in COUNTS[1:5])
    english_nominated = sum(sizes[part] * (1 - counts[part]["not English (author)"] / counts[part]["comments"]) for part in NOMINATED)
    lines += ["", "Weighted to the material",
              f"comments with letters that passed step 14\t{material:,}",
              f"not English by the author's judgment\t{foreign:,.0f}\t{foreign / material:.2%}",
              f"taken out rightly\t{right:,.0f}\t{right / foreign:.1%} of the comments that are not English" if foreign else "taken out rightly\t0",
              f"taken out wrongly (English)\t{wrong:,.0f}\t{wrong / english_nominated:.1%} of the nominated comments that are English",
              f"left in wrongly\t{missed:,.0f}"]
    for part in STRATA:
        row = counts[part]
        what = "handled wrongly" if part in NOMINATED else "left in wrongly"
        most = margin(row["taken out wrongly"] + row["left in wrongly"], row["comments"])
        if most is not None:
            lines.append(f"none {what} among the {row['comments']} of '{part}': the sample allows up to {most:.1%} of the part, {most * sizes[part]:,.0f} comments")
    return lines


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("run", help="a run over the benchmark (a folder in data/review/)")
    parser.add_argument("--passed", help="a run over comments that the detectors let pass (a folder in data/review/)")
    args = parser.parse_args()
    review = HERE / "data" / "review"
    con = duckdb.connect()
    strata(con, str(HERE / "data" / "language.parquet"), str(PASSED))
    sizes = {part: 0 for part in STRATA} | dict(con.execute("SELECT stratum, count(*) FROM parts GROUP BY 1").fetchall())
    present = {row[0] for row in con.execute("SELECT id FROM parts").fetchall()}
    key, labels = read_key(KEY), read_labels(LABELS)
    gone = [item["item"] for item in key if item["id"] not in present]
    open_items = [item["item"] for item in key if item["id"] in present and labels.get(item["item"]) not in ("english", "not_english")]
    sample = [item for item in key if item["id"] in present and labels.get(item["item"]) in ("english", "not_english")]
    said = verdicts(openrouter.stored(review / args.run))
    unanswered = [item["item"] for item in sample if said.get(item["id"]) not in ("english", "not_english")]
    lines = [f"Written {datetime.now(timezone.utc):%Y-%m-%d %H:%M} UTC by score_language.py.",
             f"Run over the benchmark: {args.run}.",
             f"Sample: {len(key)} comments; scored {len(sample)}. No longer in the material: {', '.join(gone) or 'none'}. "
             f"Without a label of english or not_english: {', '.join(open_items) or 'none'}. "
             f"Without a verdict of the model (counted as left in): {', '.join(unanswered) or 'none'}.", ""]
    lines += report(count(sample, labels, said), sizes)
    apart = [f"{item['item']} ({item['stratum']}): author {labels[item['item']]}, model {said.get(item['id'], 'no answer')}"
             for item in sample if (labels[item["item"]] == "not_english") != (said.get(item["id"]) == "not_english")]
    lines += ["", f"Comments on which the model and the author differ: {len(apart)}"] + apart
    if args.passed:
        passed = {comment: verdict for comment, verdict in verdicts(openrouter.stored(review / args.passed)).items() if comment in present}
        named = sorted(comment for comment, verdict in passed.items() if verdict == "not_english")
        rest = sizes["near"] + sizes["rest"]
        lines += ["", f"Comments that the detectors let pass, read by the model ({args.passed}): {len(passed):,} that are in the material; "
                      f"{len(named)} called not English, {sum(verdict in ('unclear', 'unread') for verdict in passed.values())} unclear or unread."]
        most = margin(len(named), len(passed))
        if most is not None:
            lines.append(f"With none among {len(passed):,}, up to {most:.3%} of the {rest:,} comments that the detectors let pass can be of that kind: {most * rest:,.0f} comments.")
        else:
            most = upper(len(named), len(passed))
            lines += [f"That is {len(named) / len(passed):.4%}; over the {rest:,} comments that the detectors let pass, about {len(named) / len(passed) * rest:,.0f}, "
                      f"and up to {most:.4%}, {most * rest:,.0f} comments.",
                      "Called not English: " + ", ".join(named)]
    (HERE / "benchmark_scores.txt").write_text("\n".join(lines) + "\n")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
