"""Step 14, part 3: the second stage of the screen. OpenAI's moderation endpoint reads the candidates.

The candidates are the discussions that the first stage named and did not drop (local_screen.py):
sexual or abuse words near a sign of a minor. Each is sent to OpenAI's moderation endpoint (model
MODEL), a free service made for telling what content is, in pieces of CHUNK characters. A
discussion is dropped if the endpoint puts any of its pieces in the category "sexual/minors". The
other categories (sexual, violence, hate, ...) are recorded and decide nothing: such content stays
in the material.

The discussions are asked in the order of md5(SEED + discussion id), so a run that is stopped has
asked a random part of the candidates. An answer that is there is not asked for again. A candidate
without an answer counts as not cleared: screened_comments.py keeps its comments out until it has
one.

Writes data/moderation/ID.json (gitignored), one file per discussion: the number of pieces, the
categories the endpoint named, the highest score for "sexual/minors" and for "sexual", and whether
"sexual/minors" was named. summary_moderation.txt has the counts.

Needs the environment variable OPENAI_API_KEY.
Run: poetry run python 0-assets/main_study/D-item-selection/14-moderation-filter/moderation.py [--limit N] [--workers 8]
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import duckdb

HERE = Path(__file__).resolve().parent
MAIN = HERE.parents[1]
sys.path.insert(0, str(MAIN / "shared"))
from steps import step_dir  # noqa: E402

WORK = step_dir("13") / "work"
MODEL = "omni-moderation-latest"
SEED = "moderation-2026-12-02:"
CHUNK = 8_000
BATCH = 2_000  # discussions whose texts are read at a time


def pieces(text: str, size: int = CHUNK) -> list[str]:
    return [text[start:start + size] for start in range(0, len(text), size)] or [""]


def record(results: list[dict]) -> dict:
    """What is kept of the endpoint's answers to the pieces of one discussion (each: {"categories": {...}, "category_scores": {...}})."""
    # the endpoint's own names of the categories ("sexual/minors", "self-harm"); the same with "_" are left aside
    named = sorted({name for result in results for name, on in result["categories"].items() if on and "_" not in name})
    score = lambda name: max(result["category_scores"].get(name) or 0.0 for result in results)  # noqa: E731
    return {"pieces": len(results), "categories": named, "sexual_minors": round(score("sexual/minors"), 4), "sexual": round(score("sexual"), 4),
            "dropped": any(result["categories"].get("sexual/minors") for result in results)}


def stored(folder: Path) -> dict[str, dict]:
    return {path.stem: json.loads(path.read_text()) for path in folder.glob("*.json")}


def summary(candidates: int, records: dict[str, dict]) -> list[str]:
    answered = [r for r in records.values() if "error" not in r]
    lines = [f"candidates: {candidates:,}", f"asked and answered: {len(answered):,}", f"not yet answered: {candidates - len(answered):,}",
             f"dropped (sexual/minors named): {sum(r['dropped'] for r in answered):,}", "", "categories named, in discussions"]
    counts: dict[str, int] = {}
    for r in answered:
        for name in r["categories"]:
            counts[name] = counts.get(name, 0) + 1
    return lines + [f"{name}\t{count:,}" for name, count in sorted(counts.items(), key=lambda pair: (-pair[1], pair[0]))]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--limit", type=int, help="ask at most this many discussions in this run")
    parser.add_argument("--workers", type=int, default=8)
    parser.add_argument("--out", type=Path, default=HERE)
    args = parser.parse_args()
    folder = args.out / "data" / "moderation"
    folder.mkdir(parents=True, exist_ok=True)
    con = duckdb.connect()
    ids = [row[0] for row in con.execute(
        f"SELECT discussion_id FROM read_parquet('{args.out / 'data' / 'screen.parquet'}') WHERE candidate ORDER BY md5('{SEED}' || discussion_id)").fetchall()]
    done = {path.stem for path in folder.glob("*.json") if "error" not in json.loads(path.read_text())}
    todo = [discussion for discussion in ids if discussion not in done][:args.limit]
    if todo:
        from openai import OpenAI
        if not os.environ.get("OPENAI_API_KEY"):
            raise SystemExit("Set OPENAI_API_KEY to an OpenAI key")
        client = OpenAI(api_key=os.environ["OPENAI_API_KEY"], max_retries=5, timeout=120)

        def ask(pair: tuple[str, str]) -> None:
            discussion, text = pair
            try:
                response = client.moderations.create(model=MODEL, input=pieces(text))
                result = record([r.model_dump(by_alias=True) for r in response.results])
            except Exception as error:  # noqa: BLE001 (kept as an error; asked again on the next run)
                result = {"error": f"{type(error).__name__}: {str(error)[:200]}"}
            (folder / f"{discussion}.json").write_text(json.dumps(result))

        for start in range(0, len(todo), BATCH):
            part = todo[start:start + BATCH]
            texts = con.execute(f"SELECT discussion_id, text FROM read_parquet('{WORK / 'discussions' / 'part-*.parquet'}') "
                                f"WHERE discussion_id IN ({', '.join(repr(d) for d in part)})").fetchall()
            with ThreadPoolExecutor(args.workers) as pool:
                list(pool.map(ask, texts))
            print(f"{min(start + BATCH, len(todo)):,} of {len(todo):,} asked in this run", flush=True)
    records = stored(folder)
    errors = sorted({r["error"][:120] for r in records.values() if "error" in r})[:3]
    lines = summary(len(ids), {d: r for d, r in records.items() if d in set(ids)})
    (args.out / "summary_moderation.txt").write_text("\n".join(lines) + "\n")
    print("\n".join(lines))
    for error in errors:
        print("error:", error)


if __name__ == "__main__":
    main()
