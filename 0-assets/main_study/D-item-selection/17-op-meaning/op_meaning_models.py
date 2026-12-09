"""Step 17b on the benchmark: language models decide what "OP" means, with the discussion, and are scored against the author.

The step is split (notes.txt, "The design"): 17a drops, by the word rules of op_sense.py and from the
comment alone, the comments in which no "OP" can be the original poster; 17b decides the meaning of
every "OP" of the comments that are left, with the discussion. This script runs 17b on the comments
of the benchmark sample that the author has labelled (benchmark_labels.py) and that are still target
comments (../15-language-filter/data/target_comments.parquet: passed the screen of step 14, in
English, not written as a moderator), and says how close each model comes to the author's labels.

`ask`: one request per comment. The system message is prompts/meaning.txt; the user message is the
discussion as step 13 rendered it, the number of the comment to judge, and that comment once more
with its tokens written as [[OP1]], [[OP2]], ... Only comments that 17a lets through are sent. The
answers are kept in data/models/RUN/ITEM.json (gitignored), one file per comment; RUN names the
model, its reasoning and the wording of the prompt, so answers to one wording are never taken up
under another. Needs the environment variable OPENROUTER_SHADOWMOSES_KEY; costs money (--budget).
With `--via claude-code` the model is a Claude model asked through the Claude Code command line
(../../shared/claude_code.py), on the account that is logged in there: the requests count towards
the limits of the author's subscription and are not paid per token. --model is then a Claude
model (claude-sonnet-5-5), --reasoning its effort, and --budget what the requests would have cost
at list prices. `--reserve` asks about the comments of the sample that the author has not
labelled, the reserve for a test of the model that is chosen (they are not scored: there are no
labels), into a folder of its own (RUN__reserve).

`score`: for each run, against the author's labels
- how many tokens get the author's meaning (among the comments that were sent);
- for the two stages together, what happens to the comments: of those with a token that means the
  poster, how many are dropped wrongly (by the rules, or because the model finds no poster token),
  and how many get another first poster token than the author's (the anaphora are counted from
  that token on); of those without one, how many are kept wrongly;
- what a comment costs and how many tokens it takes. For a run through Claude Code the price is
  what the requests would have cost at list prices; nothing was paid per token.
An answer that cannot be read, or that has another number of meanings than the comment has tokens,
counts as "no poster token" and is named.
Writes benchmark_models.txt.

Run: poetry run python 0-assets/main_study/D-item-selection/17-op-meaning/op_meaning_models.py ask --model MODEL [--reasoning low] [--via claude-code] [--reserve]
     poetry run python 0-assets/main_study/D-item-selection/17-op-meaning/op_meaning_models.py score
"""

from __future__ import annotations

import argparse
import hashlib
import html
import sys
from datetime import datetime, timezone
from pathlib import Path

import duckdb
import pyarrow.parquet as pq

HERE = Path(__file__).resolve().parent
MAIN = HERE.parents[1]
sys.path[:0] = [str(HERE), str(MAIN / "shared")]
import claude_code  # noqa: E402
import openrouter  # noqa: E402
from benchmark_labels import read as read_labels  # noqa: E402
from op_sense import OP, senses  # noqa: E402
from steps import step_dir  # noqa: E402

TARGETS = step_dir("15") / "data" / "target_comments.parquet"
MEANINGS = ("poster", "post", "other_person", "overpowered", "other", "unclear")
RUNS = HERE / "data" / "models"


def marked(body: str) -> str:
    """The comment with its tokens written as [[OP1]], [[OP2]], ..."""
    text, last, place = "", 0, 0
    for place, match in enumerate(OP.finditer(body), start=1):
        text += body[last:match.start()] + f"[[OP{place}]]"
        last = match.end()
    return text + body[last:]


def passes_rules(body: str) -> bool:
    """17a: a comment goes on if the word rules leave at least one "OP" that can be the original poster."""
    return "poster" in senses(body)


def request_text(item: dict) -> str:
    body = html.unescape(item["body"])
    count = len(OP.findall(body))
    return (f"{item['text']}\n\n=====\nThe comment to judge is comment [{item['number']}] of this discussion. Here it is once more, "
            f"with its {count} token{'s' if count != 1 else ''} marked:\n\n{marked(body)}")


def parse(answer: str) -> tuple[dict | None, str]:
    found = openrouter.last_object(answer)
    meanings = (found or {}).get("meanings")
    if not isinstance(meanings, list) or not meanings or any(meaning not in MEANINGS for meaning in meanings):
        return None, f"no list of meanings: {str(meanings)[:80]}"
    return {"meanings": meanings}, ""


def prompt_mark(system: str) -> str:
    return "prompt-" + hashlib.md5(system.encode()).hexdigest()[:8]


def benchmark(items: list[dict], labels: dict[str, dict], targets: set[str]) -> list[dict]:
    """The labelled comments that are still target comments: the item, the author's meanings, and whether 17a lets it through."""
    usable = []
    for item in items:
        entry = labels.get(item["item"])
        if entry and all(entry["meanings"]) and not entry["not_english"] and item["id"] in targets:
            usable.append({**item, "gold": entry["meanings"], "sent": passes_rules(html.unescape(item["body"]))})
    return usable


def reserve(items: list[dict], labels: dict[str, dict], targets: set[str]) -> list[dict]:
    """The comments of the sample without a label that are target comments, and whether 17a lets them through."""
    return [{**item, "sent": passes_rules(html.unescape(item["body"]))} for item in items
            if not any((labels.get(item["item"]) or {}).get("meanings") or []) and item["id"] in targets]


def first_poster(meanings: list[str] | None) -> int:
    """The number (from 1) of the first token that means the poster; 0 if there is none."""
    return meanings.index("poster") + 1 if meanings and "poster" in meanings else 0


def score(usable: list[dict], records: dict[str, dict]) -> dict:
    """The figures of one run (see the description)."""
    result = {"sent": 0, "answered": 0, "unusable": [], "tokens": 0, "tokens same": 0, "poster comments": 0, "dropped wrongly": [],
              "other first token": [], "other comments": 0, "kept wrongly": [], "dropped by the rules": 0, "differences": {},
              "other_person tokens": 0, "other_person found": 0}
    for item in usable:
        gold, name = item["gold"], item["item"]
        said = None
        if item["sent"]:
            result["sent"] += 1
            record = records.get(name)
            said = ((record or {}).get("parsed") or {}).get("meanings")
            if record is not None:
                result["answered"] += 1
            if said is not None and len(said) != len(gold):
                said = None
            if said is None:
                result["unusable"].append(name)
            else:
                for mine, theirs in zip(gold, said):
                    result["tokens"] += 1
                    result["tokens same"] += mine == theirs
                    if mine != theirs:
                        result["differences"][f"{mine} -> {theirs}"] = result["differences"].get(f"{mine} -> {theirs}", 0) + 1
                    result["other_person tokens"] += mine == "other_person"
                    result["other_person found"] += mine == theirs == "other_person"
        else:
            result["dropped by the rules"] += 1
        wanted, got = first_poster(gold), first_poster(said)
        if wanted:
            result["poster comments"] += 1
            if not got:
                result["dropped wrongly"].append(name)
            elif got != wanted:
                result["other first token"].append(name)
        else:
            result["other comments"] += 1
            if got:
                result["kept wrongly"].append(name)
    return result


def usage(records: dict[str, dict]) -> dict:
    rows = [record for record in records.values() if record.get("prompt_tokens")]
    count = max(len(rows), 1)
    return {"prompt tokens": sum(row["prompt_tokens"] for row in rows) / count, "answer tokens": sum(row.get("completion_tokens") or 0 for row in rows) / count,
            "reasoning tokens": sum(row.get("reasoning_tokens") or 0 for row in rows) / count,
            "dollars per 1,000": 1000 * sum(row.get("cost") or 0 for row in rows) / count, "seconds": sum(row.get("seconds") or 0 for row in rows) / count}


def lines_of(run: str, result: dict, used: dict) -> list[str]:
    differences = ", ".join(f"{name} {count}" for name, count in sorted(result["differences"].items(), key=lambda pair: -pair[1]))
    return [f"{run}",
            f"  sent {result['sent']}, answered {result['answered']}; answers that cannot be used: {', '.join(result['unusable']) or 'none'}",
            f"  tokens with the author's meaning: {result['tokens same']} of {result['tokens']} ({result['tokens same'] / max(result['tokens'], 1):.1%})",
            f"  comments with a poster token: {result['poster comments']}; dropped wrongly {len(result['dropped wrongly'])} ({', '.join(result['dropped wrongly']) or '-'}); "
            f"another first poster token {len(result['other first token'])} ({', '.join(result['other first token']) or '-'})",
            f"  comments without one: {result['other comments']} ({result['dropped by the rules']} dropped by the rules); kept wrongly {len(result['kept wrongly'])} ({', '.join(result['kept wrongly']) or '-'})",
            f"  the author's other_person tokens found: {result['other_person found']} of {result['other_person tokens']}",
            f"  differences (author -> model): {differences or 'none'}",
            f"  per comment: {used['prompt tokens']:,.0f} tokens read, {used['answer tokens']:,.0f} written ({used['reasoning tokens']:,.0f} of them reasoning), "
            f"{used['seconds']:.1f} seconds; {used['dollars per 1,000']:.2f} US dollars per 1,000 comments"
            + (" at list prices (asked through Claude Code on the subscription; nothing was paid per token)" if run.startswith("claude-code_") else ""), ""]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest="command", required=True)
    ask = commands.add_parser("ask")
    ask.add_argument("--model", required=True)
    ask.add_argument("--reasoning", default="default", help=f"through OpenRouter one of {', '.join(openrouter.REASONING)}; through Claude Code the effort, one of {', '.join(claude_code.EFFORTS)}")
    ask.add_argument("--via", default="openrouter", choices=("openrouter", "claude-code"))
    ask.add_argument("--reserve", action="store_true", help="ask about the comments of the sample that have no label")
    ask.add_argument("--budget", type=float, default=1.0, help="stop when the run has cost this much (US dollars; through Claude Code: at list prices)")
    ask.add_argument("--workers", type=int, default=8)
    ask.add_argument("--max-tokens", type=int, default=2000)
    ask.add_argument("--host", default="", help="through OpenRouter: the one endpoint that may answer (shared/openrouter.py; `openrouter.py hosts MODEL` lists them)")
    commands.add_parser("score")
    args = parser.parse_args()
    items = pq.read_table(HERE / "data" / "benchmark" / "items.parquet").to_pylist()
    targets = {row[0] for row in duckdb.connect().execute(f"SELECT id FROM read_parquet('{TARGETS}')").fetchall()}
    usable = benchmark(items, read_labels(), targets)
    if args.command == "ask":
        system = (HERE / "prompts" / "meaning.txt").read_text().strip()
        asked = reserve(items, read_labels(), targets) if args.reserve else usable
        suffix = prompt_mark(system) + ("__reserve" if args.reserve else "")
        sent = [{"item": item["item"], "text": request_text(item)} for item in asked if item["sent"]]
        if args.via == "claude-code":
            if args.reasoning not in claude_code.EFFORTS:
                parser.error(f"--reasoning must be one of {', '.join(claude_code.EFFORTS)} with --via claude-code")
            if args.host:
                parser.error("--host is for requests through OpenRouter")
            folder = RUNS / claude_code.run_name(args.model, args.reasoning, suffix)
            result = claude_code.ask(sent, system, parse, folder, args.model, args.reasoning, args.budget, args.workers)
        else:
            if args.reasoning not in openrouter.REASONING:
                parser.error(f"--reasoning must be one of {', '.join(openrouter.REASONING)}")
            folder = RUNS / openrouter.run_name(args.model, args.reasoning, suffix, args.host)
            result = openrouter.ask(sent, system, parse, folder, args.model, args.reasoning, args.budget, args.workers, args.max_tokens, host=args.host)
        print(f"{folder.name}: {len(asked)} {'comments of the reserve' if args.reserve else 'usable comments'}, {len(sent)} sent; {result['counts']}; "
              f"cost of this run ${result['cost of this run']:.4f}"
              + (f" at list prices, {result['tokens of this run']:,} tokens" if args.via == "claude-code" else "")
              + (f"; answered by {', '.join(result['answered by'])}" if result.get("answered by") else "")
              + ("; stopped at the budget" if result["stopped at the budget"] else ""))
        for error in result["errors"]:
            print(error)
        return
    lines = [f"Written {datetime.now(timezone.utc):%Y-%m-%d %H:%M} UTC by op_meaning_models.py score.",
             f"Benchmark: {len(usable)} labelled comments that are target comments, {sum(len(item['gold']) for item in usable)} tokens; "
             f"{sum(item['sent'] for item in usable)} go on from 17a (the word rules), {sum(not item['sent'] for item in usable)} are dropped there.", ""]
    for folder in sorted(path for path in RUNS.glob("*") if path.is_dir() and not path.name.endswith("__reserve")):
        records = openrouter.stored(folder)
        lines += lines_of(folder.name, score(usable, records), usage(records))
    (HERE / "benchmark_models.txt").write_text("\n".join(lines) + "\n")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
