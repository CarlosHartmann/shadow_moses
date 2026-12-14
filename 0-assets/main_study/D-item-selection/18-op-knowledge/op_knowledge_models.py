"""Step 18 on the benchmark: what could be known about OP's gender, decided by rules and language models, scored against the author.

A language model decides one thing per request (../../decisions_taken.txt), so the label of the
author's page is put together from parts:
- `shown` (a model, prompts/shown.txt): what the post and the earlier comments of its author show:
  male, female, other, partner, subreddit, other_sign or nothing. The model gets the post and those
  comments and nothing else. It does not get the comment whose writer is the question, so the
  anaphor that this writer chose cannot colour the answer, and it does not get what other commenters
  say, which is no evidence. The user name of the post's author is left out of the text: it is
  the other question.
- `username` (a model, prompts/username.txt): whether the user name of the post's author has a
  gendered name or word. One request per user name, with the name and nothing else.
- what needs no model (facts): the post has a link; its content is deleted or removed; its author
  is deleted.
- `name_pass` (a model, prompts/name_pass.txt): a first pass over the user names for the author, who
  decides which user names are gendered (the author, 2026-12-10; notes.txt). It answers "maybe"
  or "no" and is there to sort out the names in which nothing can be read as a hint to a gender;
  it has to miss few and may flag many. It is no part of the label: scored is how many of the
  author's gendered user names it flags and how many names it flags in all, which is the author's work.
label() puts them together in the order of the guide: a stated gender; else unclear with the first
sign of partner, username, subreddit, media, other, deleted; else unknown. Nothing here opens a
link, so "deleted" does not cover a link that no longer opens, as it does for the author.

The rule for links (the author, 2026-12-07; notes.txt): what a post's link shows counts, and a
method that reads only the text may say that the link is beyond its scope. So every run is scored
in two readings:
- "links set aside": a post with a link and no earlier sign is unclear with the sign media. Valid,
  and every context under a link post is lost for the main analysis;
- "links ignored": the text alone decides. It keeps those contexts and is wrong where the link
  shows the gender.
The comments whose label rests on the link (the author's fourth row) are counted apart in both.
A third reading, "links looked at", is scored for every run of the question `link`
(op_knowledge_links.py: a model that gets the images of the post's addresses and may look things
up): its answer is put together with the others, and the comments whose label rests on the link
are scored like the rest. A post whose links are not looked at by that script's rule, or that the
model could not look at, is unclear with the sign media; a link that is gone is "deleted".
A fourth reading, "links looked at where referred", is scored for every pair of a `link` run and
a run of the question `refer` (prompts/refer.txt): a model that reads only the text says whether
opening the link could tell the author's gender. The link is looked at only where the text alone
gives "unknown", which is the only label that the main analysis uses, and `refer` says yes;
everywhere else the text decides. The report counts the requests that this takes. This reading is
the way in which the step is done (the author, 2026-12-09; notes.txt). A variant of it
needs no look at all, "links set aside where referred": where the text alone gives "unknown" and
`refer` says yes, the comment is unclear with the sign media.

`ask --question shown|username|refer|name_pass`: the answers are kept in data/models/QUESTION/RUN/ITEM.json
(gitignored), RUN naming the model, its reasoning and the wording of the prompt. All comments of
the page are asked about, labelled or not; only those with a label are scored. Through OpenRouter
it needs OPENROUTER_SHADOWMOSES_KEY and costs money (--budget); with `--via claude-code` a Claude
model is asked through the Claude Code command line on the author's subscription
(../../shared/claude_code.py).
The name of a run ends with a mark of the wording of its prompt (prompt_mark), and --host fixes
the one endpoint that may answer through OpenRouter (../../shared/openrouter.py), which then
stands in the name as well.
`score`: every `shown` run together with the `username` run of the same model, reasoning and host
(paired()), against the author's labels (annotation/op_knowledge_labels.tsv), written to
benchmark_models.txt. A run without such a partner is named and not scored. The fourth reading is
scored with the `refer` runs of the pair's own model and of the models that have a `link` run
(selectors_for()), so that the report grows with the models and not with their combinations. Only
the runs made with the prompts as they are now are scored; a run with another wording is named in
the report and left out (the wordings that were tried and not kept are in prompts/tried/, named by
their mark). Per pair:
- "unknown", which is what the main analysis rests on: of the author's unknown, how many the method
  keeps; of the others, how many it calls unknown wrongly, and what they are for the author;
- the first row (five values) and, where both say unclear, the sign;
- the user name against the author's third row.

Run: poetry run python 0-assets/main_study/D-item-selection/18-op-knowledge/op_knowledge_models.py ask --question shown --model MODEL [--reasoning low] [--via claude-code] [--host HOST]
     poetry run python 0-assets/main_study/D-item-selection/18-op-knowledge/op_knowledge_models.py score
"""

from __future__ import annotations

import argparse
import hashlib
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
MAIN = HERE.parents[1]
sys.path[:0] = [str(HERE), str(MAIN / "shared")]
import annotate  # noqa: E402
import claude_code  # noqa: E402
import openrouter  # noqa: E402

RUNS = HERE / "data" / "models"
SHOWN = ("male", "female", "other", "partner", "subreddit", "other_sign", "nothing")
NAMES = ("male", "female", "none")
LINKS = ("male", "female", "other", "partner", "other_sign", "nothing", "not_seen", "gone")   # the question `link` (op_knowledge_links.py)
QUESTIONS = {"shown": ("shown", SHOWN), "username": ("username", NAMES), "refer": ("refer", ("yes", "no")),
             "name_pass": ("gendered", ("maybe", "no"))}  # the question: the key of the answer, its values
GONE = ("`[deleted]`", "`[removed]`", "[deleted]", "[removed]")
AUTHOR = re.compile(r"^Author: (.*)$", flags=re.M)
NAME = re.compile(r"^u/(\S+)")


def facts(post: str) -> dict:
    """What a rendered post says without a model: the user name of its author (None if deleted), whether it has a link, whether its content is gone."""
    author = AUTHOR.search(post)
    name = NAME.match(author.group(1)) if author else None
    content = re.search(r"^Content: (.*)$", post, flags=re.M)
    return {"name": name.group(1) if name else None, "link": bool(re.search(r"^Link: \S", post, flags=re.M)),
            "content gone": bool(content) and content.group(1).strip() in GONE}


def without_name(post: str) -> str:
    """The post with the user name of its author left out (the flair stays)."""
    return AUTHOR.sub(lambda line: "Author: " + NAME.sub("(user name left out)", line.group(1)), post, count=1)


def shown_text(post: str, earlier: str) -> str:
    """What the model reads for the question `shown`."""
    return f"{without_name(post)}\n\n=====\nComments of the post's author under the post, up to the moment in question:\n\n{earlier}"


def file_name(name: str) -> str:
    """A user name as the name of a file."""
    return name if re.fullmatch(r"[A-Za-z0-9_-]+", name) else "md5-" + hashlib.md5(name.encode()).hexdigest()[:12]


def parser_for(question: str):
    key, values = QUESTIONS[question]

    def parse(answer: str) -> tuple[dict | None, str]:
        found = openrouter.last_object(answer) or {}
        if found.get(key) not in values:
            return None, f"no answer among {', '.join(values)}: {str(found.get(key))[:60]}"
        return {key: found[key], "why": str(found.get("reason") or found.get("word") or "")[:200]}, ""
    return parse


def label(shown: str | None, name: str | None, known: dict, links_set_aside: bool, looked: str | None = None) -> tuple[str, str]:
    """The first two rows of the page (gender, sign) from the parts; ("", "") if the model's answer is missing.

    looked: what the question `link` gave for the post (one of LINKS), "not_looked" if its links
    are not looked at by the rule of op_knowledge_links.py, None if the question was not put.
    """
    if shown is None:
        return "", ""
    if shown in ("male", "female", "other"):
        return shown, ""
    if looked in ("male", "female", "other"):
        return looked, ""
    if "partner" in (shown, looked):
        return "unclear", "partner"
    if name in ("male", "female"):
        return "unclear", "username"
    if shown == "subreddit":
        return "unclear", "subreddit"
    if (links_set_aside and known["link"]) or looked in ("not_seen", "not_looked"):
        return "unclear", "media"
    if "other_sign" in (shown, looked):
        return "unclear", "other"
    if known["content gone"] or known["name"] is None or looked == "gone":
        return "unclear", "deleted"
    return "unknown", ""


def referred(shown: str | None, name: str | None, known: dict, refer: str | None, looked: str | None) -> tuple[str, str]:
    """The label when a link is looked at only where it can matter: the text alone gives "unknown", the question `link` was put for the post, and `refer` says yes."""
    by_text = label(shown, name, known, False)
    if by_text != ("unknown", "") or looked is None:   # the link cannot change what the main analysis uses, or there is none
        return by_text
    if refer is None:                                   # no answer on whether to look
        return "", ""
    return label(shown, name, known, False, looked) if refer == "yes" else by_text


def score(entries: list[dict], links_set_aside: bool, looked_at: bool = False, by_referral: bool = False) -> dict:
    """The figures of one pair of runs in one reading of the links.

    entries: per labelled comment the item, the author's gender, sign, username and link, the facts
    of its post (known), and the answers shown and name (None: no answer). With looked_at, also the
    answer to the question `link` (looked: as label() takes it, or "" if the question was put and
    has no answer); the comments whose label rests on the link are then scored like the others.
    With by_referral as well, the link counts only where referred() lets it (refer: yes, no, or
    None for no answer), and the result counts the requests of `refer` and `link` that this takes.
    """
    result = {"scored": 0, "no answer": [], "on the link": [], "unknown": 0, "unknown kept": 0, "unknown lost": {}, "others": 0,
              "unknown wrongly": [], "first row same": 0, "both unclear": 0, "sign same": 0, "table": {},
              "names": 0, "names same": 0, "name missed": [], "name added": [], "refer requests": 0, "link requests": []}
    for entry in entries:
        if by_referral:
            gender, sign = referred(entry["shown"], entry["name"], entry["known"], entry.get("refer"), entry.get("looked"))
            if label(entry["shown"], entry["name"], entry["known"], False) == ("unknown", "") and entry.get("looked") is not None:
                result["refer requests"] += 1
                if entry.get("refer") == "yes" and entry.get("looked") != "not_looked":
                    result["link requests"].append(entry["item"])
        else:
            gender, sign = label(entry["shown"], entry["name"], entry["known"], links_set_aside, entry.get("looked") if looked_at else None)
        if not gender or (entry["known"]["name"] is not None and entry["name"] is None) or (looked_at and entry.get("looked") == ""):   # an answer is missing
            result["no answer"].append(entry["item"])
            continue
        if entry["known"]["name"] is not None and entry["name"] is not None:
            result["names"] += 1
            theirs = entry["name"] if entry["name"] != "none" else ""
            result["names same"] += theirs == entry["username"]
            if entry["username"] and not theirs:
                result["name missed"].append(f"{entry['item']} {entry['known']['name']}")
            elif theirs and not entry["username"]:
                result["name added"].append(f"{entry['item']} {entry['known']['name']}")
        said = f"{gender} {sign}".strip()
        if entry["link"] == "yes":   # the author's label rests on the link: counted apart, unless the method looks at links
            result["on the link"].append(f"{entry['item']}: {entry['gender']} {entry['sign']}".strip() + f" -> {said}")
            if not looked_at:
                continue
        result["scored"] += 1
        theirs = f"{entry['gender']} {entry['sign']}".strip()
        result["table"][(theirs, said)] = result["table"].get((theirs, said), 0) + 1
        result["first row same"] += gender == entry["gender"]
        if entry["gender"] == "unknown":
            result["unknown"] += 1
            result["unknown kept"] += gender == "unknown"
            if gender != "unknown":
                result["unknown lost"][said] = result["unknown lost"].get(said, 0) + 1
        else:
            result["others"] += 1
            if gender == "unknown":
                result["unknown wrongly"].append(f"{entry['item']} ({theirs})")
        if gender == entry["gender"] == "unclear":
            result["both unclear"] += 1
            result["sign same"] += sign == entry["sign"]
    return result


def lines_of(result: dict, reading: str, looked_at: bool = False) -> list[str]:
    part = lambda count, of: f"{count} of {of}" + (f" ({count / of:.0%})" if of else "")  # noqa: E731
    lost = ", ".join(f"{name} {count}" for name, count in sorted(result["unknown lost"].items(), key=lambda pair: -pair[1]))
    table = "; ".join(f"{theirs} -> {said} {count}" for (theirs, said), count in sorted(result["table"].items(), key=lambda pair: -pair[1]) if theirs != said)
    return [f"  {reading}: {result['scored']} comments scored" + (f"; no answer for {', '.join(result['no answer'])}" if result["no answer"] else ""),
            f"    the author's unknown that the method keeps: {part(result['unknown kept'], result['unknown'])}" + (f"; the others become: {lost}" if lost else ""),
            f"    called unknown wrongly: {part(len(result['unknown wrongly']), result['others'])} of the comments that are not unknown for the author"
            + (f": {', '.join(result['unknown wrongly'])}" if result["unknown wrongly"] else ""),
            f"    the first row is the author's in {part(result['first row same'], result['scored'])}; where both say unclear, the sign in {part(result['sign same'], result['both unclear'])}",
            f"    differences (author -> method): {table or 'none'}",
            f"    {'among them' if looked_at else 'counted apart'}, the label rests on the link ({len(result['on the link'])}): {'; '.join(result['on the link']) or '-'}"] + (
            [f"    requests that it takes besides the text: {result['refer requests']} of the question refer, {len(result['link requests'])} of the question link"] if result["refer requests"] else [])


def name_lines(result: dict) -> list[str]:
    return [f"  the user name: the author's third row in {result['names same']} of {result['names']} comments whose post has a user name"
            f"; gendered for the author only: {', '.join(result['name missed']) or '-'}; gendered for the model only: {', '.join(result['name added']) or '-'}"]


def first_pass(records: dict[str, dict], names: dict[str, str]) -> dict:
    """A run of `name_pass` against the author: `names` gives per user name the author's third row (male, female, none).
    A user name without an answer counts as flagged: it would go to the author."""
    answer = {name: ((records.get(file_name(name)) or {}).get("parsed") or {}).get("gendered") for name in names}
    flagged = {name for name, value in answer.items() if value != "no"}
    gendered = {name for name, row in names.items() if row != "none"}
    return {"names": len(names), "unanswered": sum(value is None for value in answer.values()), "flagged": len(flagged), "gendered": len(gendered),
            "found": len(gendered & flagged), "missed": sorted(gendered - flagged), "flagged for nothing": len(flagged - gendered)}


def first_pass_line(run: str, result: dict) -> str:
    return (f"  {run}: flags {result['flagged']} of {result['names']} user names ({result['flagged'] / max(result['names'], 1):.0%}; {result['unanswered']} of them without an answer), "
            f"among them {result['found']} of the author's {result['gendered']} gendered ones; missed: {', '.join(result['missed']) or '-'}; "
            f"the author would look at {result['flagged for nothing']} names that are not gendered")


def usage_line(records: dict[str, dict], run: str) -> str:
    rows = [record for record in records.values() if record.get("prompt_tokens")]
    count = max(len(rows), 1)
    return (f"{len(records)} answers; per request {sum(row['prompt_tokens'] for row in rows) / count:,.0f} tokens read, "
            f"{sum(row.get('completion_tokens') or 0 for row in rows) / count:,.0f} written, {sum(row.get('seconds') or 0 for row in rows) / count:.1f} seconds, "
            f"{1000 * sum(row.get('cost') or 0 for row in rows) / count:.2f} US dollars per 1,000 requests"
            + (" at list prices (through Claude Code on the subscription; nothing was paid per token)" if run.startswith("claude-code_") else ""))


def prompt_mark(question: str) -> str:
    """What the name of a run says about the wording of its prompt: the start of the MD5 of prompts/QUESTION.txt as it is now."""
    return "prompt-" + hashlib.md5((HERE / "prompts" / f"{question}.txt").read_text().strip().encode()).hexdigest()[:8]


def setting(run: str) -> str:
    """The name of a run without the mark of its prompt: the model, its reasoning and its host."""
    return run.rsplit("__prompt-", 1)[0]


def model_of(run: str) -> str:
    """The model in the name of a run: what stands before the first "__"."""
    return run.split("__", 1)[0]


def paired(shown: list[str], names: list[str]) -> tuple[list[tuple[str, str]], list[str]]:
    """The runs that are scored together, a `shown` run with the `username` run of the same model, reasoning and host; and the runs without such a partner."""
    by_setting = {setting(run): run for run in names}
    together = [(run, by_setting[setting(run)]) for run in shown if setting(run) in by_setting]
    used = {run for pair in together for run in pair}
    return together, [f"shown/{run}" for run in shown if run not in used] + [f"username/{run}" for run in names if run not in used]


def selectors_for(shown_run: str, refer: list[str], link: list[str]) -> list[str]:
    """The `refer` runs with which a pair is scored: those of its own model, and those of the models that have a `link` run."""
    wanted = {model_of(shown_run)} | {model_of(run) for run in link}
    return [run for run in refer if model_of(run) in wanted]


def page_items() -> list[dict]:
    """The comments of the author's page: item, post, the earlier comments of the post's author, and the facts of the post."""
    import annotate_knowledge
    items = []
    for entry in annotate_knowledge.task()["items"]:
        post, earlier = entry["panes"][0]["text"], entry["panes"][1]["text"]
        items.append({"item": entry["id"], "post": post, "earlier": earlier, "known": facts(post)})
    return items


def looked(items: list[dict], records: dict[str, dict]) -> dict[str, str | None]:
    """Per item what the question `link` gave in a run: its answer, "not_looked" (the rule of op_knowledge_links.py), "" (asked, no answer), None (not asked)."""
    import op_knowledge_links as links
    table: dict[str, list[str]] = {}
    for row in links.read_table():
        table.setdefault(row["item"], []).append(row["kind"])
    answers: dict[str, str | None] = {}
    for item in items:
        if "not looked at" in table.get(item["item"], []):
            answers[item["item"]] = "not_looked"
        elif links.asked(item["known"], links.addresses(item["post"])):
            answers[item["item"]] = ((records.get(item["item"]) or {}).get("parsed") or {}).get("link") or ""
        else:
            answers[item["item"]] = None
    return answers


def gold() -> dict[str, dict[str, str]]:
    """The author's labels of the comments that have a first row."""
    import annotate_knowledge
    labels = annotate.read_labels(annotate_knowledge.LABELS, annotate_knowledge.FIELDS)
    return {item: values for item, values in labels.items() if values["gender"]}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest="command", required=True)
    ask = commands.add_parser("ask")
    ask.add_argument("--question", required=True, choices=tuple(QUESTIONS))   # `link` is asked by op_knowledge_links.py
    ask.add_argument("--model", required=True)
    ask.add_argument("--reasoning", default="default", help=f"through OpenRouter one of {', '.join(openrouter.REASONING)}; through Claude Code the effort, one of {', '.join(claude_code.EFFORTS)}")
    ask.add_argument("--via", default="openrouter", choices=("openrouter", "claude-code"))
    ask.add_argument("--budget", type=float, default=1.0, help="stop when the run has cost this much (US dollars; through Claude Code: at list prices)")
    ask.add_argument("--workers", type=int, default=8)
    ask.add_argument("--max-tokens", type=int, default=2000)
    ask.add_argument("--host", default="", help="through OpenRouter: the one endpoint that may answer (shared/openrouter.py; `openrouter.py hosts MODEL` lists them)")
    commands.add_parser("score")
    args = parser.parse_args()
    items = page_items()
    if args.command == "ask":
        system = (HERE / "prompts" / f"{args.question}.txt").read_text().strip()
        suffix = prompt_mark(args.question)
        if args.question == "shown":
            sent = [{"item": item["item"], "text": shown_text(item["post"], item["earlier"])} for item in items]
        elif args.question == "refer":   # the same text, for the posts with an address
            import op_knowledge_links
            sent = [{"item": item["item"], "text": shown_text(item["post"], item["earlier"])} for item in items if op_knowledge_links.addresses(item["post"])]
        else:
            names = sorted({item["known"]["name"] for item in items if item["known"]["name"]})
            sent = [{"item": file_name(name), "text": name} for name in names]
        if args.via == "claude-code":
            if args.reasoning not in claude_code.EFFORTS:
                parser.error(f"--reasoning must be one of {', '.join(claude_code.EFFORTS)} with --via claude-code")
            if args.host:
                parser.error("--host is for requests through OpenRouter")
            folder = RUNS / args.question / claude_code.run_name(args.model, args.reasoning, suffix)
            result = claude_code.ask(sent, system, parser_for(args.question), folder, args.model, args.reasoning, args.budget, args.workers)
        else:
            if args.reasoning not in openrouter.REASONING:
                parser.error(f"--reasoning must be one of {', '.join(openrouter.REASONING)}")
            folder = RUNS / args.question / openrouter.run_name(args.model, args.reasoning, suffix, args.host)
            result = openrouter.ask(sent, system, parser_for(args.question), folder, args.model, args.reasoning, args.budget, args.workers, args.max_tokens, host=args.host)
        print(f"{args.question}/{folder.name}: {len(sent)} requests; {result['counts']}; cost of this run ${result['cost of this run']:.4f}"
              + (f" at list prices, {result['tokens of this run']:,} tokens" if args.via == "claude-code" else "")
              + (f"; answered by {', '.join(result['answered by'])}" if result.get("answered by") else "")
              + ("; stopped at the budget" if result["stopped at the budget"] else ""))
        for error in result["errors"]:
            print(error)
        return
    labels = gold()
    scored = [item for item in items if item["item"] in labels]
    folders = {question: [folder for folder in sorted((RUNS / question).glob("*")) if folder.is_dir() and any(folder.iterdir())] for question in (*QUESTIONS, "link")}
    runs = {question: {folder.name: openrouter.stored(folder) for folder in of_question if folder.name.endswith(prompt_mark(question))} for question, of_question in folders.items()}
    earlier = [f"{question}/{folder.name}" for question, of_question in folders.items() for folder in of_question if not folder.name.endswith(prompt_mark(question))]
    selectors, passes = runs.pop("refer"), runs.pop("name_pass")
    import op_knowledge_links
    with_address = {item["item"] for item in scored if op_knowledge_links.addresses(item["post"])}
    seen = {run: looked(scored, records) for run, records in runs["link"].items()}
    lines = [f"Written {datetime.now(timezone.utc):%Y-%m-%d %H:%M} UTC by op_knowledge_models.py score.",
             f"Benchmark: {len(scored)} comments with a label of the author, of the {len(items)} of the page; {sum(item['known']['link'] for item in scored)} of them under a post with a link, "
             f"{sum(labels[item['item']]['link'] == 'yes' for item in scored)} with a label that rests on the link.", "", "The runs"]
    for question, of_question in {**runs, "refer": selectors, "name_pass": passes}.items():
        lines += [f"  {question}/{run}: {usage_line(records, run)}" + (f"; {sum(record.get('tool uses') or 0 for record in records.values())} uses of a tool" if question == "link" else "")
                  for run, records in of_question.items()]
    if earlier:
        lines += ["  Made with another wording of the prompt and not scored here (notes.txt has their figures; prompts/tried/ has the wordings): " + ", ".join(earlier)]
    together, alone = paired(list(runs["shown"]), list(runs["username"]))
    if alone:
        lines += ["  Without a run of the other text question by the same model, reasoning and host, and not scored here: " + ", ".join(alone)]
    for shown_run, name_run in together:
        shown_records, name_records, own = runs["shown"][shown_run], runs["username"][name_run], selectors_for(shown_run, list(selectors), list(runs["link"]))
        entries = []
        for item in scored:
            name = item["known"]["name"]
            entries.append({"item": item["item"], **{field: labels[item["item"]][field] for field in ("gender", "sign", "username", "link")}, "known": item["known"],
                            "shown": ((shown_records.get(item["item"]) or {}).get("parsed") or {}).get("shown"),
                            "name": ((name_records.get(file_name(name)) or {}).get("parsed") or {}).get("username") if name else "none"})
        lines += ["", f"shown: {shown_run}", f"username: {name_run}"]
        for reading, aside in (("links set aside (a post with a link is unclear, media)", True), ("links ignored (the text alone decides)", False)):
            lines += lines_of(score(entries, aside), reading)
        for link_run, answers in seen.items():
            with_links = [{**entry, "looked": answers[entry["item"]]} for entry in entries]
            lines += lines_of(score(with_links, False, True), f"links looked at ({link_run})", True)
            for refer_run in own:
                chosen = [{**entry, "refer": ((selectors[refer_run].get(entry["item"]) or {}).get("parsed") or {}).get("refer")} for entry in with_links]
                result = score(chosen, False, True, True)
                paid = [(runs["link"][link_run].get(item) or {}).get("cost") or 0 for item in result["link requests"]]  # a run that was cut off lacks answers
                lines += lines_of(result, f"links looked at where referred ({link_run}; refer: {refer_run})", True)
                lines[-1] += f", which cost {sum(paid):.2f} US dollars in that run ({1000 * sum(paid) / max(len(paid), 1):.2f} per 1,000)"
        for refer_run in own:   # nothing is looked at: a link that is referred counts as not looked at
            chosen = [{**entry, "refer": ((selectors[refer_run].get(entry["item"]) or {}).get("parsed") or {}).get("refer"), "looked": "not_looked" if entry["item"] in with_address else None}
                      for entry in entries]
            lines += lines_of(score(chosen, False, True, True), f"links set aside where referred (nothing is looked at; refer: {refer_run})", True)
        lines += name_lines(score(entries, False))
    if passes:
        names = {item["known"]["name"]: labels[item["item"]]["username"] or "none" for item in scored if item["known"]["name"]}
        lines += ["", "The first pass over the user names (name_pass): the model only sorts out the names without any hint; the author decides about the others"]
        lines += [first_pass_line(run, first_pass(records, names)) for run, records in passes.items()]
        for run, records in runs["username"].items():   # for comparison: the precise question, used as if it were a first pass
            as_pass = {name: {"parsed": {"gendered": "no" if (record.get("parsed") or {}).get("username") == "none" else "maybe"}} for name, record in records.items() if record.get("parsed")}
            lines += [first_pass_line(f"for comparison, username/{run}", first_pass(as_pass, names))]
    (HERE / "benchmark_models.txt").write_text("\n".join(lines) + "\n")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
