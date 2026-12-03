"""Step 15, part 3b: a language model looks through comments and says whether they are in English.

The detectors (detect_language.py) only name comments; this is what decides. The model gets one
comment per request, with prompts/language.txt as the system message, and answers with a verdict:
english, not_english or unclear. Only the comment is sent, not its discussion.

Two uses:
- `ask --benchmark`: the comments of the author's benchmark sample (data/benchmark/items.parquet,
  language_benchmark.py), all four parts of it, so that the model can be measured against the
  author's labels, also on comments that the detectors let pass. A few cents.
- `ask --nominated`: every nominated comment of data/language.parquet. This is the run over the
  material. It costs money in proportion to the number of nominated comments and needs the
  author's word; --budget stops it.
- `ask --passed N`: the first N comments that the detectors let pass (not nominated, with letters),
  in the order of md5(PASSED_SEED + comment id). This looks for what the detectors miss, which the
  benchmark sample is too small to show: its part "rest" has 50 of more than three million comments.
`list RUN` then writes data/not_english.parquet from a run over the nominated comments: the ids of
the comments with the verdict not_english. target_comments.py drops them. A comment whose verdict
is unclear, or whose answer could not be read, stays.

The answers are kept in data/review/RUN/ID.json (gitignored), one file per comment. The name of a
run says the model, its reasoning, what was looked through, and which wording of the prompt was
used (prompt_mark): a run stores its answers and takes them up again, so answers to one wording
must not be mixed with answers to another. Runs made before 2026-12-03 have no such mark; they
used the prompt as it was before the rule for comments in two languages.
Needs the environment variable OPENROUTER_SHADOWMOSES_KEY.
Run: poetry run python 0-assets/main_study/D-item-selection/15-language-filter/review_language.py ask --benchmark --model MODEL
"""

from __future__ import annotations

import argparse
import hashlib
import html
import sys
from pathlib import Path

import duckdb
import pyarrow as pa
import pyarrow.parquet as pq

HERE = Path(__file__).resolve().parent
MAIN = HERE.parents[1]
sys.path.insert(0, str(MAIN / "shared"))
import openrouter  # noqa: E402
from steps import step_dir  # noqa: E402

WORK = step_dir("13") / "work"
PASSED = step_dir("14") / "data" / "comments.parquet"
VERDICTS = ("english", "not_english", "unclear")
PASSED_SEED = "language-passed-2026-12-01:"
CUT = 6_000  # characters of a comment that are sent; the language of a comment shows long before


def parse(answer: str) -> tuple[dict | None, str]:
    """What an answer says: {"verdict", "language"}, or None with the reason if it cannot be read."""
    found = openrouter.last_object(answer)
    if not found or found.get("verdict") not in VERDICTS:
        return None, "no object with a verdict" if not found else f"verdict {found.get('verdict')!r}"
    return {"verdict": found["verdict"], "language": str(found.get("language") or "")}, ""


def prompt_mark(system: str) -> str:
    """A short mark of the wording of the prompt, for the name of a run."""
    return "prompt-" + hashlib.md5(system.encode()).hexdigest()[:8]


def request_text(body: str | None) -> str:
    return html.unescape(body or "")[:CUT]


def not_english(records: dict[str, dict]) -> list[str]:
    """The comments of a run that are dropped: those with the verdict not_english."""
    return sorted(item for item, record in records.items() if (record.get("parsed") or {}).get("verdict") == "not_english")


def material_items(con: duckdb.DuckDBPyConnection, language: Path, texts: str, passed: int = 0) -> list[dict]:
    """The nominated comments, or (passed > 0) the first `passed` comments with letters that were not nominated."""
    screened = f"id IN (SELECT id FROM read_parquet('{PASSED}'))"  # only comments that passed the screen of step 14 are sent to a model
    which = (f"SELECT id FROM read_parquet('{language}') WHERE NOT nominated AND letters > 0 AND {screened} ORDER BY md5('{PASSED_SEED}' || id) LIMIT {passed}"
             if passed else f"SELECT id FROM read_parquet('{language}') WHERE nominated AND {screened}")
    rows = con.execute(f"""SELECT l.id, r.body FROM ({which}) l
        JOIN read_parquet('{texts}') r ON r.id = {NUMBER.format('l.id')} ORDER BY l.id""").fetchall()
    return [{"item": comment, "text": request_text(body)} for comment, body in rows]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest="command", required=True)
    ask = commands.add_parser("ask")
    which = ask.add_mutually_exclusive_group(required=True)
    which.add_argument("--benchmark", action="store_true", help="the comments of the benchmark sample")
    which.add_argument("--nominated", action="store_true", help="every nominated comment of the material (needs the author's word)")
    which.add_argument("--passed", type=int, default=0, metavar="N", help="the first N comments that the detectors let pass")
    ask.add_argument("--model", required=True)
    ask.add_argument("--reasoning", default="default", choices=openrouter.REASONING)
    ask.add_argument("--budget", type=float, default=1.0, help="stop when the run has cost this much (US dollars)")
    ask.add_argument("--workers", type=int, default=8)
    ask.add_argument("--max-tokens", type=int, default=600)
    lister = commands.add_parser("list")
    lister.add_argument("run", help="the name of a run over the nominated comments (a folder in data/review/)")
    args = parser.parse_args()
    review = HERE / "data" / "review"
    if args.command == "list":
        records = openrouter.stored(review / args.run)
        dropped = not_english(records)
        unread = sum(record.get("parsed") is None for record in records.values())
        pq.write_table(pa.table({"id": dropped}), HERE / "data" / "not_english.parquet", compression="zstd")
        print(f"{args.run}: {len(records):,} comments looked through, {len(dropped):,} not in English and listed, {unread:,} answers unread (these comments stay)")
        return
    if args.benchmark:
        items = [{"item": item["id"], "text": request_text(item["body"])}
                 for item in pq.read_table(HERE / "data" / "benchmark" / "items.parquet", columns=["id", "body"]).to_pylist()]
        suffix = "benchmark"
    else:
        items = material_items(duckdb.connect(), HERE / "data" / "language.parquet", str(WORK / "texts" / "RC" / "*.parquet"), args.passed)
        suffix = f"passed-{args.passed}" if args.passed else "nominated"
    system = (HERE / "prompts" / "language.txt").read_text().strip()
    folder = review / openrouter.run_name(args.model, args.reasoning, f"{suffix}__{prompt_mark(system)}")
    result = openrouter.ask(items, system, parse, folder, args.model, args.reasoning, args.budget, args.workers, args.max_tokens)
    records = openrouter.stored(folder)
    verdicts: dict[str, int] = {}
    for record in records.values():
        verdict = (record.get("parsed") or {}).get("verdict", "unread")
        verdicts[verdict] = verdicts.get(verdict, 0) + 1
    print(f"{folder.name}: {result['counts']}; stored {len(records)}: {verdicts}; cost of this run ${result['cost of this run']:.4f}, "
          f"of all stored answers ${sum(record.get('cost') or 0 for record in records.values()):.4f}"
          + ("; stopped at the budget" if result["stopped at the budget"] else ""))
    for error in result["errors"]:
        print(error)


NUMBER = ("list_reduce(list_transform(string_split(substr({}, 4), ''), c -> CAST(strpos('0123456789abcdefghijklmnopqrstuvwxyz', c) - 1 "
          "AS BIGINT)), (acc, d) -> acc * 36 + d)")

if __name__ == "__main__":
    main()
