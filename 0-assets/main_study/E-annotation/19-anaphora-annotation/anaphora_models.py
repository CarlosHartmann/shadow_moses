"""Step 19: the questions about the anaphora for the original poster, asked of models and measured on the author's benchmark.

The benchmark is the author's labels of 215 comments (annotate_anaphora.py, annotation/anaphora_labels.tsv):
which of the numbered words of a comment refer to the original poster, and which other expressions do. It is
in random order and split (decided by the author on 2026-12-12, notes.txt):
    dev     the comments 1 to 107 of the page, for writing and trying the prompts
    test    the comments 108 to 215, for one measurement with what was chosen on dev

The questions, each with what the author saw on the page (the post, what the comment answers, the writer's
other comments, the comment with its numbered words):
- `words` (prompts/words.txt): all numbered words of a comment in one call; the answer is the numbers that count.
- `word` (prompts/word.txt): one numbered word per call, yes or no. The same rules (prompts/rules.txt).
  The two are two forms of the same decision; which of them is used is chosen on dev (more comments exactly as
  the author has them; `words` if they are level).
- `other` (prompts/other.txt): the other expressions for the original poster, one call per comment.
No question has an answer for "not clear": what is not clear does not count (the guide's rule).

The bars for the test half, fixed by the author before any run (MIN_EXACT, MAX_THEY): at least 90% of its
comments get exactly the author's numbered words, and of its numbered forms of "they" at most 3 are decided
otherwise than by the author. The other expressions are reported without a bar. A comment without numbered
words is exact for every run, so the score also says whether 90% of the comments with numbered words are exact
(MIN_EXACT_WITH_WORDS; added by Claude before the test half was asked).

    ask --question words|word|other --half dev|test --model M [--reasoning R] --host H   (test only with --final)
    score --half dev|test        every run of the half with the prompts as they are now, into benchmark_anaphora_HALF.txt

Run: poetry run python 0-assets/main_study/E-annotation/19-anaphora-annotation/anaphora_models.py score --half dev
"""

from __future__ import annotations

import argparse
import hashlib
import html
import re
import sys
from collections import Counter
from pathlib import Path

import duckdb
import pyarrow.parquet as pq

HERE = Path(__file__).resolve().parent
MAIN = HERE.parents[1]
sys.path[:0] = [str(HERE), str(MAIN / "shared")]
import annotate  # noqa: E402
import annotate_anaphora as page  # noqa: E402
import openrouter  # noqa: E402
from anaphora_benchmark import numbered, places  # noqa: E402

RUNS = HERE / "data" / "anaphora_models"
HALVES = {"dev": (1, 107), "test": (108, 215)}
QUESTIONS = ("words", "word", "other")
KINDS = ("he", "she", "they", "double", "OP", "user name")
MIN_EXACT, MAX_THEY = 0.90, 3
MIN_EXACT_WITH_WORDS = 0.90   # a stricter reading of the first bar, added by Claude before the test half was asked: of the comments with numbered words


def system(question: str) -> str:
    return (HERE / "prompts" / f"{question}.txt").read_text().strip().replace("{rules}", (HERE / "prompts" / "rules.txt").read_text().strip())


def prompt_mark(question: str) -> str:
    """What the name of a run says about the wording of its prompt: the start of the MD5 of the whole instruction as it is now."""
    return "prompt-" + hashlib.md5(system(question).encode()).hexdigest()[:8]


def kind(word: str) -> str:
    """The kind of a numbered word."""
    low = word.lower().replace("’", "'")
    if re.fullmatch(r"op(?:'s)?", low):
        return "OP"
    if re.match(r"/?u/", low):
        return "user name"
    if re.search(r"\bor\b|/|\(s\)", low):
        return "double"
    for name, forms in (("they", ("they", "them", "their")), ("she", ("she", "her")), ("he", ("he", "him", "his"))):
        if re.match(rf"(?:{'|'.join(forms)})(?:s|self|selves)?(?:'\w+)?$", low):
            return name
    return "user name"


def numbers(value: str) -> list[int]:
    """The numbers of a label ("1, 3, 4"; "0" for none) in rising order."""
    return sorted(int(part) for part in value.replace(",", " ").split() if int(part))


def text_of(item: dict, token: int) -> tuple[str, list[str]]:
    """What a model reads about a comment, and the comment's numbered words."""
    body, post = html.unescape(item["body"]), page.post_part(item["text"])
    line, name = page.author_of(post)
    marked, words = numbered(body, name, token)
    pale = page.quoted(body, places(body, name, token)[1])
    return "\n".join([
        f"r/{item['subreddit']}, {item['month']}; the post is by {line or 'unknown'}", "",
        "--- THE POST", page.clean(post), "", "--- WHAT THE COMMENT ANSWERS", page.clean(item["parent"]), "",
        "--- OTHER COMMENTS OF THE COMMENT'S WRITER IN THE DISCUSSION", page.clean(page.other_comments(item["text"], item["number"])), "",
        "--- THE COMMENT" + (f" (in a quoted line: the words {', '.join(map(str, pale))})" if pale else ""), marked]), words


def entries(half: str) -> list[dict]:
    """The comments of a half in the page's order: item, the text a model reads, the numbered words, and the author's label."""
    first = page.benchmark_labels.passing(page.benchmark_labels.read())
    screened = {row[0] for row in duckdb.connect().execute(f"SELECT id FROM read_parquet('{page.PASSED}')").fetchall()}
    items = [item for item in pq.read_table(page.step_dir("17") / "data" / "benchmark" / "items.parquet").to_pylist()
             if item["item"] in first and item["id"] in screened]
    labels = annotate.read_labels(page.LABELS, page.FIELDS)
    low, high = HALVES[half]
    found = []
    for item in items[low - 1:high]:
        label = labels.get(item["item"]) or {}
        if not label.get("anaphora"):
            raise SystemExit(f"{item['item']} has no label of the author")
        text, words = text_of(item, first[item["item"]])
        found.append({"item": item["item"], "text": text, "words": words, "anaphora": numbers(label["anaphora"]),
                      "other": [part.strip() for part in label["other"].split(",") if part.strip()]})
    return found


def requests(question: str, of_half: list[dict]) -> list[dict]:
    """What is sent: `other` for every comment, `words` for every comment with numbered words, `word` for every numbered word."""
    if question == "other":
        return [{"item": entry["item"], "text": entry["text"]} for entry in of_half]
    if question == "words":
        return [{"item": entry["item"], "text": entry["text"]} for entry in of_half if entry["words"]]
    return [{"item": f"{entry['item']}_{number}", "text": f"{entry['text']}\n\n--- THE NUMBERED WORD IN QUESTION\n[{number}:{word}]"}
            for entry in of_half for number, word in enumerate(entry["words"], start=1)]


def parser_for(question: str):
    def parse(answer: str) -> tuple[dict | None, str]:
        found = openrouter.last_object(answer) or {}
        if question == "word":
            return ({"refers": found["refers"]}, "") if found.get("refers") in ("yes", "no") else (None, f"no yes or no: {str(found.get('refers'))[:60]}")
        key = "anaphora" if question == "words" else "other"
        value = found.get(key)
        if not isinstance(value, list) or not all(isinstance(part, int if question == "words" else str) and not isinstance(part, bool) for part in value):
            return None, f"no list for {key}: {str(value)[:60]}"
        return {key: sorted(set(value)) if question == "words" else [part.strip() for part in value if part.strip()]}, ""
    return parse


def chosen(question: str, entry: dict, records: dict[str, dict]) -> list[int] | None:
    """The numbers that a run takes as anaphora in a comment; None if an answer is missing or names a number that is not there."""
    if not entry["words"]:
        return []
    if question == "words":
        answer = (records.get(entry["item"], {}).get("parsed") or {}).get("anaphora")
        return answer if answer is not None and all(1 <= number <= len(entry["words"]) for number in answer) else None
    answers = [(records.get(f"{entry['item']}_{number}", {}).get("parsed") or {}).get("refers") for number in range(1, len(entry["words"]) + 1)]
    return None if None in answers else [number for number, answer in enumerate(answers, start=1) if answer == "yes"]


def measure(of_half: list[dict], taken: dict[str, list[int] | None]) -> dict:
    """A run's numbered words against the author's. A comment without an answer is not exact, and its words count as decided otherwise."""
    result = {"comments": len(of_half), "exact": 0, "with words": 0, "exact with words": 0, "unanswered": 0, "words": 0, "same": 0,
              "kinds": {name: Counter() for name in KINDS}, "by size": {}, "differ": []}
    for entry in of_half:
        mine, theirs = set(entry["anaphora"]), taken[entry["item"]]
        exact = theirs is not None and set(theirs) == mine
        result["exact"] += exact
        if not entry["words"]:
            continue
        result["with words"] += 1
        result["exact with words"] += exact
        result["unanswered"] += theirs is None
        size = "1 or 2" if len(entry["words"]) <= 2 else "3 to 5" if len(entry["words"]) <= 5 else "6 and more"
        bucket = result["by size"].setdefault(size, [0, 0])
        bucket[0] += exact
        bucket[1] += 1
        if not exact:
            result["differ"].append(entry["item"])
        for number, word in enumerate(entry["words"], start=1):
            counts, gold, model = result["kinds"][kind(word)], number in mine, theirs is not None and number in theirs
            same = theirs is not None and gold == model
            result["words"] += 1
            result["same"] += same
            counts["words"] += 1
            counts["otherwise"] += not same
            counts["author"] += gold
            counts["model"] += model
            counts["both"] += gold and model
    result["meets"] = result["exact"] / max(result["comments"], 1) >= MIN_EXACT and result["kinds"]["they"]["otherwise"] <= MAX_THEY
    result["meets stricter"] = result["exact with words"] / max(result["with words"], 1) >= MIN_EXACT_WITH_WORDS and result["kinds"]["they"]["otherwise"] <= MAX_THEY
    return result


def measure_other(of_half: list[dict], records: dict[str, dict]) -> dict:
    """A run's other expressions against the author's, compared in small letters."""
    low = lambda parts: sorted(part.lower() for part in parts)  # noqa: E731
    result = {"comments": len(of_half), "exact": 0, "unanswered": 0, "author": 0, "found": 0, "more": 0, "rows": []}
    for entry in of_half:
        answer = (records.get(entry["item"], {}).get("parsed") or {}).get("other")
        if answer is None:
            result["unanswered"] += 1
            answer = []
        mine, theirs = low(entry["other"]), low(answer)
        result["exact"] += mine == theirs
        result["author"] += len(mine)
        result["found"] += sum(1 for part in mine if part in theirs)
        result["more"] += sum(1 for part in theirs if part not in mine)
        if mine != theirs:
            result["rows"].append(f"{entry['item']}: the author {', '.join(entry['other']) or '-'} | the model {', '.join(answer) or '-'}")
    return result


def usage_line(records: dict[str, dict]) -> str:
    rows = [record for record in records.values() if record.get("prompt_tokens")]
    count = max(len(rows), 1)
    return (f"{len(records)} answers; per request {sum(row['prompt_tokens'] for row in rows) / count:,.0f} tokens read, "
            f"{sum(row.get('completion_tokens') or 0 for row in rows) / count:,.0f} written, {sum(row.get('seconds') or 0 for row in rows) / count:.1f} seconds, "
            f"{1000 * sum(row.get('cost') or 0 for row in rows) / count:.2f} US dollars per 1,000 requests")


def setting(run: str) -> str:
    return run.rsplit("__prompt-", 1)[0]


def lines_of(question: str, run: str, result: dict) -> list[str]:
    share = lambda part, whole: f"{part} of {whole} ({part / max(whole, 1):.0%})"  # noqa: E731
    lines = [f"{question}: {setting(run)}",
             f"  comments exactly as the author has them: {share(result['exact'], result['comments'])}; of those with numbered words {share(result['exact with words'], result['with words'])}"
             + (f"; without a usable answer {result['unanswered']}" if result["unanswered"] else ""),
             f"  numbered words decided as by the author: {share(result['same'], result['words'])}; by the number of words in the comment: "
             + ", ".join(f"{size} {exact}/{count}" for size, (exact, count) in sorted(result["by size"].items()))]
    for name, counts in result["kinds"].items():
        if counts["words"]:
            lines.append(f"    {name:<9} {counts['words']:>3} words, {counts['otherwise']:>2} otherwise; the author counts {counts['author']}, the model {counts['model']}, both {counts['both']}")
    lines.append(f"  the bars (at least {MIN_EXACT:.0%} of the comments exact, at most {MAX_THEY} forms of they otherwise): {'met' if result['meets'] else 'not met'}"
                 f"; with {MIN_EXACT_WITH_WORDS:.0%} of the comments with numbered words in place of the first: {'met' if result['meets stricter'] else 'not met'}")
    lines.append("  comments that differ: " + (", ".join(result["differ"]) or "-"))
    return lines


THRESHOLDS = (2, 5)  # hybrids: a comment with at most this many numbered words goes to the first run, a longer one to the second


def cost_of(question: str, entry: dict, records: dict[str, dict]) -> float:
    """What a run paid for a comment, in US dollars: one request, or one per numbered word."""
    keys = [entry["item"]] if question == "words" else [f"{entry['item']}_{number}" for number in range(1, len(entry["words"]) + 1)]
    return sum(records.get(key, {}).get("cost") or 0 for key in keys)


def hybrid_lines(of_half: list[dict], runs: dict[str, tuple[str, dict[str, dict]]], thresholds: tuple[int, ...] = THRESHOLDS) -> list[str]:
    """Every run alone and every pair of runs as a hybrid, from the answers that the runs gave: what would agree with the author and what it would cost.

    runs: a name -> (the question, the records). A hybrid gives the comments with at most T numbered words to its first run and the others to its second.
    """
    with_words = [entry for entry in of_half if entry["words"]]
    taken = {name: {entry["item"]: chosen(question, entry, records) for entry in of_half} for name, (question, records) in runs.items()}
    cost = {name: {entry["item"]: cost_of(question, entry, records) for entry in with_words} for name, (question, records) in runs.items()}

    def row(label: str, source) -> tuple[float, int, bool, str]:
        result = measure(of_half, {entry["item"]: taken[source(entry)][entry["item"]] for entry in of_half})
        dollars = 1000 * sum(cost[source(entry)][entry["item"]] for entry in with_words) / max(len(with_words), 1)
        return dollars, result["exact with words"], result["meets"] and result["meets stricter"], (
            f"{label}: {result['exact with words']} of {result['with words']} comments with numbered words exact, {result['same']} of {result['words']} words, "
            f"{result['kinds']['they']['otherwise']} forms of they otherwise; {dollars:.2f} US dollars per 1,000 comments with numbered words; "
            f"bars {'met' if result['meets'] and result['meets stricter'] else 'not met'}")

    alone = sorted(row(name, lambda entry, name=name: name) for name in runs)
    pairs = [row(f"up to {limit} words {first}, more {second}", lambda entry, first=first, second=second, limit=limit: first if len(entry["words"]) <= limit else second)
             for limit in thresholds for first in runs for second in runs if first != second]
    best, front = -1, []
    for option in sorted(entry for entry in alone + pairs if entry[2]):  # by cost; an option stays if nothing cheaper has as many comments exact
        if option[1] > best:
            best, front = option[1], front + [option]
    sizes = ", ".join(f"up to {limit}: {sum(1 for entry in with_words if len(entry['words']) <= limit)}" for limit in thresholds)
    return [f"{len(with_words)} comments with numbered words; by their number of words, {sizes}.", "",
            "Every run alone, the cheapest first:", *[f"  {line}" for *_, line in alone], "",
            f"Hybrids of two runs: {len(pairs)} were put together from the same answers; {sum(1 for entry in pairs if entry[2])} meet the bars.",
            "Among the single runs and the hybrids that meet the bars, those that nothing cheaper equals in comments exact:",
            *[f"  {line}" for *_, line in front], "",
            "With so many hybrids tried on so few comments, the best of them looks better here than it is; a hybrid that is chosen has to be measured once on the other half."]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest="command", required=True)
    ask = commands.add_parser("ask")
    ask.add_argument("--question", required=True, choices=QUESTIONS)
    ask.add_argument("--half", required=True, choices=tuple(HALVES))
    ask.add_argument("--final", action="store_true", help="needed for the test half: it is measured once, with what was chosen on dev")
    ask.add_argument("--model", required=True)
    ask.add_argument("--reasoning", default="default", choices=openrouter.REASONING)
    ask.add_argument("--host", required=True, help="the one endpoint that may answer (shared/openrouter.py)")
    ask.add_argument("--budget", type=float, default=1.0, help="stop when the run has cost this much (US dollars)")
    ask.add_argument("--workers", type=int, default=8)
    ask.add_argument("--max-tokens", type=int, default=2000)
    score = commands.add_parser("score")
    score.add_argument("--half", required=True, choices=tuple(HALVES))
    hybrid = commands.add_parser("hybrid", help="every pair of runs as a hybrid by the number of numbered words, from the answers that are stored")
    hybrid.add_argument("--half", required=True, choices=tuple(HALVES))
    hybrid.add_argument("--without", nargs="*", default=[], metavar="NAME", help="leave out the runs whose name begins so, e.g. openai anthropic for the models with open weights alone")
    args = parser.parse_args()
    of_half = entries(args.half)
    if args.command == "ask":
        if args.half == "test" and not args.final:
            parser.error("the test half is asked once, with what was chosen on dev: pass --final")
        folder = RUNS / args.half / args.question / openrouter.run_name(args.model, args.reasoning, prompt_mark(args.question), args.host)
        sent = requests(args.question, of_half)
        result = openrouter.ask(sent, system(args.question), parser_for(args.question), folder, args.model, args.reasoning, args.budget, args.workers, args.max_tokens, host=args.host)
        print(f"{args.half}/{args.question}/{folder.name}: {len(sent)} requests; {result['counts']}; cost of this run ${result['cost of this run']:.4f}"
              + (f"; answered by {', '.join(result['answered by'])}" if result.get("answered by") else "") + ("; stopped at the budget" if result["stopped at the budget"] else ""))
        for error in result["errors"]:
            print(error)
        return
    runs = {question: {folder.name: openrouter.stored(folder) for folder in sorted((RUNS / args.half / question).glob("*"))
                       if folder.is_dir() and folder.name.endswith(prompt_mark(question))} for question in QUESTIONS}
    if args.command == "hybrid":
        named = {f"{setting(run)} ({question})": (question, records) for question in ("words", "word") for run, records in runs[question].items()
                 if not run.startswith(tuple(args.without))}
        left_out = (" --without " + " ".join(args.without)) if args.without else ""
        lines = [f"Single runs and hybrids on the {args.half} half of the author's benchmark (anaphora_models.py hybrid --half {args.half}{left_out}), from the stored answers; nothing is asked.",
                 *hybrid_lines(of_half, named)]
        (HERE / f"benchmark_anaphora_hybrid_{args.half}{'_without_' + '_'.join(args.without) if args.without else ''}.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
        print("\n".join(lines))
        return
    low, high = HALVES[args.half]
    with_words = [entry for entry in of_half if entry["words"]]
    lines = [f"The questions about the anaphora on the {args.half} half of the author's benchmark (the comments {low} to {high} of the page; anaphora_models.py score --half {args.half})",
             f"{len(of_half)} comments, {len(with_words)} of them with numbered words ({sum(len(entry['words']) for entry in of_half)} words, "
             f"{sum(len(entry['anaphora']) for entry in of_half)} of which the author counts); {sum(1 for entry in of_half if entry['other'])} comments with other expressions.",
             "A comment without numbered words is exact for every run: nothing is asked about it.",
             "The prompts: " + ", ".join(f"{question} {prompt_mark(question)}" for question in QUESTIONS) + ". Runs with an earlier wording are not listed.", ""]
    for question, of_question in runs.items():
        lines += [f"{question}/{run}: {usage_line(records)}" for run, records in of_question.items()]
    for question in ("words", "word"):
        for run, records in runs[question].items():
            lines += ["", *lines_of(question, run, measure(of_half, {entry["item"]: chosen(question, entry, records) for entry in of_half}))]
    for run, records in runs["other"].items():
        result = measure_other(of_half, records)
        lines += ["", f"other: {setting(run)}",
                  f"  comments with the author's expressions and no others: {result['exact']} of {result['comments']}; of the author's {result['author']} expressions {result['found']} are found; "
                  f"{result['more']} are given that the author does not have" + (f"; without a usable answer {result['unanswered']}" if result["unanswered"] else ""),
                  *[f"    {row}" for row in result["rows"]]]
    path = HERE / f"benchmark_anaphora_{args.half}.txt"
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
