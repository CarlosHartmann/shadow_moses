"""Step 15, part 2: which comments may not be in English, by two language detectors.

Nothing is removed here. The detectors only name the comments that a language model then looks
through (review_language.py): language detectors go wrong on short and slangy comments, and the
author does not trust them to decide alone (../../decisions_taken.txt, 2026-12-01).

What a detector reads is the comment without what is not the writer's own running text (clean):
quoted lines, code, the addresses of links, the names of users and subreddits, the word "OP",
digits and symbols.

The detectors (both run on this machine, without any service):
- fastText's language identification model lid.176 in its small form, through the package
  fast-langdetect ("lite");
- lingua (lingua-language-detector), over all its languages.
A comment is nominated if what is left of it has at least one letter and the first language of at
least one of the two is not English. So the two have to agree on English for a comment to pass
unseen.

Writes data/language.parquet (gitignored): id, letters (in the cleaned text), fasttext and
fasttext_score, lingua and lingua_score (the first language of each and its confidence), nominated.
The last lines of the output give the counts; summary_language.txt keeps them.

Run: poetry run python 0-assets/main_study/D-item-selection/15-language-filter/detect_language.py (about 25 minutes)
"""

from __future__ import annotations

import argparse
import html
import re
import sys
from pathlib import Path

import duckdb
import pyarrow as pa
import pyarrow.parquet as pq

HERE = Path(__file__).resolve().parent
MAIN = HERE.parents[1]
sys.path.insert(0, str(MAIN / "shared"))
from steps import step_dir  # noqa: E402

WORK = step_dir("13") / "work"
COMMENTS = step_dir("14") / "data" / "comments_with_op.parquet"  # every comment with "OP"; nothing is sent anywhere here
BATCH = 50_000
SCHEMA = pa.schema([("id", pa.string()), ("letters", pa.int32()), ("fasttext", pa.string()), ("fasttext_score", pa.float32()),
                    ("lingua", pa.string()), ("lingua_score", pa.float32()), ("nominated", pa.bool_())])
STEPS = (
    (re.compile(r"(?m)^\s*>.*$"), " "),                       # quoted lines
    (re.compile(r"```.*?```|`[^`]*`", re.S), " "),            # code
    (re.compile(r"\[([^\]]*)\]\([^)]*\)"), r"\1"),            # links: the words stay, the address goes
    (re.compile(r"https?://\S+|www\.\S+"), " "),
    (re.compile(r"(?<![\w])/?[ur]/[\w-]+"), " "),             # names of users and subreddits
    (re.compile(r"\bOP\b"), " "),
    (re.compile(r"[^\w\s'’.,!?-]|[\d_]"), " "),               # symbols, digits
    (re.compile(r"\s+"), " "),
)


def clean(body: str | None) -> str:
    """The writer's own running text of a comment, as the detectors read it."""
    text = html.unescape(body or "")
    for pattern, replacement in STEPS:
        text = pattern.sub(replacement, text)
    return text.strip()


def letters(text: str) -> int:
    return sum(character.isalpha() for character in text)


def nominated(count: int, fasttext: str, lingua: str) -> bool:
    """Whether a comment goes to the review: it has letters, and not both detectors call it English."""
    return count > 0 and (fasttext != "en" or lingua != "en")


class Detectors:
    def __init__(self) -> None:
        import fast_langdetect
        from lingua import LanguageDetectorBuilder
        self._fasttext = fast_langdetect.detect
        self._lingua = LanguageDetectorBuilder.from_all_languages().build()

    def first(self, texts: list[str]) -> list[tuple[str, float, str, float]]:
        """Per text: fastText's first language and its score, lingua's first language and its confidence ("" and 0 for an empty text)."""
        rows = []
        confidences = self._lingua.compute_language_confidence_values_in_parallel(texts)
        for text, values in zip(texts, confidences):
            if not text:
                rows.append(("", 0.0, "", 0.0))
                continue
            found = self._fasttext(text, model="lite", k=1)[0]
            rows.append((str(found["lang"]), float(found["score"]), values[0].language.iso_code_639_1.name.lower(), float(values[0].value)))
        return rows


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--out", type=Path, default=HERE)
    args = parser.parse_args()
    detectors = Detectors()
    con = duckdb.connect()
    con.execute(f"""CREATE TABLE wanted AS SELECT id, {NUMBER} AS number FROM read_parquet('{COMMENTS}')""")
    cursor = con.execute(f"""SELECT w.id, r.body FROM wanted w JOIN read_parquet('{WORK / 'texts' / 'RC' / '*.parquet'}') r ON r.id = w.number
                             ORDER BY w.id""")
    path = args.out / "data" / "language.parquet"
    counts = {"comments": 0, "without a letter": 0, "nominated": 0, "by both": 0, "by fastText only": 0, "by lingua only": 0}
    with pq.ParquetWriter(path, SCHEMA, compression="zstd") as writer:
        while batch := cursor.fetchmany(BATCH):
            texts = [clean(body) for _, body in batch]
            rows = []
            for (comment, _), text, (fast, fast_score, lingua, lingua_score) in zip(batch, texts, detectors.first(texts)):
                count = letters(text)
                named = nominated(count, fast, lingua)
                rows.append((comment, count, fast, fast_score, lingua, lingua_score, named))
                counts["comments"] += 1
                counts["without a letter"] += count == 0
                counts["nominated"] += named
                counts["by both"] += named and fast != "en" and lingua != "en"
                counts["by fastText only"] += named and fast != "en" and lingua == "en"
                counts["by lingua only"] += named and fast == "en" and lingua != "en"
            writer.write_table(pa.Table.from_arrays([pa.array(column) for column in zip(*rows)], schema=SCHEMA))
            print(f"{counts['comments']:,} comments, {counts['nominated']:,} nominated", flush=True)
    lines = [f"{name}: {value:,}" for name, value in counts.items()]
    (args.out / "summary_language.txt").write_text("\n".join(lines) + "\n")
    print("\n".join(lines))


NUMBER = ("list_reduce(list_transform(string_split(substr(id, 4), ''), c -> CAST(strpos('0123456789abcdefghijklmnopqrstuvwxyz', c) - 1 "
          "AS BIGINT)), (acc, d) -> acc * 36 + d)")

if __name__ == "__main__":
    main()
