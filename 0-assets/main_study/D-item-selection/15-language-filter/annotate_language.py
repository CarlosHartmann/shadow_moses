"""Step 15, part 3c: the page on which the author says whether a comment is in English.

One comment of the benchmark sample per screen (language_benchmark.py draws the sample;
../../shared/annotate.py is the page). The page shows neither the part of the material a comment was
drawn from nor what a detector or a language model said. Every click is saved at once in
annotation/language_labels.tsv: language (LANGUAGES) and a note, one line per comment.

With --audit the page shows the sample that tests the filter after its run (language_audit.py) in
the same way: neither the part nor the model's verdict is shown, and the labels go to
annotation/language_audit_labels.tsv.

Run: poetry run python 0-assets/main_study/D-item-selection/15-language-filter/annotate_language.py [--audit]
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import pyarrow.parquet as pq

HERE = Path(__file__).resolve().parent
MAIN = HERE.parents[1]
sys.path[:0] = [str(HERE), str(MAIN / "shared")]
import annotate  # noqa: E402
from language_benchmark import LANGUAGES  # noqa: E402
from workbooks import clean  # noqa: E402

LABELS = HERE / "annotation" / "language_labels.tsv"
AUDIT_LABELS = HERE / "annotation" / "language_audit_labels.tsv"
FIELDS = [
    {"name": "language", "title": "Language of the writer's own text",
     "options": [{"value": value, "key": str(place)} for place, value in enumerate(LANGUAGES, start=1)]},
    {"name": "note", "title": "Note", "text": True},
]


def entry(item: dict) -> dict:
    link = f"https://www.reddit.com/r/{item['subreddit']}/comments/{item['link_id'][3:]}/_/{item['id'][3:]}/"
    return {"id": item["item"], "meta": f"r/{item['subreddit']} · {item['month']}", "link": link,
            "panes": [{"title": "The comment", "text": clean(item["body"]), "role": "target"}]}


def task(items: list[dict], labels: Path = LABELS, title: str = "Step 15: is the comment in English?") -> dict:
    return {"title": title, "guide": (HERE / "guide.txt").read_text(), "fields": FIELDS, "labels": str(labels),
            "items": [entry(item) for item in items]}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--port", type=int, default=annotate.PORT + 1)
    parser.add_argument("--no-browser", action="store_true", help="do not open the page; only print its address")
    parser.add_argument("--audit", action="store_true", help="the sample that tests the filter after its run (language_audit.py)")
    args = parser.parse_args()
    if args.audit:
        chosen = task(pq.read_table(HERE / "data" / "audit" / "items.parquet").to_pylist(), AUDIT_LABELS, "Step 15: is the comment in English? (test after the run)")
    else:
        chosen = task(pq.read_table(HERE / "data" / "benchmark" / "items.parquet").to_pylist())
    annotate.serve(chosen, args.port, not args.no_browser)


if __name__ == "__main__":
    main()
