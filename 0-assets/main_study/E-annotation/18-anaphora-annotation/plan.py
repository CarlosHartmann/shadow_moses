"""Step 18, pilot, part 5: how much data a full annotation would yield, what it could show, and what it would cost.

Part of the pilot of 2026-11-30, which was made before the decisions of 2026-12-01 (../../decisions_taken.txt;
notes.txt, "State"): it also holds comments without "OP", asks whether OP is spoken to, and counts only
pronouns as references. It is kept as the record of what was tested.
Its figures are those of the earlier definition and are not a plan for the study as it is now defined.

Nothing here is a result of the study. The script combines
- the counts of target comments (data/pilot/target_comments_2026-11-30.parquet: the table of
  ../../D-item-selection/14-moderation-filter/comments_with_op.py as it was at commit bb30dd3, when it was called target_comments.py, with the comments without "OP"), and
- rates from the pilot's reference annotation (annotation/pilot_reference.jsonl, score.py reference): how often
  a target comment holds a third-person pronoun for the post's author. The rates are taken over the whole
  pilot sample, never per group.
From these it estimates, per group and for the comparisons the study wants (group against group, displayed
against undisclosed, L1 against L2, earlier against later years), how many comments with a pronoun for OP there
will be, and the smallest difference in the share of "they" that such numbers can show.

How the smallest difference is computed
- A comment with a pronoun for OP is one observation: "they" or not. The pilot gives the overall share p.
- Comments of one user are not independent. With an intraclass correlation rho, m comments of a user count as
  m / (1 + (m - 1) * rho) independent ones; the effective number of a cell is the sum of that over its users.
  rho is not known before the annotation: the table is given for RHOS.
- The smallest difference between two cells with effective numbers n1 and n2 that a two-sided test at 5% finds
  with a power of 80% is (1.96 + 0.84) * sqrt(p * (1 - p) * (1 / n1 + 1 / n2)).
It is a planning figure: a model with random effects for users and subreddits and a cap on each subreddit's
share (the analysis that is planned) will have somewhat less power, more data in a cell somewhat more.

The cost is given for two designs. Only comments with a third-person pronoun are sent (a comment without one
cannot hold a pronoun for OP). As the pilot tested it: one request per such comment, at the cost per item that
the pilot measured (--measured). Not tested: one request per discussion for all its target comments, which
sends each text once; for that the tokens are estimated from the length of the texts (--tokens-per-character,
--guide-tokens and --answer-tokens, all read off pilot_models.txt) and priced with --prices.

Writes plan.txt.
Run: poetry run python 0-assets/main_study/E-annotation/18-anaphora-annotation/plan.py
"""

from __future__ import annotations

import argparse
import html
import json
import math
import re
import sys
from pathlib import Path

import duckdb
import pyarrow.parquet as pq

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from score import REFERENCE, bag, kind_of, read_lines  # noqa: E402

# Forms of the third-person pronouns that can stand for one person. "s/he", "he/she", "(s)he" and "he or she"
# contain "he" or "she" as words and are found by them.
PRONOUNS = {
    "he": r"(?i)\b(he|him|his|himself)\b",
    "she": r"(?i)\b(she|her|hers|herself)\b",
    "they": r"(?i)\b(they|them|their|theirs|themself|themselves)\b",
}

MAIN = HERE.parents[1]
sys.path.insert(0, str(MAIN / "shared"))
from steps import step_dir  # noqa: E402

WORK = step_dir("13") / "work"
RHOS = (0.0, 0.1, 0.3)
Z = 1.96 + 0.84
DISPLAY_START = "2015-06"  # step 12: the flair on a comment can be trusted from June 2015 on
GROUPS = ("gender_female", "gender_male", "age_young", "age_old", "age_Z", "age_millennial", "age_X", "age_boomer",
          "political_conservative", "political_progressive", "gender_political_conservative", "gender_political_progressive")
PAIRS = (("gender_female", "gender_male"), ("age_young", "age_old"), ("age_Z", "age_millennial"), ("age_millennial", "age_X"),
         ("age_X", "age_boomer"), ("political_conservative", "political_progressive"),
         ("gender_political_conservative", "gender_political_progressive"))
FAMILY = {"gender_female": "gender", "gender_male": "gender", "political_conservative": "political", "political_progressive": "political",
          "gender_political_conservative": "gender_political", "gender_political_progressive": "gender_political"}


def wilson(hits: int, total: int) -> tuple[float, float]:
    if not total:
        return 0.0, 0.0
    share, z = hits / total, 1.96
    centre, spread = share + z * z / (2 * total), z * math.sqrt(share * (1 - share) / total + z * z / (4 * total * total))
    return (centre - spread) / (1 + z * z / total), (centre + spread) / (1 + z * z / total)


def rate_line(name: str, hits: int, total: int) -> str:
    low, high = wilson(hits, total)
    return f"{name}: {hits} of {total} ({hits / total:.3f}; 95% interval {low:.3f} to {high:.3f})" if total else f"{name}: none"


def pilot_rates() -> tuple[dict[str, float], list[str]]:
    """The rates of the pilot that the plan uses, and the lines that report them."""
    gold = read_lines([REFERENCE])
    items = pq.read_table(HERE / "data" / "pilot" / "items.parquet", columns=["item", "stratum", "body"]).to_pylist()
    candidate = lambda body: any(re.search(pattern, html.unescape(body)) for pattern in PRONOUNS.values())  # noqa: E731
    cells = {"op": [0, 0], "pronoun": [0, 0]}  # among the comments with a third-person pronoun: [with a pronoun for OP, all]
    missed, kinds, known = 0, [], []
    for item in items:
        if item["item"] not in gold:
            continue
        answer = gold[item["item"]]
        pronouns = bag(answer)
        usable = bool(pronouns) and (item["stratum"] == "pronoun" or "poster" in answer["op"] or not answer["op"])
        if candidate(item["body"]):
            cells[item["stratum"]][1] += 1
            cells[item["stratum"]][0] += usable
        elif pronouns:
            missed += 1
        if usable:
            kinds.append(kind_of(pronouns))
            known.append(answer["gender"])
    they = sum(kind == "they" for kind in kinds)
    single = sum(kind in ("he", "she", "they") for kind in kinds)
    with_op = sum(item["stratum"] == "op" and item["item"] in gold for item in items)
    poster = sum(item["stratum"] == "op" and item["item"] in gold and "poster" in gold[item["item"]]["op"] for item in items)
    rates = {"op": cells["op"][0] / cells["op"][1], "pronoun": cells["pronoun"][0] / cells["pronoun"][1], "they": they / single}
    lines = ["Rates from the pilot's reference annotation (whole sample, not per group)",
             rate_line("Comments with 'OP' in which at least one 'OP' means the post's author", poster, with_op),
             rate_line("Comments with 'OP' and a third-person pronoun that hold a pronoun for the post's author", *cells["op"]),
             rate_line("Comments without 'OP' and with a third-person pronoun that hold one", *cells["pronoun"]),
             f"Comments with a pronoun for the post's author that the word filter (he, she, they forms) would not have sent: {missed}",
             "Kind of pronoun in those comments: " + ", ".join(f"{kind} {kinds.count(kind)}" for kind in sorted(set(kinds), key=lambda k: (-kinds.count(k), k))),
             rate_line("Share of 'they' among the comments with one kind of pronoun (he, she or they)", they, single),
             "What the writer could know of the author's gender, in those comments: "
             + ", ".join(f"{gender} {known.count(gender)}" for gender in sorted(set(known), key=lambda g: (-known.count(g), g))),
             "Kind of pronoun by what the writer could know (stated: male, female or other; a description of the 109 pilot comments, "
             "too few for a result):"]
    for state, members in (("stated", ("male", "female", "other")), ("unclear (weak signs only)", ("unclear",)), ("unknown", ("unknown",))):
        here = [kind for kind, gender in zip(kinds, known) if gender in members]
        lines.append(f"  {state}: " + (", ".join(f"{kind} {here.count(kind)}" for kind in sorted(set(here), key=lambda k: (-here.count(k), k))) or "none"))
    return rates, lines


def effective(con: duckdb.DuckDBPyConnection, where: str, rho: float) -> tuple[int, float, float]:
    """(users, expected comments with a pronoun for OP, effective number) of the target comments that fit `where`."""
    return con.execute(f"""SELECT count(*), coalesce(sum(m), 0), coalesce(sum(m / (1 + greatest(m - 1, 0) * {rho})), 0)
                           FROM (SELECT author, sum(expected) AS m FROM candidates WHERE {where} GROUP BY author)""").fetchone()


def smallest(first: float, second: float, share: float) -> str:
    return f"{Z * math.sqrt(share * (1 - share) * (1 / first + 1 / second)):.3f}" if first > 0 and second > 0 else "-"


def cell(con: duckdb.DuckDBPyConnection, where: str) -> tuple[str, list[float]]:
    users, expected, _ = effective(con, where, 0.0)
    return f"{users:,}\t{expected:,.0f}", [effective(con, where, rho)[2] for rho in RHOS]


def contrast(con: duckdb.DuckDBPyConnection, name: str, first: str, second: str, share: float) -> str:
    (text_1, n_1), (text_2, n_2) = cell(con, first), cell(con, second)
    return f"{name}\t{text_1}\t{text_2}\t" + "\t".join(smallest(a, b, share) for a, b in zip(n_1, n_2))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--tokens-per-character", type=float, default=0.27, help="measured on the pilot runs (pilot_models.txt)")
    parser.add_argument("--guide-tokens", type=int, default=1250, help="the system message (guide and answer format)")
    parser.add_argument("--answer-tokens", type=int, default=60, help="per target comment, for a model that answers without reasoning")
    parser.add_argument("--prices", default="0.10:0.50:0.01,0.05:0.25:0.005",
                        help="input:output:cached input, US dollars per million tokens; several separated by commas")
    parser.add_argument("--measured", default="", help="NAME:DOLLARS per 1,000 pilot items (pilot_models.txt), several separated by commas: "
                                                       "the cost of the design that the pilot tested, one request per target comment")
    args = parser.parse_args()
    rates, lines = pilot_rates()
    con = duckdb.connect()
    in_group = lambda group: f"list_contains(groups, '{group}')"  # noqa: E731
    con.execute(f"""CREATE TABLE candidates AS
        SELECT author, groups, layer_groups, language, shown, group_subreddit, any_flair, month, with_op, discussion_ids,
               CASE WHEN with_op THEN {rates['op']} ELSE {rates['pronoun']} END AS expected
        FROM read_parquet('{HERE / 'data' / 'pilot' / 'target_comments_2026-11-30.parquet'}') WHERE he OR she OR they""")
    share = rates["they"]
    head = "\tusers\texpected comments\tusers\texpected comments\t" + "\t".join(f"smallest difference, rho {rho}" for rho in RHOS)
    lines += ["", f"Expected comments with a pronoun for the post's author, and the smallest difference in the share of 'they' that can be found "
                  f"(share in the pilot {share:.2f}; two-sided 5%, power 80%)",
              "", "Per column of the table of comments (all years): users with a candidate comment, expected comments, effective numbers",
              "column\tusers\texpected comments\t" + "\t".join(f"effective, rho {rho}" for rho in RHOS)]
    columns = [(group, in_group(group)) for group in GROUPS]
    columns += [("baseline", in_group("baseline")), ("baseline, nothing known", f"{in_group('baseline')} AND len(layer_groups) = 0"),
                ("known, not shown: gender_female", "list_contains(layer_groups, 'gender_female') AND NOT list_contains(groups, 'gender_female') AND NOT list_contains(groups, 'gender_male')"),
                ("known, not shown: gender_male", "list_contains(layer_groups, 'gender_male') AND NOT list_contains(groups, 'gender_female') AND NOT list_contains(groups, 'gender_male')")]
    for name, where in columns:
        text, numbers = cell(con, where)
        lines.append(f"{name}\t{text}\t" + "\t".join(f"{number:,.0f}" for number in numbers))
    lines += ["", "Group against group (first / second)", "comparison" + head]
    for first, second in PAIRS:
        lines.append(contrast(con, f"{first} / {second}", in_group(first), in_group(second), share))
    lines += ["", f"Displayed against undisclosed, within a group, from {DISPLAY_START} on (step 12): level 1 = the comment carries the flair; "
                  "level 2 = a subreddit on none of step 3a's lists and no flair at all on the comment", "group" + head]
    for group in GROUPS:
        family = FAMILY.get(group, "age")
        base = f"{in_group(group)} AND month >= '{DISPLAY_START}'"
        lines.append(contrast(con, group, f"{base} AND list_contains(shown, '{family}')",
                              f"{base} AND NOT group_subreddit AND NOT any_flair", share))
    lines += ["", "The same, only users who have comments of both levels (a comparison within users)", "group" + head]
    for group in GROUPS:
        family = FAMILY.get(group, "age")
        base = f"{in_group(group)} AND month >= '{DISPLAY_START}'"
        first, second = f"{base} AND list_contains(shown, '{family}')", f"{base} AND NOT group_subreddit AND NOT any_flair"
        both = f"author IN (SELECT author FROM candidates WHERE {first} INTERSECT SELECT author FROM candidates WHERE {second})"
        lines.append(contrast(con, group, f"{first} AND {both}", f"{second} AND {both}", share))
    lines += ["", "L1 against L2 (labels of step 8; users without a label are in neither), within a column", "column" + head]
    for name, where in columns:
        lines.append(contrast(con, name, f"{where} AND language = 'L1'", f"{where} AND language = 'L2'", share))
    lines += ["", "Earlier against later years, within a column: 2010-2013 / 2016-2021 (the rise that the hypotheses expect lies between)",
              "column" + head]
    for name, where in columns:
        lines.append(contrast(con, name, f"{where} AND month < '2014-01'", f"{where} AND month >= '2016-01'", share))
    lines += ["", "One year against the next, within a column: the smallest difference between two years that each have as many comments "
                  "as this year (rho 0.1)", "column\t" + "\t".join(map(str, range(2010, 2022)))]
    for name, where in columns:
        numbers = [effective(con, f"{where} AND substr(month, 1, 4) = '{year}'", 0.1)[2] for year in range(2010, 2022)]
        lines.append(f"{name}\t" + "\t".join(smallest(number, number, share) for number in numbers))
    lines += ["", "Three factors at once: group, display level and language (from June 2015; rho 0.1): expected comments of the smallest "
                  "of the four cells, and the smallest difference between two cells of that size", "group\tsmallest cell\tusers\texpected comments\tsmallest difference"]
    for group in GROUPS:
        family = FAMILY.get(group, "age")
        base = f"{in_group(group)} AND month >= '{DISPLAY_START}'"
        cells = {f"level {level}, {language}": effective(con, f"{base} AND {place} AND language = '{language}'", 0.1)
                 for level, place in ((1, f"list_contains(shown, '{family}')"), (2, "NOT group_subreddit AND NOT any_flair"))
                 for language in ("L1", "L2")}
        name, (users, expected, number) = min(cells.items(), key=lambda pair: pair[1][2])
        lines.append(f"{group}\t{name}\t{users:,}\t{expected:,.0f}\t{smallest(number, number, share)}")
    # Cost: one request per discussion with a candidate comment.
    con.execute(f"CREATE TABLE texts AS SELECT discussion_id, length(text) AS chars FROM read_parquet('{WORK / 'discussions' / 'part-*.parquet'}')")
    measured = [entry.split(":") for entry in args.measured.split(",") if entry]
    lines += ["", "What a full annotation would cost, in US dollars",
              "As tested in the pilot: one request per target comment with a third-person pronoun, at the cost per item measured there "
              "(without the discount of batch processing, which roughly halves it where a provider offers it).",
              "Not tested: one request per discussion, answering for all its target comments at once. Assumed for it: "
              f"{args.tokens_per_character} tokens per character of text, {args.guide_tokens:,} tokens of guide per request (cached after the "
              f"first), {args.answer_tokens} answer tokens per target comment; prices as input:output:cached input per million tokens.",
              "scope\tdiscussions\ttarget comments\t" + "\t".join(f"per target comment, {name}" for name, _ in measured)
              + "\tmillion tokens of text\tmillion tokens of guide\tmillion answer tokens\t"
              + "\t".join(f"per discussion, at {price}" for price in args.prices.split(","))]
    scopes = [("every target comment with a pronoun", "true"),
              ("users of a flair group", "NOT list_contains(groups, 'baseline')"),
              ("users of a flair group or with a group in the statement layer", "NOT list_contains(groups, 'baseline') OR len(layer_groups) > 0"),
              ("baseline users with nothing known", "list_contains(groups, 'baseline') AND len(layer_groups) = 0"),
              ("only comments with 'OP'", "with_op")]
    for name, where in scopes:
        discussions, targets, chars = con.execute(f"""
            SELECT count(*), sum(n), sum(chars) FROM (SELECT d AS discussion_id, count(*) AS n
                  FROM (SELECT unnest(discussion_ids) AS d FROM candidates WHERE {where}) GROUP BY 1) JOIN texts USING (discussion_id)""").fetchone()
        text, guide, answers = chars * args.tokens_per_character / 1e6, discussions * args.guide_tokens / 1e6, targets * args.answer_tokens / 1e6
        costs = []
        for price in args.prices.split(","):
            fresh, out, cached = map(float, price.split(":"))
            costs.append(f"{text * fresh + guide * cached + answers * out:,.0f}")
        tested = "".join(f"{targets * float(dollars) / 1000:,.0f}\t" for _, dollars in measured)
        lines.append(f"{name}\t{discussions:,}\t{int(targets):,}\t{tested}{text:,.0f}\t{guide:,.0f}\t{answers:,.0f}\t" + "\t".join(costs))
    (HERE / "plan.txt").write_text("\n".join(lines) + "\n")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
