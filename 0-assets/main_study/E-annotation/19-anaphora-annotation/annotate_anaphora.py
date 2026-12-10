"""Step 19, part 2: the page on which the author marks the anaphora for the original poster.

One comment per screen (../../shared/annotate.py): the post as step 13 rendered it, what the
comment answers, what the comment's writer wrote elsewhere in the discussion (other_comments()),
the comment itself, and the whole discussion on demand. In the comment the first
"OP" that means the original poster (by the author's labels of step 17) is framed and the text
before it is pale: nothing before it counts. After it, every word that can be an anaphor
(anaphora_benchmark.py) can be clicked. The author clicks those that are a third-person anaphor for
the original poster, or "none"; other expressions ("this guy") are typed, or selected in the
comment and taken over. Every click is saved at once. The page shows no answer of anybody else.

Three aids, none of which changes what a label means: the frames of the words in lines that the
writer only quotes (quoted()) are pale, as by the guide such words do not count (they can still be
clicked, and their numbers are the same); "not sure" (u) marks a comment as one to look at again;
and "your clicks" (c) lists every chosen word in its sentence.

The comments: those that the author labelled in step 17 and in which by those labels an "OP" means
the original poster (../../D-item-selection/17-op-meaning/benchmark_labels.py), that are in English
and that passed the screen of step 14, in the order of step 17's sample: the comments of step 18's
page, with the same item numbers. When step 17 is labelled further, more comments appear here by
themselves.

What is stored, in annotation/anaphora_labels.tsv (one line per comment that has a label):
- anaphora: the numbers of the clicked words in rising order ("1, 3, 4"), or 0 if there is none.
  A comment counts as annotated when this is filled;
- other: the other expressions, as they are written, separated by commas;
- unsure: "yes" if the author marked the comment as not sure, else empty (lines written before the column
  was added on 2026-12-09 lack it, which reads as empty);
- note.
The numbers mean the words of annotation/anaphora_candidates.tsv (item, number, start and end in
the comment's text with its entities resolved, word; and per item the "OP" token from which the
words count), which this script writes at each start. It refuses to start if a comment that has a
label would get other words than the file has, as that would change what the stored numbers mean.

Run: poetry run python 0-assets/main_study/E-annotation/19-anaphora-annotation/annotate_anaphora.py
"""

from __future__ import annotations

import argparse
import csv
import html
import os
import re
import sys
from pathlib import Path

import duckdb
import pyarrow.parquet as pq

HERE = Path(__file__).resolve().parent
MAIN = HERE.parents[1]
sys.path.insert(0, str(MAIN / "shared"))
import annotate  # noqa: E402
from steps import step_dir  # noqa: E402

sys.path[:0] = [str(HERE), str(step_dir("17")), str(step_dir("18"))]
import benchmark_labels  # noqa: E402
from anaphora_benchmark import places  # noqa: E402
from knowledge_benchmark import PASSED, post_part  # noqa: E402
from workbooks import clean  # noqa: E402

LABELS = HERE / "annotation" / "anaphora_labels.tsv"
CANDIDATES = HERE / "annotation" / "anaphora_candidates.tsv"
FIELDS = [
    {"name": "anaphora", "title": "Third-person anaphora for the original poster, after the first OP", "marks": True},
    {"name": "other", "title": "Other expressions for the original poster after the first OP (this guy, the girl, a first name, it), separated by commas",
     "text": True, "selection": True, "key": "a"},
    {"name": "unsure", "title": "Not sure about this comment? Mark it, to find it again (say why in the note if you like)",
     "options": [{"value": "yes", "label": "not sure", "key": "u"}]},
    {"name": "note", "title": "Note", "text": True},
]
HEADER = re.compile(r"^\[(\d+)\] (u/[^\s,]+|\[deleted\]|\[unknown\])[^\n]*?, (\d{4}-\d{2}-\d{2} \d{2}:\d{2} UTC|time unknown), reply (to [^\n]*):\n", flags=re.M)  # the line above a comment in a rendered discussion
QUOTED = re.compile(r"^[ \t]*>(?!!).*$", flags=re.M)  # a line of Reddit's markdown that quotes; ">!" opens hidden text (a spoiler), no quote


def author_of(post: str) -> tuple[str, str | None]:
    """The author of the post as the rendered post names them ("u/name (flair: ...)", or "[deleted]"), and the bare user name (None if deleted)."""
    found = re.search(r"^Author: (.*)$", post, flags=re.M)
    line = found.group(1) if found else ""
    name = re.match(r"u/([A-Za-z0-9_-]+)", line)
    return line, name.group(1) if name else None


def quoted(body: str, found: list[tuple[int, int]]) -> list[int]:
    """The numbers (from 1) of the places in `found` that stand in a line that the writer only quotes (it begins with ">")."""
    lines = [match.span() for match in QUOTED.finditer(body)]
    return [place for place, (start, _) in enumerate(found, start=1) if any(first <= start < last for first, last in lines)]


def comments_of(discussion: str) -> list[dict]:
    """The comments of a discussion as step 13 rendered it (render_discussions.py): number, author as written there ("u/name", "[deleted]"), time, what it answers, body."""
    found, comments = list(HEADER.finditer(discussion)), []
    for match, following in zip(found, found[1:] + [None]):
        rest = discussion[match.end():following.start() if following else len(discussion)]
        line = rest.split("\n", 1)[0]
        if rest.startswith("```"):   # a longer body stands between three backticks and can hold backticks itself: it ends at the last three
            body = rest[3:max(rest.rfind("```"), 3)]
        else:
            body = line[1:-1] if len(line) > 1 and line[0] == line[-1] == "`" else line
        comments.append({"number": int(match.group(1)), "author": match.group(2), "time": match.group(3), "to": match.group(4), "body": body})
    return comments


def other_comments(discussion: str, number: int) -> str:
    """What the writer of comment `number` wrote elsewhere in the rendered discussion, in its order, each with whether it is earlier or later than the comment."""
    comments = comments_of(discussion)
    own = next((comment for comment in comments if comment["number"] == number), None)
    if own is None:
        return "The comment was not found in the discussion."
    if not own["author"].startswith("u/"):
        return "The writer of the comment is deleted, so their other comments cannot be told from those of others."
    others = [comment for comment in comments if comment["author"] == own["author"] and comment["number"] != number]
    if not others:
        return "None in the discussion."
    when = lambda time: "" if "unknown" in (time, own["time"]) or time == own["time"] else (", earlier" if time < own["time"] else ", later")  # noqa: E731
    return f"{len(others)}:\n\n" + "\n\n".join(f"[{comment['number']}] {comment['time']}{when(comment['time'])}, reply {comment['to']}:\n{comment['body']}" for comment in others)


def units(text: str, place: int) -> int:
    """The place in `text` as the page counts it (in UTF-16 units, as JavaScript does; a character beyond the basic plane takes two)."""
    return len(text[:place].encode("utf-16-le")) // 2


def entry(item: dict, token: int) -> tuple[dict, list[list]]:
    """One item of the page, and its rows of the candidates file (item, token, number, start, end, word)."""
    body = html.unescape(item["body"])
    post = post_part(item["text"])
    line, name = author_of(post)
    first, found = places(body, name, token)
    target = {"title": "The comment (click the anaphora for the original poster)", "text": body, "role": "target", "marks": "anaphora",
              "spans": [[units(body, start), units(body, end)] for start, end in found], "pale": quoted(body, found)}
    if first:
        target["anchor"] = [units(body, first[0]), units(body, first[1])]
    link = f"https://www.reddit.com/r/{item['subreddit']}/comments/{item['link_id'][3:]}/_/{item['id'][3:]}/?context=3"
    page = {"id": item["item"], "meta": f"r/{item['subreddit']} · {item['month']} · post by {line or 'unknown'}", "link": link,
            "panes": [{"title": "The post", "text": clean(post)},
                      {"title": "What the comment answers", "text": clean(item["parent"])},
                      target,
                      {"title": "Other comments of the comment's writer in the discussion", "text": clean(other_comments(item["text"], item["number"]))},
                      {"title": f"The whole discussion (the comment is [{item['number']}])", "text": clean(item["text"]), "role": "folded"}]}
    return page, [[item["item"], token, place, start, end, body[start:end]] for place, (start, end) in enumerate(found, start=1)] or [[item["item"], token, 0, "", "", ""]]


def read_candidates(path: Path) -> dict[str, list[list[str]]]:
    """The rows of the candidates file per item, as text."""
    if not path.exists():
        return {}
    known: dict[str, list[list[str]]] = {}
    with path.open(newline="", encoding="utf-8") as handle:
        for row in csv.DictReader(handle, delimiter="\t"):
            known.setdefault(row["item"], []).append([row["item"], row["token"], row["number"], row["start"], row["end"], row["word"]])
    return known


def record(path: Path, rows: list[list], labelled: set[str]) -> None:
    """Write the candidates file. Raises SystemExit if an item that has a label is in the file with other words."""
    known, new = read_candidates(path), {}
    for row in rows:
        new.setdefault(row[0], []).append([str(value) for value in row])
    changed = sorted(item for item in labelled if item in known and item in new and known[item] != new[item])
    if changed:
        raise SystemExit(f"{path.name}: the words that can be clicked have changed for comments that have a label ({', '.join(changed)}). "
                         "The stored numbers would mean other words. Nothing was written.")
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(path.name + ".tmp")
    with temporary.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle, delimiter="\t", lineterminator="\n")
        writer.writerow(["item", "token", "number", "start", "end", "word"])
        writer.writerows(rows)
    os.replace(temporary, path)


def task() -> dict:
    first = benchmark_labels.passing(benchmark_labels.read())
    screened = {row[0] for row in duckdb.connect().execute(f"SELECT id FROM read_parquet('{PASSED}')").fetchall()}
    items = [item for item in pq.read_table(step_dir("17") / "data" / "benchmark" / "items.parquet").to_pylist()
             if item["item"] in first and item["id"] in screened]
    entries = [entry(item, first[item["item"]]) for item in items]
    labelled = {item for item, values in annotate.read_labels(LABELS, FIELDS).items() if values["anaphora"]}
    record(CANDIDATES, [row for _, rows in entries for row in rows], labelled)
    return {"title": "Step 19: the anaphora for OP", "guide": (HERE / "guide.txt").read_text(), "fields": FIELDS, "labels": str(LABELS),
            "items": [page for page, _ in entries]}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--port", type=int, default=annotate.PORT)
    parser.add_argument("--no-browser", action="store_true", help="do not open the page; only print its address")
    args = parser.parse_args()
    annotate.serve(task(), args.port, not args.no_browser)


if __name__ == "__main__":
    main()
