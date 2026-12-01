"""Step 10: the users of the discussions, what their flairs say about their groups, and the groups
of every user.

The study users were found through comments that contain "OP" and carry a relevant flair (steps
2-4). The discussions (step 8) also contain comments by other people, and comments without "OP"
by baseline users. If their flairs place them in one of the study groups, their language is data
too, and a baseline user with such a flair does not belong in the baseline.

For every author whose comments appear in the rendered discussions (comment_ids of
../../3-discussion-threads/08-full-contexts/programmatic/work/discussions/), this script looks at all their extracted
comments (../../3-discussion-threads/08-full-contexts/programmatic/work/texts/RC/) in the group subreddits and applies the
rules of step 3a (../03a-grouping/grouping.py: subreddit lists, score filter, relevant flairs,
user_group_overrides) and, for age, the birth-year deduction of step 3b
(../03b-age-grouping/deduce_birthyear.py). Only a relevant flair is evidence here, on a comment of
any year: the rule of step 3a that counts comments before 2012 from high-likelihood subreddits
without a flair is not used, and a group of steps 3-5 that rests on that rule alone is not kept
(notes.txt, "The pre-2012 subreddit rule"; the users are listed in pre2012_rule_users.tsv for
step 11).

Flair annotations are read from two workbooks: ../03a-grouping/grouped_flairs.xlsx and
new_flairs.xlsx in this folder, which lists the subreddit and flair combinations that the first
one does not have. new_flairs.xlsx is annotated by hand, bit by bit; the script can be rerun at
any time (about 1 min), keeps every annotation and only refreshes the other columns.
A third workbook, late_flairs.xlsx in this folder, lists combinations that grouped_flairs.xlsx has
but leaves unmarked and that count as relevant from this step on (see notes.txt); steps 3-9 do not
read it.

Authors, by kind (after the groups that rest on the pre-2012 rule alone are taken away):
- additional: not a study user (no study comment that counts), not a bot account;
- baseline: a study user whose study comments are all baseline;
- study: a study user of one or more groups. They can gain further groups here (an age group
  for a gender_male user, say) and lose one that a flair in the discussions contradicts.
Bot accounts (../../3-discussion-threads/08-full-contexts/programmatic/work/bots/) are left out everywhere.

Final groups (user_groups):
- A user admitted to both groups of a family (male/female, political or gender-political
  conservative/progressive) is put in neither.
- Age: the user's birth-year ranges are intersected (highest first year, lowest last year); the
  generation and young/old follow as in step 3b. Without a common year the user gets no age group.
- A baseline user with a relevant group flair leaves the baseline, also when a conflict leaves
  them without a group.
- A study user of the groups with a flair for the other group of a family they are in is put in
  neither group of that family, like everyone else, and keeps their other groups; one left without
  a group is not in user_groups. Age flairs are not used if they have an age group already.

Outputs:
- new_flairs.xlsx: one sheet per group, with the annotation columns of grouped_flairs.xlsx, then
  checked (fill in anything to mark a combination as looked at and not relevant), gain (see
  notes.txt; the sheet is sorted by it), users, comments, first_year and an example comment link.
- baseline_users_moved.tsv, conflicts.tsv, summary.txt.
- pre2012_rule_users.tsv: the users whom only the pre-2012 rule of step 3a puts in a group, through
  a study comment (they were study users of the group in steps 3-5) or a comment in the
  discussions' threads, with the number of their comments shown in the discussions. Step 11
  looks for other evidence about them.
- data/user_groups.parquet (gitignored): every study user and every admitted additional user
  with their groups, how they were found (route) and, for study users, the groups added here
  (groups_added). This is the table of the groups for the later steps.
- data/admitted_comments.parquet (gitignored): the comments whose flair admits a user, and whether
  an annotation of this step (new_flairs.xlsx or late_flairs.xlsx) was needed for it.

Author names are lower-cased in all outputs. A comment "with OP" is one whose id is in
work/op_ids.parquet of step 8 (the filtered comments of step 2); the texts are not searched here.

Run (from the repository root; close new_flairs.xlsx in Excel first):
  poetry run python 0-assets/main_study/2-speakers/10-discussion-users/discussion_users.py
"""

from __future__ import annotations

import argparse
import shutil
import sys
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path

import duckdb
import pyarrow as pa
import pyarrow.parquet as pq
from openpyxl import Workbook, load_workbook
from openpyxl.utils import get_column_letter

HERE = Path(__file__).resolve().parent
MAIN = HERE.parents[1]
sys.path.insert(0, str(MAIN / "shared"))
from steps import step_dir  # noqa: E402
sys.path.insert(0, str(step_dir("03a")))
sys.path.insert(0, str(step_dir("03b")))
import deduce_birthyear as birthyear  # noqa: E402
import group_by_age  # noqa: E402
import group_by_generation  # noqa: E402
import grouping  # noqa: E402

WORK = step_dir("08") / "programmatic" / "work"
GROUPED_FLAIRS = step_dir("03a") / grouping.GROUPED_FLAIRS_NAME
NEW_FLAIRS_NAME = "new_flairs.xlsx"
LATE_FLAIRS_NAME = "late_flairs.xlsx"
FAMILIES = {  # groups that exclude each other for one user
    "gender": ("gender_male", "gender_female"),
    "political": ("political_conservative", "political_progressive"),
    "gender_political": ("gender_political_conservative", "gender_political_progressive"),
}
CHECKED = "checked"
EXTRA_COLUMNS = [CHECKED, "gain", "users", "comments", "first_year", "example"]
SHEET_GROUPS = tuple(group for group in grouping.GROUP_NAMES if group != "baseline")


def log(message: str) -> None:
    print(f"{datetime.now():%Y-%m-%d %H:%M:%S} {message}", flush=True)


def to_base36(n: int) -> str:
    digits, out = "0123456789abcdefghijklmnopqrstuvwxyz", ""
    while n:
        n, digit = divmod(n, 36)
        out = digits[digit] + out
    return out or "0"


def fetch_in_batches(cursor, size: int = 100_000):
    """The rows of a DuckDB result, without holding them all in memory."""
    while rows := cursor.fetchmany(size):
        yield from rows


def rule_only_groups(rows, relevant: dict[str, set[tuple[str, str]]], decided: dict) -> set[tuple[str, str]]:
    """The (author, group) pairs for which none of the given study comments carries a relevant flair.

    rows: (author, group, subreddit, flair_text) of the study comments of users whose comments in the
    group are all from before 2012; decided: the users whom a decision of step 5 puts in a group
    (user_group_overrides), who keep it.
    """
    backed, seen = set(), set()
    for author, group, subreddit, flair_text in rows:
        seen.add((author, group))
        pair = (str(subreddit).casefold(), grouping.flair_of({"author_flair_text": flair_text}))
        if (pair[1] and pair in relevant[group]) or group in decided.get(author, ()):
            backed.add((author, group))
    return seen - backed


def sheet_group(study_group: str) -> str:
    """The sheet (step 3a group) of a study group: the age groups share the age sheet."""
    return grouping.AGE_GROUP if study_group.startswith("age_") else study_group


def sheet_columns(path: Path) -> dict[str, list[str]]:
    """The annotation columns of each sheet of grouped_flairs.xlsx, in its own order."""
    source = load_workbook(path, read_only=True)
    columns = {name: [str(c) for c in next(source[name].iter_rows(max_row=1, values_only=True)) if c]
               for name in source.sheetnames}
    source.close()
    return columns


def load_new_annotations(path: Path) -> dict[str, dict[tuple[str, str], dict]]:
    """group -> (subreddit, flair) -> the filled-in annotation and checked cells of new_flairs.xlsx."""
    kept: dict[str, dict[tuple[str, str], dict]] = {group: {} for group in SHEET_GROUPS}
    if not path.exists():
        return kept
    workbook = load_workbook(path, read_only=True)
    for group in SHEET_GROUPS:
        if group not in workbook.sheetnames:
            continue
        rows = workbook[group].iter_rows(values_only=True)
        header = [str(name or "") for name in next(rows, ())]
        stop = min((header.index(name) for name in EXTRA_COLUMNS[1:] if name in header), default=len(header))
        for row in rows:
            cells = {name: value for name, value in zip(header[2:stop], row[2:stop])
                     if value is not None and str(value).strip()}
            if cells:
                kept[group][(str(row[0] or ""), str(row[1] or ""))] = cells
    workbook.close()
    return kept


def load_late_flairs(path: Path, known: dict[str, set[tuple[str, str]]]) -> dict[str, tuple[int, set[tuple[str, str]]]]:
    """group -> (rows listed, relevant pairs) of late_flairs.xlsx: sheets like those of grouped_flairs.xlsx
    (subreddit, flair, relevant; not for age). Every marked pair must be a combination of grouped_flairs.xlsx."""
    late: dict[str, tuple[int, set[tuple[str, str]]]] = {}
    if not path.exists():
        return late
    workbook = load_workbook(path, read_only=True)
    for group in workbook.sheetnames:
        if group not in SHEET_GROUPS or group == grouping.AGE_GROUP:
            raise ValueError(f"{path.name}: unexpected sheet {group!r}")
        listed, pairs = 0, set()
        for row in workbook[group].iter_rows(min_row=2, max_col=3, values_only=True):
            row = (*row, None, None, None)
            listed += 1
            if str(row[2] or "").strip():
                pairs.add((str(row[0] or ""), str(row[1] or "")))
        unknown = sorted(pairs - known[group])
        if unknown:
            raise ValueError(f"{path.name}, {group}: not in {grouping.GROUPED_FLAIRS_NAME} (annotate it in "
                             f"{NEW_FLAIRS_NAME} instead): {unknown[:5]}")
        late[group] = (listed, pairs)
    workbook.close()
    return late


def flair_annotations(folder: Path) -> dict:
    """The flair annotations as this step uses them (step 11 reads them through this function too).

    known: the combinations of grouped_flairs.xlsx per group; base_relevant: its relevant ones;
    relevant: those plus the relevant ones of late_flairs.xlsx and new_flairs.xlsx in folder; ages: the
    age annotations of grouped_flairs.xlsx and new_flairs.xlsx; kept, late: what the two workbooks of
    folder hold; exclusions, inclusions, age_overrides: the per-user decisions of step 5.
    """
    known, base_relevant = grouping.load_relevant_flairs(GROUPED_FLAIRS)
    exclusions, inclusions = grouping.load_user_overrides(GROUPED_FLAIRS)
    ages, _problems = birthyear.load_annotations(GROUPED_FLAIRS)
    new_path = folder / NEW_FLAIRS_NAME
    kept = load_new_annotations(new_path)
    late = load_late_flairs(folder / LATE_FLAIRS_NAME, known)
    relevant = {group: set(pairs) for group, pairs in base_relevant.items()}
    for group, (_listed, pairs) in late.items():
        relevant[group] |= pairs
    for group in SHEET_GROUPS:
        relevant[group] |= {pair for pair, cells in kept[group].items()
                            if pair not in known[group] and is_relevant(group, cells)}
    if new_path.exists():
        new_ages, _problems = birthyear.load_annotations(new_path)
        for pair, annotation in new_ages.items():
            ages.setdefault(pair, annotation)
    return {"known": known, "base_relevant": base_relevant, "relevant": relevant, "ages": ages, "kept": kept, "late": late,
            "exclusions": exclusions, "inclusions": inclusions, "age_overrides": birthyear.load_user_overrides(GROUPED_FLAIRS)}


def flair_birth_range(comment: dict, pair: tuple[str, str], author: str, notes: dict) -> tuple[int, int] | None:
    """The birth-year range that an age flair gives (step 3b), or the range decided for the user in step 5."""
    annotation = notes["ages"].get(pair)
    return notes["age_overrides"].get(author) or (
        birthyear.birth_range_for(annotation, birthyear.flair_year(comment)) if annotation else None)


def is_relevant(group: str, cells: dict) -> bool:
    """As in grouping.load_relevant_flairs: any annotation makes a combination relevant."""
    if group == grouping.AGE_GROUP:
        return any(name in cells and (name == "given_generation"
                                      or str(cells[name]).strip().upper() != grouping.LEGACY_RELEVANT_MARKER)
                   for name in grouping.AGE_ANNOTATION_COLUMNS)
    return "relevant" in cells


def write_new_flairs(path: Path, rows_of: dict[str, list[dict]], columns_of: dict[str, list[str]]) -> None:
    workbook = Workbook()
    workbook.remove(workbook.active)
    for group in SHEET_GROUPS:
        sheet = workbook.create_sheet(group)
        columns = columns_of.get(group) or list(grouping.FLAIR_COLUMNS)
        sheet.append(columns + EXTRA_COLUMNS)
        for row in rows_of[group]:
            cells = row["cells"]
            sheet.append([row["pair"][0], row["pair"][1], *[cells.get(name) for name in columns[2:]],
                          cells.get(CHECKED), round(row["gain"], 3), row["users"], row["comments"],
                          row["first_year"], row["example"]])
        sheet.freeze_panes = "C2"
        widths = [22, 40] + [14] * (len(columns) - 2) + [9, 9, 7, 10, 10, 55]
        for index, width in enumerate(widths, start=1):
            sheet.column_dimensions[get_column_letter(index)].width = width
    temporary = path.with_name(f".{path.name}.tmp")
    workbook.save(temporary)
    temporary.rename(path)


def age_groups(ranges: set[tuple[int, int]]) -> tuple[list[str], tuple[int, int] | None]:
    """The age groups of a user from all their birth-year ranges, or none without a common year."""
    low, high = max(lo for lo, _ in ranges), min(hi for _, hi in ranges)
    if low > high:
        return [], None
    names = [group_by_generation.classify((low, high)), group_by_age.classify((low, high))]
    return [f"age_{name}" for name in names if name], (low, high)


def further_groups(own: set[str], admitted: set[str], ranges: set[tuple[int, int]],
                   ) -> tuple[list[str], list[str], tuple[int, int] | None, list[tuple[str, str]]]:
    """What flairs in the discussions change about the groups a user has.

    own: the user's groups of steps 3-5 (empty for other users); admitted: the step 3a groups their
    flairs admit them to; ranges: the birth-year ranges of their age flairs. Returns the groups to
    add, the groups of own to take away (the other group of the family is admitted: the user is
    put in neither), the birth-year range if an age group is added, and the conflicts (family, text).
    """
    new = admitted - {grouping.AGE_GROUP} - own
    lost: set[str] = set()
    conflicts = []
    for family, members in FAMILIES.items():
        fresh, held = new & set(members), own & set(members)
        if fresh and held:
            conflicts.append((family, f"loses {', '.join(sorted(held))}: a flair for {', '.join(sorted(fresh))} "
                                      f"in the discussions"))
            new -= fresh
            lost |= held
        elif len(fresh) == len(members):
            conflicts.append((family, "admitted to both groups"))
            new -= fresh
    birth_range = None
    if grouping.AGE_GROUP in admitted and ranges and not any(group.startswith("age_") for group in own):
        age, birth_range = age_groups(ranges)
        new |= set(age)
        if not age:
            spans = ", ".join(f"{lo}-{hi}" for lo, hi in sorted(ranges))
            conflicts.append(("age", f"no common birth year ({spans})"))
    return sorted(new), sorted(lost), birth_range, conflicts


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--work-dir", type=Path, default=WORK)
    parser.add_argument("--out-dir", type=Path, default=HERE)
    parser.add_argument("--memory-limit", default="4GB")
    args = parser.parse_args()
    w, out = args.work_dir, args.out_dir
    (out / "data").mkdir(parents=True, exist_ok=True)
    con = duckdb.connect()
    con.execute(f"SET memory_limit = '{args.memory_limit}'")
    con.execute(f"SET temp_directory = '{w / 'duckdb_tmp'}'")
    con.execute("SET TimeZone = 'UTC'")
    texts = f"read_parquet('{w / 'texts' / 'RC' / '*.parquet'}')"

    log("study users, bots and the comments shown in the discussions")
    con.execute(f"""CREATE TABLE bots AS SELECT lower(author) AS author
                    FROM read_csv('{w / 'bots' / 'bot_accounts.tsv'}', delim='\t', header=true)""")
    con.execute(f"""CREATE TABLE study_comments AS
        SELECT lower(r.author) AS author, unnest(string_split(s.groups, ',')) AS study_group,
               r.subreddit, r.flair_text, r.created_utc
        FROM read_parquet('{w / 'seeds.parquet'}') s JOIN {texts} r ON r.id = s.id
        WHERE lower(r.author) NOT IN (SELECT author FROM bots)""")
    con.execute("CREATE TABLE study_groups AS SELECT DISTINCT author, study_group FROM study_comments")
    # new_flairs.xlsx keeps the rows and the order it was annotated with: its yardstick and its users
    # follow the groups of steps 3-5 as they are, the ones resting on the pre-2012 rule included.
    con.execute("CREATE TABLE groups_of_steps_3_to_5 AS SELECT * FROM study_groups WHERE study_group <> 'baseline'")
    in_a_group_before = {author for (author,) in con.execute("SELECT DISTINCT author FROM groups_of_steps_3_to_5").fetchall()}

    notes = flair_annotations(out)
    known, relevant, base_relevant, kept, late = (notes[key] for key in ("known", "relevant", "base_relevant", "kept", "late"))
    exclusions, new_path = notes["exclusions"], out / NEW_FLAIRS_NAME
    # A group of steps 3-5 needs a relevant flair on a study comment (or a decision of step 5). From
    # 2012 on steps 3a and 4 give no group without one, so only users whose comments in the group are
    # all older can hold it through the pre-2012 subreddit rule alone. Those groups are taken away.
    rule_only = rule_only_groups(con.execute(f"""
        SELECT author, study_group, subreddit, flair_text FROM study_comments
        WHERE study_group <> 'baseline' AND study_group NOT LIKE 'age_%'
        QUALIFY max(created_utc) OVER (PARTITION BY author, study_group) < {grouping.FLAIR_START}""").fetchall(),
        base_relevant, notes["inclusions"])
    con.execute("CREATE TABLE rule_only (author VARCHAR, study_group VARCHAR)")
    if rule_only:
        con.executemany("INSERT INTO rule_only VALUES (?, ?)", sorted(rule_only))
    con.execute("DELETE FROM study_groups g WHERE EXISTS (SELECT 1 FROM rule_only r WHERE r.author = g.author AND r.study_group = g.study_group)")
    log(f"{len(rule_only):,} groups of {len({author for author, _group in rule_only}):,} study users rest on the pre-2012 rule alone")
    # comment_ids are "t1_" + base 36; the texts have the integer ids
    con.execute(f"""CREATE TABLE shown AS
        SELECT lower(r.author) AS author, year(to_timestamp(r.created_utc)) AS year, count(*) AS comments,
               count(*) FILTER (WHERE o.id IS NOT NULL) AS with_op
        FROM (SELECT DISTINCT list_reduce(list_transform(string_split(substr(cid, 4), ''),
                         c -> CAST(strpos('0123456789abcdefghijklmnopqrstuvwxyz', c) - 1 AS BIGINT)),
                         (acc, d) -> acc * 36 + d) AS id
              FROM (SELECT unnest(comment_ids) AS cid FROM read_parquet('{w / 'discussions' / 'part-*.parquet'}'))) i
        JOIN {texts} r USING (id)
        LEFT JOIN read_parquet('{w / 'op_ids.parquet'}') o USING (id)
        WHERE r.author NOT IN ('', '[deleted]', '[removed]') AND lower(r.author) NOT IN (SELECT author FROM bots)
        GROUP BY 1, 2""")
    con.execute("""CREATE TABLE candidates AS
        SELECT a.author, CASE WHEN s.author IS NULL THEN 'additional' WHEN s.baseline_only THEN 'baseline'
                              ELSE 'study' END AS kind
        FROM (SELECT DISTINCT author FROM shown) a
        LEFT JOIN (SELECT author, bool_and(study_group = 'baseline') AS baseline_only
                   FROM study_groups GROUP BY author) s USING (author)""")
    kinds = dict(con.execute("SELECT kind, count(*) FROM candidates GROUP BY 1").fetchall())
    log(f"{kinds.get('additional', 0):,} additional, {kinds.get('baseline', 0):,} baseline and "
        f"{kinds.get('study', 0):,} study authors")
    kind_of = dict(con.execute("SELECT author, kind FROM candidates").fetchall())
    study = defaultdict(set)  # author -> groups of steps 3-5
    for author, study_group in con.execute("SELECT author, study_group FROM study_groups").fetchall():
        study[author].add(study_group)
    # The sheets on which a study user of the groups needs no further evidence.
    owned = {author: {sheet_group(group) for group in groups - {"baseline"}}
             for author, groups in study.items() if groups != {"baseline"}}

    con.execute("CREATE TABLE targets (subreddit VARCHAR)")
    con.executemany("INSERT INTO targets VALUES (?)", [(s,) for s in sorted(grouping.ALL_TARGET_SUBREDDITS)])
    shown: dict[str, Counter] = defaultdict(Counter)  # author -> year -> comments shown
    with_op: Counter = Counter()
    for author, year, comments, mentions in con.execute("SELECT * FROM shown").fetchall():
        shown[author][year] = comments
        with_op[author] = with_op[author] + mentions
    # The yardstick for the gain: each group's study users with comments in the discussions, per year.
    volume: dict[str, Counter] = defaultdict(Counter)
    for study_group, year, users in con.execute("""
            SELECT g.study_group, s.year, count(DISTINCT author) FROM groups_of_steps_3_to_5 g JOIN shown s USING (author)
            GROUP BY 1, 2""").fetchall():
        if study_group in ("age_young", "age_old"):  # the same users as the generations
            volume[grouping.AGE_GROUP][year] += users
        elif not study_group.startswith("age_"):
            volume[study_group][year] += users

    admitted = defaultdict(set)   # author -> step 3a groups, with all annotations
    ranges = defaultdict(set)     # author -> birth-year ranges from age flairs
    admitted_rows = []
    rule_seen = set()             # (author, step 3a group) that only the pre-2012 rule would admit
    carriers = {group: defaultdict(set) for group in SHEET_GROUPS}  # new combination -> its users
    examples = {}
    cursor = con.execute(f"""
        SELECT r.id, lower(r.author), r.subreddit, r.flair_text, r.score, r.created_utc, r.link_id
        FROM {texts} r JOIN candidates c ON c.author = lower(r.author)
        WHERE lower(r.subreddit) IN (SELECT subreddit FROM targets)""")
    rows_read: Counter = Counter()  # comments in group subreddits, by kind of author
    for cid, author, subreddit, flair_text, score, created, link in fetch_in_batches(cursor):
        own = owned.get(author)
        rows_read["study" if own is not None else "other"] += 1
        comment = {"subreddit": subreddit, "score": score, "created_utc": created,
                   "author_flair_text": flair_text, "author": author}
        pair = (str(subreddit).casefold(), grouping.flair_of(comment))
        for group in grouping.matching_groups(comment):
            if group in exclusions.get(author, ()) or (own is not None and group in own):
                continue
            # new_flairs.xlsx only lists the combinations of users without a group (its gain is theirs)
            if author not in in_a_group_before and pair[1] and pair not in known[group]:
                carriers[group][pair].add(author)
                if pair not in examples or cid < examples[pair][0]:  # the earliest comment, whatever the row order
                    examples[pair] = (cid, link)
            # Only a relevant flair admits, in any year: grouping.flair_admits would also take a comment
            # before 2012 from a high-likelihood subreddit (notes.txt, "The pre-2012 subreddit rule").
            if pair[1] and pair in relevant[group]:
                admitted[author].add(group)
                lo = hi = None
                if group == grouping.AGE_GROUP:
                    result = flair_birth_range(comment, pair, author, notes)
                    if result:
                        lo, hi = result
                        ranges[author].add((lo, hi))
                admitted_rows.append({"id": cid, "author": author, "group": group, "birth_lo": lo, "birth_hi": hi,
                                      "by_new_flair": pair not in base_relevant[group]})
            elif grouping.flair_admits(group, comment, pair, relevant):
                rule_seen.add((author, group))
    log(f"{rows_read['other']:,} comments of the additional and baseline authors are in group subreddits, "
        f"{rows_read['study']:,} of the study authors")

    log("writing new_flairs.xlsx")
    rows_of = {}
    for group in SHEET_GROUPS:
        sheet_rows = []
        for pair in set(carriers[group]) | set(kept[group]):
            users = carriers[group].get(pair, set())
            years, active = Counter(), Counter()  # comments and users per year
            for author in users:
                years.update(shown[author])
                active.update(shown[author].keys())
            sheet_rows.append({
                "pair": pair, "cells": kept[group].get(pair, {}), "users": len(users),
                "comments": sum(years.values()), "first_year": min(years) if years else None,
                "gain": 100 * sum(count / max(volume[group][year], 1) for year, count in active.items()),
                "example": (f"https://www.reddit.com/comments/{to_base36(examples[pair][1])}/_/{to_base36(examples[pair][0])}/"
                            if pair in examples else None)})
        sheet_rows.sort(key=lambda row: (-row["gain"], row["pair"]))
        rows_of[group] = sheet_rows
    if any(kept.values()):
        (out / "annotation_backup").mkdir(exist_ok=True)
        shutil.copy2(new_path, out / "annotation_backup" / f"new_flairs_{datetime.now():%Y-%m-%d_%Hh-%Mm-%Ss}.xlsx")
    write_new_flairs(new_path, rows_of, sheet_columns(GROUPED_FLAIRS))

    log("final groups")
    final: dict[str, tuple[list[str], str, tuple[int, int] | None, list[str]]] = {}
    conflicts, moved = [], []
    reduced, emptied = 0, 0  # study users who lose a group, and those of them left without any
    for author, groups in admitted.items():
        if author in owned:
            continue
        result, _lost, birth_range, problems = further_groups(set(), groups, ranges[author])
        conflicts += [(author, kind_of[author], family, text) for family, text in problems]
        if kind_of[author] == "baseline":
            moved.append((author, result, sum(shown[author].values())))
        if result:
            route = "baseline_moved" if kind_of[author] == "baseline" else "discussion"
            final[author] = (result, route, birth_range, [])
    moved_authors = {author for author, _groups, _comments in moved}
    for author, groups in study.items():
        if groups == {"baseline"}:
            if author not in moved_authors:
                final[author] = (["baseline"], "baseline", None, [])
        else:
            own = groups - {"baseline"}
            added, lost, birth_range, problems = further_groups(own, admitted.get(author, set()), ranges.get(author, set()))
            conflicts += [(author, "study", family, text) for family, text in problems]
            result = sorted((own - set(lost)) | set(added))
            reduced += bool(lost)
            if result:
                final[author] = (result, "op_comment", birth_range, added)
            else:
                emptied += 1
    table = [{"author": author, "groups": groups, "route": route, "groups_added": added,
              "birth_lo": birth[0] if birth else None, "birth_hi": birth[1] if birth else None,
              "comments_shown": sum(shown[author].values()), "comments_shown_with_op": with_op[author]}
             for author, (groups, route, birth, added) in sorted(final.items())]
    pq.write_table(pa.Table.from_pylist(table, schema=pa.schema([
        ("author", pa.string()), ("groups", pa.list_(pa.string())), ("route", pa.string()),
        ("groups_added", pa.list_(pa.string())), ("birth_lo", pa.int32()), ("birth_hi", pa.int32()), ("comments_shown", pa.int64()),
        ("comments_shown_with_op", pa.int64())])), out / "data" / "user_groups.parquet", compression="zstd")
    pq.write_table(pa.Table.from_pylist(admitted_rows, schema=pa.schema([
        ("id", pa.int64()), ("author", pa.string()), ("group", pa.string()), ("birth_lo", pa.int32()),
        ("birth_hi", pa.int32()), ("by_new_flair", pa.bool_())])), out / "data" / "admitted_comments.parquet")
    with open(out / "baseline_users_moved.tsv", "w") as handle:
        handle.write("author\tgroups\tcomments_shown\n")
        for author, groups, comments in sorted(moved, key=lambda item: (-item[2], item[0])):
            handle.write(f"{author}\t{','.join(groups) or '(none)'}\t{comments}\n")
    # For step 11: the users whom only the pre-2012 rule puts in a group (no flair admits them to it).
    listed = {pair: "study comment" for pair in rule_only}
    for pair in rule_seen:
        listed.setdefault(pair, "comment in the discussions")
    family_of = {group: set(members) for members in FAMILIES.values() for group in members}
    listed = {(author, group): source for (author, group), source in listed.items()  # not if a flair settles the family
              if not family_of[group] & (admitted.get(author, set()) | set(final[author][0] if author in final else ()))}
    with open(out / "pre2012_rule_users.tsv", "w") as handle:
        handle.write("author\tgroup\tfound_through\tcomments_shown\tcomments_shown_with_op\n")
        handle.writelines(f"{author}\t{group}\t{source}\t{sum(shown[author].values())}\t{with_op[author]}\n"
                          for (author, group), source in sorted(listed.items()))
    with open(out / "conflicts.tsv", "w") as handle:
        handle.write("author\tkind\tfamily\tconflict\n")
        handle.writelines("\t".join(conflict) + "\n" for conflict in sorted(conflicts))

    lines = [f"Run of {datetime.now(timezone.utc):%Y-%m-%d %H:%M} UTC.",
             f"Authors in the discussions: {kinds.get('additional', 0):,} additional, {kinds.get('baseline', 0):,} baseline "
             f"(bot accounts left out); {kinds.get('study', 0):,} study users of the groups.",
             f"Their comments in group subreddits: {rows_read['other']:,}.", "",
             "Final groups: users, and their comments shown in the discussions (of which with \"OP\")",
             "group\tfound through an OP comment\tmoved from the baseline\tfound in the discussions"
             "\tstudy users of other groups, by a flair in the discussions"]
    by_group: dict[str, dict[str, list[int]]] = defaultdict(lambda: defaultdict(lambda: [0, 0, 0]))
    for row in table:
        for group in row["groups"]:
            cell = by_group[group]["added" if group in row["groups_added"] else row["route"]]
            cell[0] += 1
            cell[1] += row["comments_shown"]
            cell[2] += row["comments_shown_with_op"]
    def cell_text(cell: list[int]) -> str:
        return f"{cell[0]:,} users, {cell[1]:,} comments ({cell[2]:,})"
    for group in sorted(by_group):
        routes = by_group[group]
        if group == "baseline":
            lines.append(f"baseline\t{cell_text(routes['baseline'])}\t-\t-\t-")
        else:
            lines.append(f"{group}\t{cell_text(routes['op_comment'])}\t{cell_text(routes['baseline_moved'])}\t"
                         f"{cell_text(routes['discussion'])}\t{cell_text(routes['added'])}")
    lines += ["", f"Baseline users moved out of the baseline: {len(moved):,} "
                  f"({sum(1 for _a, groups, _c in moved if not groups):,} of them into no group: a conflict or no birth year).",
              "Users whom only the pre-2012 subreddit rule puts in a group (pre2012_rule_users.tsv), by group, "
              "through a study comment / a comment in the discussions: " + ", ".join(
                  f"{group} {sum(1 for (_a, g), s in listed.items() if g == group and s == 'study comment'):,} / "
                  f"{sum(1 for (_a, g), s in listed.items() if g == group and s != 'study comment'):,}"
                  for group in sorted({g for _a, g in listed})) + ".",
              f"Study users of the groups who gain a further group: {sum(1 for row in table if row['groups_added']):,} "
              f"of {kinds.get('study', 0):,} with comments shown in the discussions.",
              f"Study users of the groups who lose a group to a contradicting flair: {reduced:,} "
              f"({emptied:,} of them left without a group and out of user_groups).",
              f"Conflicts: {len(conflicts):,} (conflicts.tsv), {sum(1 for c in conflicts if c[1] == 'study'):,} of them "
              f"study users of the groups.", "",
              "Comments shown in the discussions by users of the groups, per year",
              "year\tfound through an OP comment\tadded by this step\tincrease"]
    per_year: dict[int, Counter] = defaultdict(Counter)
    for row in table:
        if row["route"] != "baseline":
            for year, count in shown[row["author"]].items():
                per_year[year]["old" if row["route"] == "op_comment" else "new"] += count
    for year in sorted(per_year):
        old, new = per_year[year]["old"], per_year[year]["new"]
        lines.append(f"{year}\t{old:,}\t{new:,}\t{100 * new / max(old, 1):.1f}%")
    lines += ["", "Annotation of new_flairs.xlsx",
              "sheet\tcombinations\trelevant\tchecked, not relevant\tannotated without a gap down to gain"]
    for group in SHEET_GROUPS:
        states = ["relevant" if is_relevant(group, row["cells"]) else "checked" if row["cells"] else None
                  for row in rows_of[group]]
        first_open = next((i for i, state in enumerate(states) if state is None), len(states))
        frontier = f"{rows_of[group][first_open - 1]['gain']:.3f} (first {first_open:,} rows)" if first_open else "-"
        lines.append(f"{group}\t{len(states):,}\t{states.count('relevant'):,}\t{states.count('checked'):,}\t{frontier}")
    if late:
        lines += ["", "late_flairs.xlsx (combinations of grouped_flairs.xlsx judged again for this step)",
                  "sheet\tlisted\trelevant\tof them already relevant in grouped_flairs.xlsx"]
        lines += [f"{group}\t{listed:,}\t{len(pairs):,}\t{len(pairs & base_relevant[group]):,}"
                  for group, (listed, pairs) in late.items()]
    (out / "summary.txt").write_text("\n".join(lines) + "\n")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
