"""Step 18, part 1: the words of a comment that can be an anaphor for the original poster.

What counts is decided by the author (../../decisions_taken.txt, "What the study counts"): the
third-person anaphora for the original poster that follow the first "OP" of the comment that means
the original poster. They are pronouns, a repeated "OP", the user name of the post's author and
other expressions ("this guy").

So that nobody has to type words and no occurrence is overlooked, the words that can be such an
anaphor are found by patterns (candidate) and numbered, and whoever annotates, the author or a
language model, says which of the numbered words are one. Numbered are, after the first "OP" token
of the comment that means the original poster: the forms of he, she and they, their double forms
("he or she", "s/he", "him/her"), every further "OP" in any spelling of capitals, and the user name
of the post's author with or without "u/". The numbering is a list of places to look at, not a
judgment: most numbered words refer to somebody else. Expressions that cannot be listed beforehand
(nouns, names, "it") are given apart.

places() gives the places of these words in a comment; numbered() writes them into the text
([[OP]] for the first "OP", [1:he], [2:OP], ...). annotate_anaphora.py shows them on the page on
which the author labels. Until 2026-12-04 this script wrote a workbook for that
(annotation/anaphora_benchmark.xlsx); the author had entered nothing in it, and it was removed
when the page was built.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
MAIN = HERE.parents[1]
sys.path.insert(0, str(MAIN / "shared"))
from steps import step_dir  # noqa: E402

sys.path.insert(0, str(step_dir("16")))
from op_sense import OP  # noqa: E402

DELETED = (None, "", "[deleted]")
DOUBLE = (r"\(s\)he|s/he|he\s*/\s*she(?:\s*/\s*they)?|she\s*/\s*he|he\s+or\s+she|she\s+or\s+he|him\s*/\s*her|her\s*/\s*him|"
          r"him\s+or\s+her|her\s+or\s+him|his\s*/\s*hers?|her\s*/\s*his|his\s+or\s+hers?|her\s+or\s+his|himself\s*(?:/|or)\s*herself")
SINGLE = r"he|him|his|himself|she|her|hers|herself|they|them|their|theirs|themself|themselves"


def candidate(author: str | None) -> re.Pattern:
    """The words that can be an anaphor for the post's author: the user name first, then double forms, single pronouns, "OP"."""
    name = [] if author in DELETED else [rf"(?:/?u/)?{re.escape(author)}"]
    return re.compile(r"(?<![A-Za-z0-9_])(?i:" + "|".join(name + [DOUBLE, SINGLE, "op"]) + r")(?![A-Za-z0-9_])")


def places(body: str, author: str | None, token: int = 1) -> tuple[tuple[int, int] | None, list[tuple[int, int]]]:
    """Where the "OP" token number `token` stands in the comment (the first that means the original poster), and where the
    candidates after it stand, in their order: (start, end) in `body`. (None, []) if the comment has no such token."""
    tokens = list(OP.finditer(body))
    if len(tokens) < token:
        return None, []
    first = tokens[token - 1]
    return first.span(), [match.span() for match in candidate(author).finditer(body, first.end())]


def numbered(body: str, author: str | None, token: int = 1) -> tuple[str, list[str]]:
    """The comment with its "OP" token number `token` as [[OP]] and the candidates after it as [1:word], [2:word], ...; and the candidates."""
    first, found = places(body, author, token)
    if first is None:
        return body, []
    text, at = body[:first[0]] + "[[OP]]", first[1]
    for place, (start, end) in enumerate(found, start=1):
        text += body[at:start] + f"[{place}:{body[start:end]}]"
        at = end
    return text + body[at:], [body[start:end] for start, end in found]
