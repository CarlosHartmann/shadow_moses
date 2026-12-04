"""Step 15, part 5: the filter tested on fresh comments, after its run over the material.

The benchmark (language_benchmark.py) was used to agree the labels, to word the prompt and to choose
the setting of the model, so its agreement with the author is no test (notes.txt). This sample is
drawn after the run from what the filter did, and none of its comments is in the benchmark:
- removed: nominated comments that the model called not English, which are taken out;
- kept: nominated comments that the model called English or unclear, which stay;
- passed: the comments that the detectors let pass and the model, reading a sample of them
  (review_language.py ask --passed N), called not English. They are few and all are taken.
Within a part the comments are the first in the order of md5(SEED + comment id); the items are in the
order of a second hash, so that the place of a comment does not tell its part.

The author labels the sample on the page (annotate_language.py --audit), which shows neither the part
nor the model's verdict. The sample is on record in annotation/language_audit_sample.tsv; if that
file is there, `draw` takes its comments as they are and only fetches their texts.

`score` compares the author's labels (annotation/language_audit_labels.tsv) with what the filter did
and writes audit_scores.txt: of the removed, how many the author calls English; of the kept, how many
not English; both weighted to the number of comments the filter removed and kept.

Run: poetry run python 0-assets/main_study/D-item-selection/15-language-filter/language_audit.py draw NOMINATED_RUN [--passed PASSED_RUN]
     poetry run python 0-assets/main_study/D-item-selection/15-language-filter/language_audit.py score
(the runs are folders in data/review/)
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import sys
from datetime import datetime, timezone
from pathlib import Path

import duckdb
import pyarrow as pa
import pyarrow.parquet as pq

HERE = Path(__file__).resolve().parent
MAIN = HERE.parents[1]
sys.path[:0] = [str(HERE), str(MAIN / "shared")]
import openrouter  # noqa: E402
from language_benchmark import KEY as BENCHMARK_KEY, PASSED, WORK, read_key as read_benchmark  # noqa: E402
from score_language import margin, read_labels, verdicts  # noqa: E402
from workbooks import number  # noqa: E402

SEED = "language-audit-2026-12-03:"
KEY = HERE / "annotation" / "language_audit_sample.tsv"
LABELS = HERE / "annotation" / "language_audit_labels.tsv"
KEY_COLUMNS = ("item", "part", "id", "link_id", "subreddit", "month", "verdict", "of")
SIZES = {"removed": 100, "kept": 100}


def order(comment: str, prefix: str = "") -> str:
    return hashlib.md5((prefix + SEED + comment).encode()).hexdigest()


def pick(said: dict[str, str], passed: dict[str, str], known: set[str], sizes: dict[str, int] = SIZES) -> list[dict]:
    """The comments of the sample: part, id, the model's verdict, and how many comments the part has ("of").
    `said`: the verdicts on the nominated comments; `passed`: those on the comments the detectors let pass;
    `known`: comments that are left out (the benchmark)."""
    parts = {"removed": sorted((c for c, v in said.items() if v == "not_english" and c not in known), key=order),
             "kept": sorted((c for c, v in said.items() if v != "not_english" and c not in known), key=order),
             "passed": sorted((c for c, v in passed.items() if v == "not_english" and c not in known), key=order)}
    verdict = {**passed, **said}
    picked = [{"part": part, "id": comment, "verdict": verdict[comment], "of": len(comments)}
              for part, comments in parts.items() for comment in comments[:sizes.get(part, len(comments))]]
    return sorted(picked, key=lambda row: order(row["id"], "rows:"))


def read_key(path: Path) -> list[dict]:
    with path.open(newline="", encoding="utf-8") as handle:
        return [{**row, "of": int(row["of"])} for row in csv.DictReader(handle, delimiter="\t")]


def write_key(path: Path, items: list[dict]) -> None:
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle, delimiter="\t", lineterminator="\n")
        writer.writerow(KEY_COLUMNS)
        writer.writerows([item[name] for name in KEY_COLUMNS] for item in items)


def score(key: list[dict], labels: dict[str, str]) -> list[str]:
    """What the author's labels say about the filter, per part and weighted to the part."""
    lines = ["part\tcomments of the part\tin the sample\tlabelled\tnot English (author)\tEnglish (author)\tunclear (author)"]
    notes = []
    for part in ("removed", "kept", "passed"):
        rows = [item for item in key if item["part"] == part]
        if not rows:
            continue
        given = [labels[item["item"]] for item in rows if item["item"] in labels]
        foreign, english = given.count("not_english"), given.count("english")
        lines.append(f"{part}\t{rows[0]['of']:,}\t{len(rows)}\t{len(given)}\t{foreign}\t{english}\t{given.count('unclear')}")
        wrong, what = (english, "taken out wrongly (English)") if part == "removed" else (foreign, "left in wrongly (not English)")
        if part == "passed" or not given:
            continue
        most = margin(wrong, len(given))
        notes.append(f"{part}: {wrong} of {len(given)} {what}, {wrong / len(given):.1%}; over the {rows[0]['of']:,} comments of the part about {wrong / len(given) * rows[0]['of']:,.0f}"
                     + (f" (with none found, the sample allows up to {most:.1%}, {most * rows[0]['of']:,.0f} comments)" if most is not None else ""))
    return lines + [""] + notes


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest="command", required=True)
    draw = commands.add_parser("draw")
    draw.add_argument("run", nargs="?", help="the run over the nominated comments (needed when the sample is drawn)")
    draw.add_argument("--passed", help="a run over comments that the detectors let pass")
    commands.add_parser("score")
    args = parser.parse_args()
    if args.command == "score":
        key, labels = read_key(KEY), read_labels(LABELS) if LABELS.exists() else {}
        lines = [f"Written {datetime.now(timezone.utc):%Y-%m-%d %H:%M} UTC by language_audit.py score."] + score(key, labels)
        (HERE / "audit_scores.txt").write_text("\n".join(lines) + "\n")
        print("\n".join(lines))
        return
    con = duckdb.connect()
    if KEY.exists():
        items = read_key(KEY)
        print(f"{len(items)} comments of the sample on record ({KEY.name})")
    else:
        if not args.run:
            raise SystemExit("the sample is not drawn yet: name the run over the nominated comments")
        review = HERE / "data" / "review"
        known = {item["id"] for item in read_benchmark(BENCHMARK_KEY)}
        picked = pick(verdicts(openrouter.stored(review / args.run)), verdicts(openrouter.stored(review / args.passed)) if args.passed else {}, known)
        ids = ", ".join(f"'{row['id']}'" for row in picked)
        facts = {row[0]: row[1:] for row in con.execute(f"SELECT id, link_id, subreddit, month FROM read_parquet('{PASSED}') WHERE id IN ({ids})").fetchall()}
        items = [{"item": f"A{place:04d}", **row, **dict(zip(("link_id", "subreddit", "month"), facts[row["id"]]))} for place, row in enumerate(picked, start=1)]
        write_key(KEY, items)
        print(f"drawn: {len(items)} comments; " + ", ".join(f"{part} {sum(item['part'] == part for item in items)}" for part in ("removed", "kept", "passed")))
    ids = ", ".join(str(number(item["id"])) for item in items)
    bodies = dict(con.execute(f"SELECT id, body FROM read_parquet('{WORK / 'texts' / 'RC' / '*.parquet'}') WHERE id IN ({ids})").fetchall())
    (HERE / "data" / "audit").mkdir(parents=True, exist_ok=True)
    pq.write_table(pa.Table.from_pylist([{**item, "body": bodies[number(item["id"])]} for item in items]), HERE / "data" / "audit" / "items.parquet", compression="zstd")


if __name__ == "__main__":
    main()
