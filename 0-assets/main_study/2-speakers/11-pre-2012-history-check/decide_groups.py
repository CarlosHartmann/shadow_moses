"""Step 11, part 3: decide the groups of the checked users from the evidence in their histories.

Reads data/evidence/ (find_evidence.py), ../10-discussion-users/pre2012_rule_users.tsv (the users
to check and the group that the pre-2012 subreddit rule suggested) and
../10-discussion-users/data/user_groups.parquet (the groups the users have). The result shows what
the pre-2012 subreddit rule was worth; it is not added to the table of the groups, which stays
step 10's (notes.txt). The rules are described in notes.txt; in short:
- A relevant flair anywhere in the history counts as in step 10.
- Statements of the user about themselves count if two or more comments say the same and (almost)
  none say the opposite. One statement is enough only for an age group, if it is explicit
  ("I'm 30 years old", "I was born in 1985") and lies within one generation.
  The group that the subreddit rule had suggested plays no part in the decision.
- A group that contradicts another one of the same family leaves the user in neither.

Writes
- data/history_groups.parquet (gitignored): one row per checked user, with the groups, what each
  rests on, the groups among them that the user does not have in step 10's table (groups_added),
  and the counts of statements;
- conflicts.tsv and summary.txt.

Run: poetry run python 0-assets/main_study/2-speakers/11-pre-2012-history-check/decide_groups.py
"""

from __future__ import annotations

import argparse
import csv
import re
import sys
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path

import pyarrow as pa
import pyarrow.parquet as pq

HERE = Path(__file__).resolve().parent
MAIN = HERE.parents[1]
sys.path.insert(0, str(MAIN / "shared"))
from steps import step_dir  # noqa: E402
sys.path.insert(0, str(step_dir("10")))
import discussion_users as step10  # noqa: E402
from discussion_users import grouping  # noqa: E402

DATA = HERE / "data"
RULE_USERS = step_dir("10") / "pre2012_rule_users.tsv"
STEP10_TABLE = step_dir("10") / "data" / "user_groups.parquet"
MIN_STATEMENTS = 2          # comments that must say the same
DOMINANCE = 5               # gender: at least this many statements for every statement of the other gender
POLITICAL_DOMINANCE = 10    # the same for the political groups
AGE_SHARE = 0.75            # age: the share of the age statements that must agree on a birth year
SAME_LINE = 30              # letters and digits around a match that must be the same for a repeated line
FLAIR, STATEMENTS, ONE_STATEMENT = "flair", "statements", "one statement"
# The age statements that are enough alone. "I'm 57" and "I just turned 15" are also said of levels and ranks in games.
EXPLICIT_AGE = {"age_years_old", "age_a_year_old", "age_born", "age_born_decade", "age_in_my", "age_code", "age_generation"}


def statement_key(row: dict) -> str | None:
    """What a repeated line is known by: the match and the text around it, if there is enough of that text."""
    context = row.get("context") or ""
    start, end = context.find("⟦"), context.find("⟧")
    if start < 0 or end < 0:
        return None
    before, match, after = (re.sub(r"[^a-z0-9]", "", part.lower()) for part in (context[:start], context[start:end], context[end:]))
    if len(before[-60:]) + len(after[:60]) < SAME_LINE:  # "I'm 20." can be the whole of many comments
        return None
    return f"{before[-60:]}|{match}|{after[:60]}"


def collapse_repeats(rows: list[dict]) -> list[dict]:
    """A line that a user posts again word for word is one statement: its later copies get the name of the first."""
    first, collapsed = {}, []
    for row in sorted(rows, key=lambda row: (row.get("created_utc") or 0, row["name"])):
        key = statement_key(row) if row["family"] != "flair" else None
        name = first.setdefault((row["family"], row["value"], key), row["name"]) if key else row["name"]
        collapsed.append(row if name == row["name"] else {**row, "name": name})
    return collapsed


def texts_by_claim(rows: list[dict]) -> dict[tuple[str, str], set[str]]:
    """(family, value) -> the comments and submissions that make the claim."""
    texts = defaultdict(set)
    for row in rows:
        if row["family"] != "flair":
            texts[(row["family"], row["value"])].add(row["name"])
    return texts


def enough(for_it: int, against: int, dominance: int) -> bool:
    """Whether statements settle a group: enough comments say it, and none or very few say the opposite."""
    return for_it >= MIN_STATEMENTS and for_it >= dominance * against


def birth_years(ranges: list[tuple[int, int]], minimum: int = MIN_STATEMENTS) -> tuple[int, int] | None:
    """The birth years that most age statements agree on, if enough of them do and no other years tie."""
    if not ranges:
        return None
    first, last = min(lo for lo, _hi in ranges), max(hi for _lo, hi in ranges)
    support = [sum(lo <= year <= hi for lo, hi in ranges) for year in range(first, last + 1)]
    best = max(support)
    if best < minimum or best < AGE_SHARE * len(ranges):
        return None
    years = [first + index for index, count in enumerate(support) if count == best]
    if years[-1] - years[0] + 1 != len(years):  # two separate spans with the same support
        return None
    return years[0], years[-1]


def statement_groups(rows: list[dict]) -> tuple[dict[str, str], tuple[int, int] | None, Counter, str | None]:
    """What a user's statements give: group -> basis, the birth-year range, the counts, and the basis of the range."""
    rows = collapse_repeats(rows)
    texts = texts_by_claim(rows)
    count = Counter({f"{family}:{value}": len(names) for (family, value), names in texts.items() if family != "age"})
    groups: dict[str, str] = {}
    fem = texts[("trans", "trans_fem")] | texts[("trans", "amab")]
    masc = texts[("trans", "trans_masc")] | texts[("trans", "afab")]
    trans = fem | masc | texts[("trans", "nonbinary")] | texts[("trans", "trans")]
    male, female = len(texts[("gender", "male")]), len(texts[("gender", "female")])
    # "I'm cis" speaks against being trans if it is said after the first statement of being trans; before it, the user
    # may not have come out yet.
    said = lambda row: row.get("created_utc") or 0  # noqa: E731
    first_trans = min((said(row) for row in rows if row["family"] == "trans" and row["value"] != "cis"), default=None)
    cis_after = {row["name"] for row in rows if row["family"] == "trans" and row["value"] == "cis"
                 and first_trans is not None and said(row) >= first_trans}
    is_trans = len(trans) >= MIN_STATEMENTS and len(trans) >= DOMINANCE * len(cis_after)
    # Both said often ("a cisgender woman with a transsexual body"): neither trans nor a gender is settled.
    contested = len(trans) >= MIN_STATEMENTS and not is_trans and len(cis_after) < DOMINANCE * len(trans)
    if is_trans:
        groups["gender_political_progressive"] = STATEMENTS
        if len(masc) >= max(1, DOMINANCE * len(fem)):  # trans men and non-binary people assigned female: socialized as female
            groups["gender_female"] = STATEMENTS
    elif not contested:
        for group, own, other in (("gender_male", male, female), ("gender_female", female, male)):
            if trans and own < DOMINANCE:  # one statement of being trans: left open, unless it is a stray among many
                continue
            if enough(own, other, DOMINANCE):
                groups[group] = STATEMENTS
    conservative, progressive = len(texts[("political", "conservative")]), len(texts[("political", "progressive")])
    for group, own, other in (("political_conservative", conservative, progressive),
                              ("political_progressive", progressive, conservative)):
        if enough(own, other, POLITICAL_DOMINANCE):
            groups[group] = STATEMENTS
    anti = len(texts[("gender_political", "conservative")])  # not for those who call themselves feminists as often
    if anti >= MIN_STATEMENTS and not is_trans and anti > len(texts[("political", "feminist")]):
        groups["gender_political_conservative"] = STATEMENTS
    by_text = defaultdict(list)
    for row in rows:
        if row["family"] == "age":
            by_text[row["name"]].append((row["birth_lo"], row["birth_hi"]))
    count["age"] = len(by_text)
    if len(by_text) == 1:  # one comment: enough if it is explicit; the years that all it says about the age agree on
        ranges = {(row["birth_lo"], row["birth_hi"]) for row in rows if row["family"] == "age"}
        low, high = max(lo for lo, _hi in ranges), min(hi for _lo, hi in ranges)
        explicit = any(row["rule"] in EXPLICIT_AGE for row in rows if row["family"] == "age")
        settled = low <= high and any(first <= low and high <= last  # low > high: the comment contradicts itself
                                      for _name, first, last in step10.group_by_generation.GENERATIONS)
        return groups, (low, high) if explicit and settled else None, count, ONE_STATEMENT
    return groups, birth_years([birth for births in by_text.values() for birth in sorted(set(births))]), count, STATEMENTS


def flair_groups(rows: list[dict]) -> tuple[list[str], tuple[int, int] | None, list[tuple[str, str]]]:
    """The groups that the flairs in a user's history give, by the rules of step 10."""
    flairs = [row for row in rows if row["family"] == "flair"]
    admitted = {row["value"] for row in flairs}
    ranges = {(row["birth_lo"], row["birth_hi"]) for row in flairs if row["birth_lo"] is not None}
    groups, _lost, birth, conflicts = step10.further_groups(set(), admitted, ranges)
    return groups, birth, conflicts


def history_groups(rows: list[dict]) -> dict:
    """Everything this step decides about one user from their history."""
    by_flair, flair_birth, conflicts = flair_groups(rows)
    by_statement, stated_birth, count, birth_basis = statement_groups(rows)
    groups = {group: FLAIR for group in by_flair if not group.startswith("age_")}
    for family, members in step10.FAMILIES.items():
        flair, stated = set(groups) & set(members), set(by_statement) & set(members)
        if flair and stated and flair != stated:
            conflicts.append((family, f"flair for {', '.join(sorted(flair))}, statements for {', '.join(sorted(stated))}"))
            for group in flair:
                del groups[group]
        elif len(stated) == len(members):
            conflicts.append((family, "statements for both groups"))
        else:
            for group in stated - flair:
                groups[group] = by_statement[group]
    if "gender_political_progressive" in by_statement:  # gender_male: cis men only; gender_female: not trans women
        for group in [group for group in step10.FAMILIES["gender"] if groups.get(group) == FLAIR and group not in by_statement]:
            conflicts.append(("gender", f"flair for {group}, statements of being trans"))
            del groups[group]
    birth = None
    if (flair_birth and stated_birth and (flair_birth[0] > stated_birth[1] or stated_birth[0] > flair_birth[1])
            and step10.age_groups({flair_birth})[0] != step10.age_groups({stated_birth})[0]):  # different years and groups
        conflicts.append(("age", f"flairs say {flair_birth[0]}-{flair_birth[1]}, statements {stated_birth[0]}-{stated_birth[1]}"))
    elif flair_birth or stated_birth:
        birth = flair_birth or stated_birth
        for group in step10.age_groups({birth})[0]:
            groups[group] = FLAIR if flair_birth else birth_basis
    return {"groups": groups, "birth": birth, "conflicts": conflicts, "count": count}


def merge(own: set[str], found: dict[str, str]) -> tuple[list[str], list[str], list[tuple[str, str]]]:
    """Add the groups of this step to the groups a user has: the groups to add, to take away, and the conflicts."""
    add, lose, conflicts = set(found) - own, set(), []
    for family, members in step10.FAMILIES.items():
        fresh, held = add & set(members), own & set(members)
        if fresh and held:
            conflicts.append((family, f"loses {', '.join(sorted(held))}: the history says {', '.join(sorted(fresh))}"))
            add -= fresh
            lose |= held
    if any(group.startswith("age_") for group in own):  # an age group is not compared with the history
        add = {group for group in add if not group.startswith("age_")}
    return sorted(add), sorted(lose), conflicts


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--data", type=Path, default=DATA)
    parser.add_argument("--out", type=Path, default=HERE)
    args = parser.parse_args()
    with open(RULE_USERS, encoding="utf-8", newline="") as handle:
        listed = list(csv.DictReader(handle, delimiter="\t", quoting=csv.QUOTE_NONE))
    suggested = defaultdict(set)
    for row in listed:
        suggested[row["author"]].add(row["group"])
    evidence = defaultdict(list)
    for row in pq.read_table(args.data / "evidence" / "claims.parquet").to_pylist():
        evidence[row["author"]].append(row)
    history = {row["author"]: row for row in pq.read_table(args.data / "evidence" / "users.parquet").to_pylist()}
    table = {row["author"]: row for row in pq.read_table(STEP10_TABLE).to_pylist()}

    decided, conflicts, final = [], [], {}  # final: author -> the groups of step 10 with those found here
    for author in sorted(suggested):
        if author not in history:
            continue
        result = history_groups(evidence.get(author, []))
        conflicts += [(author, family, text) for family, text in result["conflicts"]]
        current = table.get(author)
        own = set(current["groups"]) - {"baseline"} if current else set()
        added, lost, problems = merge(own, result["groups"])
        conflicts += [(author, family, text) for family, text in problems]
        final[author] = (own - set(lost)) | set(added)
        decided.append({"author": author, "suggested": sorted(suggested[author]), "groups": sorted(result["groups"]),
                        "basis": [f"{group}: {basis}" for group, basis in sorted(result["groups"].items())],
                        "birth_lo": result["birth"][0] if result["birth"] else None,
                        "birth_hi": result["birth"][1] if result["birth"] else None,
                        "groups_added": added, "groups_lost": lost,
                        "statements": [f"{key} {n}" for key, n in sorted(result["count"].items()) if n],
                        "items": history[author]["comments"] + history[author]["submissions"]})

    (args.data).mkdir(parents=True, exist_ok=True)
    pq.write_table(pa.Table.from_pylist(decided, schema=pa.schema([
        ("author", pa.string()), ("suggested", pa.list_(pa.string())), ("groups", pa.list_(pa.string())),
        ("basis", pa.list_(pa.string())), ("birth_lo", pa.int32()), ("birth_hi", pa.int32()),
        ("groups_added", pa.list_(pa.string())), ("groups_lost", pa.list_(pa.string())),
        ("statements", pa.list_(pa.string())), ("items", pa.int64())])), args.data / "history_groups.parquet", compression="zstd")
    with open(args.out / "conflicts.tsv", "w", encoding="utf-8") as handle:
        handle.write("author\tfamily\tconflict\n")
        handle.writelines("\t".join(conflict) + "\n" for conflict in sorted(conflicts))

    checked = len(decided)
    lines = [f"Run of {datetime.now(timezone.utc):%Y-%m-%d %H:%M} UTC.",
             f"Users listed by step 10: {len(suggested):,}; with a history (those who also wrote a comment with 'OP'): {checked:,}, "
             f"with {sum(row['items'] for row in decided):,} comments and submissions.",
             f"Users whose history gives a group that they do not have in step 10's table: "
             f"{sum(1 for row in decided if row['groups_added']):,}; whose history contradicts a group they have: "
             f"{sum(1 for row in decided if row['groups_lost']):,}. Conflicts: {len(conflicts):,} (conflicts.tsv).",
             "These groups are not added to the table of the groups (notes.txt).", "",
             "Groups found that the users do not have in step 10's table, by what they rest on",
             "group\tflair in the history\ttwo or more statements\tone statement\tall"
             "\tof them: the group the subreddit rule had suggested"]
    by_group = defaultdict(Counter)
    for row in decided:
        basis = dict(item.split(": ") for item in row["basis"])
        for group in row["groups_added"]:
            by_group[group][basis[group]] += 1
            by_group[group]["suggested"] += group in row["suggested"]
    for group in sorted(by_group):
        cell = by_group[group]
        lines.append(f"{group}\t{cell[FLAIR]:,}\t{cell[STATEMENTS]:,}\t{cell[ONE_STATEMENT]:,}"
                     f"\t{cell[FLAIR] + cell[STATEMENTS] + cell[ONE_STATEMENT]:,}\t{cell['suggested']:,}")
    lines += ["", "What became of the group that the subreddit rule had suggested",
              "group\tusers checked\tconfirmed here\tthe other group of the family instead\tneither"]
    family_of = {group: set(members) for members in step10.FAMILIES.values() for group in members}
    outcome = defaultdict(Counter)
    for row in decided:
        groups = final[row["author"]]
        for group in row["suggested"]:
            other = family_of[group] - {group}
            outcome[group]["confirmed" if group in groups else "other" if groups & other else "neither"] += 1
    for group in sorted(outcome):
        cell = outcome[group]
        lines.append(f"{group}\t{sum(cell.values()):,}\t{cell['confirmed']:,}\t{cell['other']:,}\t{cell['neither']:,}")
    feminist = sum(1 for row in decided if any(item.startswith("political:feminist") for item in row["statements"])
                   and "political_progressive" not in row["groups"] and "political_conservative" not in row["groups"])
    lines += ["", f"Not used: {feminist:,} checked users call themselves feminists and have no political group."]
    (args.out / "summary.txt").write_text("\n".join(lines) + "\n")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
