"""Step 18, the user names: the two questions about a user name, asked of models and measured on the author's sample.

Decided by the author on 2026-12-12 (notes.txt, "Gendered, arguable, none"): a user name is gendered (male or
female, so clearly that nearly every reader would read it so), arguable, or none. A model decides in two
questions, each with the user name and nothing else:
- `name_pass` (prompts/name_pass.txt), the first pass: "maybe" or "no". "no" is none.
- `name_strict` (prompts/name_strict.txt), for the names that the first pass flags: "male", "female" or "unclear".
  "male" and "female" are taken as they are, without the author looking; "unclear" goes to the author.

The measure is the author's sample of 1,000 user names (name_sample.py, annotate_names.py; the names that are
arguable: annotation/user_name_arguable.tsv, check/arguable_by_record.py). It is in random order and split:
    dev     the names 1 to 500, for writing and trying the prompts
    test    the names 501 to 1,000, for one measurement with the prompts and models chosen on dev
The bars, fixed by the author before the strict prompt was written (MAX_WRONG, MIN_FOUND): of the names of the
test half that the two questions take as gendered at most 2 are arguable or none for the author and none has
the other gender; the first pass flags at least 95% of the author's gendered and arguable names.

    ask --question name_pass|name_strict --half dev|test --model M [--reasoning R] --host H
        asks about every name of the half (also `name_strict`: the answers of the names that a first pass
        does not flag are simply not used) and keeps the answers in data/name_models/HALF/QUESTION/RUN/ITEM.json.
        The test half is asked only with --final.
    score --half dev|test
        every first pass with every strict run of the half, with the prompts as they are now, into
        benchmark_names_HALF.txt.

Run: poetry run python 0-assets/main_study/D-item-selection/18-op-knowledge/name_models.py score --half dev
"""

from __future__ import annotations

import argparse
import csv
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
MAIN = HERE.parents[1]
sys.path[:0] = [str(HERE), str(MAIN / "shared")]
import annotate_names  # noqa: E402
import name_sample  # noqa: E402
import op_knowledge_models as models  # noqa: E402
import openrouter  # noqa: E402

RUNS = HERE / "data" / "name_models"
ARGUABLE = HERE / "annotation" / "user_name_arguable.tsv"
HALVES = {"dev": (1, 500), "test": (501, 1000)}
QUESTIONS = {"name_pass": ("gendered", ("maybe", "no")), "name_strict": ("gendered", ("male", "female", "unclear"))}
GENDERS = ("male", "female")
MAX_WRONG, MIN_FOUND = 2, 0.95


def parser_for(question: str):
    key, values = QUESTIONS[question]

    def parse(answer: str) -> tuple[dict | None, str]:
        found = openrouter.last_object(answer) or {}
        if found.get(key) not in values:
            return None, f"no answer among {', '.join(values)}: {str(found.get(key))[:60]}"
        return {key: found[key], "why": str(found.get("word") or "")[:200]}, ""
    return parse


def labelled(labels: dict[str, str], arguable: set[str]) -> dict[str, str]:
    """The author's label per item: male, female, arguable or none. A gendered name of the list of arguable names is arguable."""
    return {item: "arguable" if value == "arguable" or (value in GENDERS and item in arguable) else value for item, value in labels.items() if value}


def gold(half: str) -> list[dict]:
    """The names of a half in the sample's order: item, name, label. Every name of the half has to be judged."""
    with ARGUABLE.open(newline="", encoding="utf-8") as handle:
        arguable = {row["item"] for row in csv.DictReader(handle, delimiter="\t")}
    with annotate_names.LABELS.open(newline="", encoding="utf-8") as handle:
        labels = labelled({row["item"]: row["username"] for row in csv.DictReader(handle, delimiter="\t")}, arguable)
    first, last = HALVES[half]
    entries = name_sample.read()[first - 1:last]
    missing = [entry["item"] for entry in entries if entry["item"] not in labels]
    if missing:
        raise SystemExit(f"{len(missing)} names of the half are not judged, the first is {missing[0]}")
    return [{"item": entry["item"], "name": entry["name"], "label": labels[entry["item"]]} for entry in entries]


def answers(records: dict[str, dict]) -> dict[str, str | None]:
    return {item: (record.get("parsed") or {}).get("gendered") for item, record in records.items()}


def taken(passed: str | None, strict: str | None) -> str:
    """What the two answers make of a user name: none, male, female, or review (the author judges it).
    A name without an answer of the first pass counts as flagged, one without an answer to the strict question goes to the author."""
    if passed == "no":
        return "none"
    return strict if strict in GENDERS else "review"


def measure(entries: list[dict], passed: dict[str, str | None], strict: dict[str, str | None]) -> dict:
    """The two bars and what the author would still have to judge, for one first pass with one strict run."""
    result = {entry["item"]: taken(passed.get(entry["item"]), strict.get(entry["item"])) for entry in entries}
    to_find = [entry for entry in entries if entry["label"] != "none"]
    flagged = [entry for entry in entries if passed.get(entry["item"]) != "no"]
    accepted = [entry for entry in entries if result[entry["item"]] in GENDERS]
    wrong = [entry for entry in accepted if entry["label"] != result[entry["item"]]]
    swapped = [entry for entry in wrong if entry["label"] in GENDERS]
    clear = [entry for entry in entries if entry["label"] in GENDERS]
    found = sum(1 for entry in to_find if passed.get(entry["item"]) != "no")
    return {"names": len(entries), "flagged": len(flagged), "to find": len(to_find), "found": found,
            "missed": [entry for entry in to_find if passed.get(entry["item"]) == "no"],
            "accepted": len(accepted), "wrong": wrong, "swapped": swapped,
            "clear": len(clear), "clear accepted": sum(1 for entry in clear if result[entry["item"]] == entry["label"]),
            "review": sum(1 for value in result.values() if value == "review"),
            "unanswered": (sum(1 for entry in entries if passed.get(entry["item"]) is None),
                           sum(1 for entry in flagged if strict.get(entry["item"]) is None)),
            "meets": bool(to_find) and found / len(to_find) >= MIN_FOUND and len(wrong) <= MAX_WRONG and not swapped}


def lines_of(pass_run: str, strict_run: str, result: dict, names: bool) -> list[str]:
    show = lambda entries, value: "; ".join(f"{entry['name']} ({entry['label']}{value(entry)})" for entry in entries) or "-"
    lines = [f"{models.setting(pass_run)}  then  {models.setting(strict_run)}",
             f"  first pass: flags {result['flagged']} of {result['names']} names ({result['flagged'] / result['names']:.0%}); "
             f"finds {result['found']} of the author's {result['to find']} gendered and arguable names ({result['found'] / max(result['to find'], 1):.1%})",
             f"  strict question: takes {result['accepted']} names as gendered, {len(result['wrong'])} of them not so for the author, {len(result['swapped'])} with the other gender; "
             f"of the author's {result['clear']} gendered names {result['clear accepted']} are taken ({result['clear accepted'] / max(result['clear'], 1):.0%})",
             f"  left to the author: {result['review']} names ({result['review'] / result['names']:.0%}); without an answer: first pass {result['unanswered'][0]}, strict {result['unanswered'][1]}",
             f"  the bars (at least {MIN_FOUND:.0%} found, at most {MAX_WRONG} wrong, none with the other gender): {'met' if result['meets'] else 'not met'}"]
    if names:
        lines += [f"  missed by the first pass: {show(result['missed'], lambda entry: '')}",
                  f"  wrongly taken as gendered: {show(result['wrong'], lambda entry: '')}"]
    return lines


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest="command", required=True)
    ask = commands.add_parser("ask")
    ask.add_argument("--question", required=True, choices=tuple(QUESTIONS))
    ask.add_argument("--half", required=True, choices=tuple(HALVES))
    ask.add_argument("--final", action="store_true", help="needed for the test half: it is measured once, with what was chosen on dev")
    ask.add_argument("--model", required=True)
    ask.add_argument("--reasoning", default="default", choices=openrouter.REASONING)
    ask.add_argument("--host", required=True, help="the one endpoint that may answer (shared/openrouter.py; `openrouter.py hosts MODEL` lists them)")
    ask.add_argument("--budget", type=float, default=1.0, help="stop when the run has cost this much (US dollars)")
    ask.add_argument("--workers", type=int, default=8)
    ask.add_argument("--max-tokens", type=int, default=2000)
    score = commands.add_parser("score")
    score.add_argument("--half", required=True, choices=tuple(HALVES))
    args = parser.parse_args()
    entries = gold(args.half)
    if args.command == "ask":
        if args.half == "test" and not args.final:
            parser.error("the test half is asked once, with what was chosen on dev: pass --final")
        system = (HERE / "prompts" / f"{args.question}.txt").read_text().strip()
        folder = RUNS / args.half / args.question / openrouter.run_name(args.model, args.reasoning, models.prompt_mark(args.question), args.host)
        sent = [{"item": entry["item"], "text": entry["name"]} for entry in entries]
        result = openrouter.ask(sent, system, parser_for(args.question), folder, args.model, args.reasoning, args.budget, args.workers, args.max_tokens, host=args.host)
        print(f"{args.half}/{args.question}/{folder.name}: {len(sent)} requests; {result['counts']}; cost of this run ${result['cost of this run']:.4f}"
              + (f"; answered by {', '.join(result['answered by'])}" if result.get("answered by") else "") + ("; stopped at the budget" if result["stopped at the budget"] else ""))
        for error in result["errors"]:
            print(error)
        return
    runs = {question: {folder.name: openrouter.stored(folder) for folder in sorted((RUNS / args.half / question).glob("*"))
                       if folder.is_dir() and folder.name.endswith(models.prompt_mark(question))} for question in QUESTIONS}
    counts = {label: sum(1 for entry in entries if entry["label"] == label) for label in (*GENDERS, "arguable", "none")}
    first, last = HALVES[args.half]
    lines = [f"The two questions about a user name on the {args.half} half of the author's sample (the names {first} to {last}; name_models.py score --half {args.half})",
             "For the author: " + ", ".join(f"{count} {label}" for label, count in counts.items()) + ".",
             f"The prompts: name_pass {models.prompt_mark('name_pass')}, name_strict {models.prompt_mark('name_strict')}. Runs with an earlier wording are not listed.", ""]
    for question, of_question in runs.items():
        lines += [f"{question}/{run}: {models.usage_line(records, run)}" for run, records in of_question.items()]
    for pass_run, pass_records in runs["name_pass"].items():
        for strict_run, strict_records in runs["name_strict"].items():
            lines += ["", *lines_of(pass_run, strict_run, measure(entries, answers(pass_records), answers(strict_records)), names=True)]
    path = HERE / f"benchmark_names_{args.half}.txt"
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
