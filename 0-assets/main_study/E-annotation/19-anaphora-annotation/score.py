"""Step 19, pilot, part 3: the pilot's answers compared: annotators with each other, models and rules with the reference.

Answers are objects in the format of prompts/answer_format.txt, keyed by item. Sources:
- the two reference annotators, annotation/pilot/annotator_A.jsonl and annotator_B.jsonl (what they were told:
  annotator_brief.txt there);
- the reference, annotation/pilot_reference.jsonl: where A and B agree, their answer; where they differ, the
  answer of a third annotator who saw both (annotation/pilot/third_annotator.jsonl; adjudicator_brief.txt).
  Written by `score.py reference`;
- model runs, data/pilot/runs/RUN/ITEM.json (run_models.py);
- for question 1 only: the rules of ../../D-item-selection/17-op-meaning/op_sense.py and the part-of-speech filter of the preliminary study (spaCy).

What is compared, per question of the guide:
1. "OP" tokens: share of tokens with the same sense; and how well the tokens that are not "poster" are found
   (precision and recall), since those are the ones to be dropped.
2. addressed: share of items with the same answer.
3. pronouns: every entry is counted as he, she, they, it or double (run_models.pronoun_class); entries that are no
   third-person pronoun are dropped. Per item the answer is a bag of these. Reported: items with the same bag;
   precision and recall of single pronouns (overlap of the bags); precision and recall of "this comment has a
   pronoun for OP"; and, for items where both sides have pronouns, whether the kind is the same (he, she, they
   or mixed).
4. other words: not scored (free text).
5. gender: share of items with the same answer (male, female, other, unknown, unclear); with the same answer
   when only known (male, female, other) / unknown / unclear are told apart; and the "stated gender", which is
   what the study needs first: male, female or other against not stated (unknown and unclear together), with
   the precision and recall of a stated gender (right value included).

Run: poetry run python 0-assets/main_study/E-annotation/19-anaphora-annotation/score.py agreement | reference | models | senses
"""

from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from pathlib import Path

import pyarrow.parquet as pq

HERE = Path(__file__).resolve().parent
MAIN = HERE.parents[1]
sys.path.insert(0, str(MAIN / "shared"))
from steps import step_dir  # noqa: E402
sys.path[:0] = [str(HERE), str(step_dir("17"))]
import op_sense  # noqa: E402
from run_models import parse, pronoun_class  # noqa: E402

PILOT = HERE / "data" / "pilot"
GOLD = HERE / "annotation" / "pilot"  # the annotators' answers and their briefs (tracked)
REFERENCE = HERE / "annotation" / "pilot_reference.jsonl"
KNOWN = {"male": "known", "female": "known", "other": "known"}
STATED = {"unclear": "unknown"}  # "stated gender": male, female, other, or not stated (unknown and unclear together)


def read_lines(paths) -> dict[str, dict]:
    answers = {}
    for path in paths:
        for line in Path(path).read_text().splitlines():
            if line.strip():
                answer = json.loads(line)
                answers[answer["item"]] = answer
    return answers


def read_run(folder: Path, tokens: dict[str, int]) -> tuple[dict[str, dict], list[dict]]:
    """The answers of a run, read again from the stored text (so a change to the reading applies to old runs)."""
    records = [json.loads(path.read_text()) for path in sorted(folder.glob("P*.json"))]
    for record in records:
        record["parsed"], record["problem"] = parse(record["answer"], tokens[record["item"]])
    return {record["item"]: record["parsed"] for record in records if record["parsed"]}, records


def bag(answer: dict) -> Counter:
    return Counter(kind for kind in map(pronoun_class, answer.get("pronouns", [])) if kind)


def kind_of(pronouns: Counter) -> str:
    kinds = sorted(pronouns)
    return "none" if not kinds else kinds[0] if len(kinds) == 1 else "mixed"


def same(first: dict, second: dict) -> dict[str, bool]:
    """Per question, whether two answers to one item agree."""
    return {"op": list(first["op"]) == list(second["op"]), "addressed": first["addressed"] == second["addressed"],
            "pronouns": bag(first) == bag(second), "gender": first["gender"] == second["gender"]}


def ratio(part: float, whole: float) -> str:
    return f"{part / whole:.3f}" if whole else "-"


def compare(reference: dict[str, dict], other: dict[str, dict], items: list[str], only_senses: bool = False) -> dict[str, str]:
    """The measures of the module text, as strings, for the items that both have."""
    shared = [item for item in items if item in reference and item in other]
    tokens = [(r, o) for item in shared for r, o in zip(reference[item]["op"], other[item]["op"])]
    flagged_r = sum(r != "poster" for r, _ in tokens)
    flagged_o = sum(o != "poster" for _, o in tokens)
    flagged_both = sum(r != "poster" and o != "poster" for r, o in tokens)
    row = {"items": str(len(shared)), "tokens": str(len(tokens)),
           "sense same": ratio(sum(r == o for r, o in tokens), len(tokens)),
           "not poster: precision": ratio(flagged_both, flagged_o), "not poster: recall": ratio(flagged_both, flagged_r)}
    if only_senses:
        return row
    bags = [(bag(reference[item]), bag(other[item])) for item in shared]
    overlap = sum(sum((r & o).values()) for r, o in bags)
    has_r, has_o, has_both = sum(bool(r) for r, _ in bags), sum(bool(o) for _, o in bags), sum(bool(r) and bool(o) for r, o in bags)
    both = [(kind_of(r), kind_of(o)) for r, o in bags if r and o]
    genders = [(reference[item]["gender"], other[item]["gender"]) for item in shared]
    row.update({
        "addressed same": ratio(sum(reference[item]["addressed"] == other[item]["addressed"] for item in shared), len(shared)),
        "pronoun bag same": ratio(sum(r == o for r, o in bags), len(bags)),
        "pronouns: precision": ratio(overlap, sum(sum(o.values()) for _, o in bags)),
        "pronouns: recall": ratio(overlap, sum(sum(r.values()) for r, _ in bags)),
        "has pronoun: precision": ratio(has_both, has_o), "has pronoun: recall": ratio(has_both, has_r),
        "kind same (both have)": f"{ratio(sum(r == o for r, o in both), len(both))} of {len(both)}",
        "gender same": ratio(sum(r == o for r, o in genders), len(genders)),
        "known/unknown/unclear same": ratio(sum(KNOWN.get(r, r) == KNOWN.get(o, o) for r, o in genders), len(genders)),
        "stated gender same": ratio(sum(STATED.get(r, r) == STATED.get(o, o) for r, o in genders), len(genders)),
        "stated: precision": ratio(sum(r == o for r, o in genders if o in KNOWN), sum(o in KNOWN for _, o in genders)),
        "stated: recall": ratio(sum(r == o for r, o in genders if r in KNOWN), sum(r in KNOWN for r, _ in genders))})
    return row


def table(rows: dict[str, dict[str, str]]) -> list[str]:
    columns = list(next(iter(rows.values())))
    return ["\t".join(["source"] + columns)] + ["\t".join([name] + [row.get(column, "") for column in columns]) for name, row in rows.items()]


def items_of() -> list[dict]:
    return sorted(pq.read_table(PILOT / "items.parquet", columns=["item", "stratum", "tokens", "body", "subreddit"]).to_pylist(),
                  key=lambda item: item["item"])


def annotators() -> tuple[dict[str, dict], dict[str, dict]]:
    return read_lines([GOLD / "annotator_A.jsonl"]), read_lines([GOLD / "annotator_B.jsonl"])


def agreement() -> list[str]:
    """A against B; also writes data/pilot/disagreements.jsonl, from which the third annotator's file was made."""
    first, second = annotators()
    items = [item["item"] for item in items_of()]
    shared = [item for item in items if item in first and item in second]
    checks = {item: same(first[item], second[item]) for item in shared}
    differing = [item for item in shared if not all(checks[item].values())]
    (PILOT / "disagreements.jsonl").write_text("".join(json.dumps(
        {"item": item, "differ_in": [question for question, agree in checks[item].items() if not agree],
         "first": first[item], "second": second[item]}, ensure_ascii=False) + "\n" for item in differing))
    lines = [f"Reference annotators A and B: {len(first)} and {len(second)} items, {len(shared)} by both.",
             f"Items on which they agree in questions 1, 2, 3 and 5: {len(shared) - len(differing)}; differing: {len(differing)} "
             f"(question 1: {sum(not checks[item]['op'] for item in shared)}, question 2: {sum(not checks[item]['addressed'] for item in shared)}, "
             f"question 3: {sum(not checks[item]['pronouns'] for item in shared)}, question 5: {sum(not checks[item]['gender'] for item in shared)}).",
             "", "B measured against A"] + table({"B": compare(first, second, items)})
    genders = Counter((first[item]["gender"], second[item]["gender"]) for item in shared if not checks[item]["gender"])
    lines += ["", "Question 5, the differing pairs (A, B): " + ", ".join(f"{a}/{b} {count}" for (a, b), count in genders.most_common())]
    senses = Counter((a, b) for item in shared for a, b in zip(first[item]["op"], second[item]["op"]) if a != b)
    lines += ["Question 1, the differing tokens (A, B): " + ", ".join(f"{a}/{b} {count}" for (a, b), count in senses.most_common())]
    return lines


def reference() -> list[str]:
    """annotation/pilot_reference.jsonl from A, B and the third annotator's answers to the items on which they differ."""
    first, second = annotators()
    decided = read_lines([GOLD / "third_annotator.jsonl"])
    rows, missing = [], []
    for item in (item["item"] for item in items_of()):
        if item not in first or item not in second:
            missing.append(item)
        elif all(same(first[item], second[item]).values()):
            rows.append({**first[item], "basis": "A and B agree"})
        elif item in decided:
            rows.append({**decided[item], "basis": "third annotator"})
        else:
            missing.append(item)
    REFERENCE.parent.mkdir(exist_ok=True)
    keys = ("item", "op", "addressed", "pronouns", "other_words", "gender", "sign", "note", "basis")
    REFERENCE.write_text("".join(json.dumps({key: row.get(key, "") for key in keys}, ensure_ascii=False) + "\n" for row in rows))
    return [f"{REFERENCE.name}: {len(rows)} items ({sum(row['basis'] == 'third annotator' for row in rows)} decided by the third annotator); "
            f"without a reference answer: {len(missing)} {missing[:10]}"]


def describe(gold: dict[str, dict], items: list[dict]) -> list[str]:
    """What the reference says about the sample: the rates that the plan for the full annotation needs."""
    lines = []
    for stratum in ("op", "pronoun"):
        part = [item for item in items if item["stratum"] == stratum and item["item"] in gold]
        answers = [gold[item["item"]] for item in part]
        senses = Counter(sense for answer in answers for sense in answer["op"])
        usable = [answer for answer in answers if stratum == "pronoun" or "poster" in answer["op"]]
        kinds = Counter(kind_of(bag(answer)) for answer in answers)
        with_pronoun = [answer for answer in answers if bag(answer)]
        lines += [f"Stratum {stratum!r}: {len(part)} items.",
                  *([f"  'OP' tokens: " + ", ".join(f"{sense} {count}" for sense, count in senses.most_common())
                     + f"; items with at least one token for the poster: {len(usable)}"] if stratum == "op" else []),
                  "  pronouns for the post's author, per item: " + ", ".join(f"{kind} {count}" for kind, count in kinds.most_common()),
                  "  gender of the post's author that the writer could know, all items: "
                  + ", ".join(f"{gender} {count}" for gender, count in Counter(answer["gender"] for answer in answers).most_common()),
                  "  the same for the items with a pronoun: "
                  + ", ".join(f"{gender} {count}" for gender, count in Counter(answer["gender"] for answer in with_pronoun).most_common()),
                  "  signs where it is unclear: "
                  + ", ".join(f"{sign or '(none)'} {count}" for sign, count in Counter(answer["sign"] for answer in answers if answer["gender"] == "unclear").most_common()),
                  f"  addressed: {sum(answer['addressed'] == 'yes' for answer in answers)}"]
    return lines


def line_fit(points: list[tuple[float, float]]) -> tuple[str, str]:
    """Intercept and slope of the least-squares line through the points, as strings."""
    if len(points) < 2:
        return "-", "-"
    mean_x, mean_y = sum(x for x, _ in points) / len(points), sum(y for _, y in points) / len(points)
    slope = sum((x - mean_x) * (y - mean_y) for x, y in points) / sum((x - mean_x) ** 2 for x, _ in points)
    return f"{mean_y - slope * mean_x:.0f}", f"{slope:.3f}"


def models() -> list[str]:
    gold = read_lines([REFERENCE])
    items = items_of()
    names = [item["item"] for item in items]
    lines = [f"Reference: {len(gold)} items."] + describe(gold, items) + [""]
    lengths = {item["item"]: len(item["text"]) for item in pq.read_table(PILOT / "items.parquet", columns=["item", "text"]).to_pylist()}
    runs: dict[str, tuple[dict[str, dict], float]] = {}  # per run: the answers and the mean cost of an item
    rows, costs = {}, ["run\titems answered\tunreadable answers\tanswers corrected by the model itself\tprompt tokens per item\tof them cached"
                       "\tanswer tokens per item\tof them reasoning\tUS dollars per 1,000 items\tseconds per item"
                       "\tprompt tokens: fixed part (the guide)\tprompt tokens per character of an item"]
    for folder in sorted((PILOT / "runs").iterdir()):
        answers, records = read_run(folder, {item["item"]: item["tokens"] for item in items})
        if len(records) < len(names) * 0.9:
            continue
        rows[folder.name] = compare(gold, answers, names)
        mean = lambda key: sum(record.get(key) or 0 for record in records) / len(records)  # noqa: E731
        runs[folder.name] = (answers, mean("cost"))
        costs.append(f"{folder.name}\t{len(answers)}\t{len(records) - len(answers)}\t{sum('objects in the answer' in record['problem'] for record in records)}\t{mean('prompt_tokens'):.0f}\t{mean('cached_tokens'):.0f}\t"
                     f"{mean('completion_tokens'):.0f}\t{mean('reasoning_tokens'):.0f}\t{1000 * mean('cost'):.3f}\t{mean('seconds'):.1f}\t"
                     + "\t".join(line_fit([(lengths[record["item"]], record["prompt_tokens"]) for record in records if record.get("prompt_tokens")])))
    first, second = annotators()
    rows = {"annotator A": compare(gold, first, names), "annotator B": compare(gold, second, names), **rows}
    return (lines + ["Measured against the reference"] + table(rows) + ["", "Cost and size"] + costs
            + ["", "Two stages: every item goes to the first run; the items for which it lists a pronoun go to the second run, whose answer "
                   "counts; all other items count as without a pronoun (only question 3 is measured)",
               "first run\tsecond run\tshare of items sent on\thas pronoun: precision\thas pronoun: recall\tkind same (both have)"
               "\tUS dollars per 1,000 items"] + stages(gold, names, runs))


def stages(gold: dict[str, dict], names: list[str], runs: dict[str, tuple[dict[str, dict], float]]) -> list[str]:
    """Pairs of complete runs as a two-stage annotation of question 3, cheapest first.

    Second stage: the runs that find and name pronouns best on their own (precision and recall of "has pronoun" both at
    least 0.95); first stage: every cheaper run.
    """
    empty = {"op": [], "addressed": "no", "pronouns": [], "other_words": [], "gender": "unknown", "sign": "", "note": ""}
    alone = {name: compare(gold, answers, names) for name, (answers, _) in runs.items()}
    good = [name for name, row in alone.items() if min(float(row["has pronoun: precision"]), float(row["has pronoun: recall"])) >= 0.95]
    rows = []
    for first_name, (first, first_cost) in runs.items():
        for second_name in good:
            second, second_cost = runs[second_name]
            if second_cost <= first_cost or len(first) < len(names) or len(second) < len(names) * 0.99:
                continue
            sent = [name for name in names if bag(first[name])]
            combined = {name: (second.get(name, first[name]) if name in sent else empty) for name in names}
            row = compare(gold, combined, names)
            rows.append((1000 * (first_cost + second_cost * len(sent) / len(names)),
                         f"{first_name}\t{second_name}\t{len(sent) / len(names):.3f}\t{row['has pronoun: precision']}\t"
                         f"{row['has pronoun: recall']}\t{row['kind same (both have)']}"))
    return [f"{text}\t{cost:.3f}" for cost, text in sorted(rows)]


def senses() -> list[str]:
    """Question 1 without a model: the rules of op_sense.py and the part-of-speech filter of the preliminary study."""
    import html

    import spacy

    gold = read_lines([REFERENCE])
    items = [item for item in items_of() if item["stratum"] == "op" and item["item"] in gold]
    names = [item["item"] for item in items]
    rules = {item["item"]: {"op": op_sense.senses(html.unescape(item["body"]))} for item in items}
    nlp = spacy.load("en_core_web_trf", exclude=["ner", "lemmatizer"])
    tagged = {}
    for item in items:
        text = html.unescape(item["body"])
        document = nlp(text[:20_000])
        tagged[item["item"]] = {"op": []}
        for match in op_sense.OP.finditer(text):
            span = document.char_span(match.start(), match.end(), alignment_mode="expand") if match.end() <= 20_000 else None
            # The preliminary study kept a token if spaCy tags it as a noun or proper noun.
            tagged[item["item"]]["op"].append("poster" if span is None or span.root.pos_ in ("NOUN", "PROPN") else "overpowered")
    # For the rules, "other_person" of the reference cannot be found from the comment alone: scored once as it is
    # and once with those tokens counted as "poster" (what the rules can know).
    person = {name: {"op": ["poster" if sense == "other_person" else sense for sense in gold[name]["op"]]} for name in names}
    rows = {"rules (op_sense.py)": compare(gold, rules, names, only_senses=True),
            "rules, 'other_person' counted as poster": compare(person, rules, names, only_senses=True),
            "spaCy part of speech (preliminary study)": compare(gold, tagged, names, only_senses=True),
            "spaCy, 'other_person' counted as poster": compare(person, tagged, names, only_senses=True)}
    pairs = Counter((r, o) for name in names for r, o in zip(gold[name]["op"], rules[name]["op"]))
    lines = ["Question 1 without a model, measured against the reference (items with 'OP')"] + table(rows)
    lines += ["", "Reference sense / rule sense: " + ", ".join(f"{r}/{o} {count}" for (r, o), count in pairs.most_common())]
    pairs = Counter((r, o) for name in names for r, o in zip(gold[name]["op"], tagged[name]["op"]))
    lines += ["Reference sense / spaCy: " + ", ".join(f"{r}/{o} {count}" for (r, o), count in pairs.most_common())]
    return lines


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("what", choices=("agreement", "reference", "models", "senses"))
    args = parser.parse_args()
    lines = {"agreement": agreement, "reference": reference, "models": models, "senses": senses}[args.what]()
    if args.what != "reference":
        (HERE / f"pilot_{args.what}.txt").write_text("\n".join(lines) + "\n")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
