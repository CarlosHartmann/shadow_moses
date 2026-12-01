"""Step 12, part 2: decide age and gender from the users' statements, and report what the layer gives.

Reads data/evidence/ (find_evidence.py of step 11, run for the users of data/slice_users.tsv), the
table of the groups (../10-discussion-users/data/user_groups.parquet) and, for the comments per
year, the texts and discussions of step 8 (../../3-discussion-threads/08-full-contexts/programmatic/work).

The decisions are those of step 11 for statements (decide_groups.statement_groups; notes.txt
there), for age and gender only: two or more comments that say the same and (almost) none that say
the opposite; one statement is enough for an age if it is explicit and lies within one generation;
users who say they are trans get no gender from "I'm a guy" or "I'm a woman" (gender_female: trans
men and non-binary users assigned female, as in the flair workbooks). Flairs play no part here.
One thing differs from steps 10 and 11: if the birth years lie on both sides of a generation boundary
(1996-1997), the generation is left open, and so is young or old if they lie on both sides of
1980/1981. There the other steps take the older group.

Writes
- data/statement_layer.parquet (gitignored): one row per user of the slice with a history: author,
  groups (gender_female or gender_male; the generation and age_young or age_old, each only if
  the birth years lie on one side of its boundaries), basis ("group:
  statements" or "group: one statement"), birth_lo, birth_hi, trans (the statements say so),
  statements (the counts), items (comments and submissions in the history), rule_user;
- summary.txt (--summary for another name): the yield, the agreement with the flairs, and the comments per year.
The layer is a table of its own: it is not merged into the groups.

Run: poetry run python 0-assets/main_study/2-speakers/12-statement-layer/decide_layer.py
For all users (after scan_all.py), from the repo root:
poetry run python 0-assets/main_study/2-speakers/12-statement-layer/decide_layer.py --data 0-assets/main_study/2-speakers/12-statement-layer/data/all --summary summary_all.txt
(a path given with --data is relative to the folder the command is run in)
The evidence is read one user at a time (it is sorted by user), so the table for all users does not have to fit in memory.
"""

from __future__ import annotations

import argparse
import csv
import sys
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path

import duckdb
import pyarrow as pa
import pyarrow.parquet as pq

HERE = Path(__file__).resolve().parent
MAIN = HERE.parents[1]
sys.path.insert(0, str(MAIN / "shared"))
from steps import step_dir  # noqa: E402
sys.path.insert(0, str(step_dir("11")))
import decide_groups as decide  # noqa: E402
from decide_groups import step10  # noqa: E402

DATA = HERE / "data"
WORK = step_dir("08") / "programmatic" / "work"
GENDER = ("gender_female", "gender_male")
TRANS = "gender_political_progressive"  # what step 11 gives users whose statements say they are trans
SCHEMA = pa.schema([("author", pa.string()), ("groups", pa.list_(pa.string())), ("basis", pa.list_(pa.string())),
                    ("birth_lo", pa.int32()), ("birth_hi", pa.int32()), ("trans", pa.bool_()),
                    ("statements", pa.list_(pa.string())), ("items", pa.int64()), ("rule_user", pa.bool_())])


def families(groups) -> set[str]:
    """The families (gender, age) that a user's groups settle."""
    return ({"gender"} if set(groups) & set(GENDER) else set()) | ({"age"} if any(g.startswith("age_") for g in groups) else set())


def young_or_old(groups) -> str | None:
    return next((group for group in ("age_young", "age_old") if group in groups), None)


def generation(groups) -> str | None:
    return next((group for group in sorted(groups) if group.startswith("age_") and group not in ("age_young", "age_old")), None)


def layer_groups(rows: list[dict]) -> dict:
    """What a user's statements settle about age and gender: the groups with their basis, the birth years, the counts."""
    by_statement, birth, count, birth_basis = decide.statement_groups(rows)
    groups = {group: basis for group, basis in by_statement.items() if group in GENDER}
    if birth:
        groups.update({group: birth_basis for group in age_groups(birth)})
    return {"groups": groups, "birth": birth, "trans": TRANS in by_statement, "count": count}


def age_groups(birth: tuple[int, int]) -> list[str]:
    """The generation and young or old of a range of birth years, each only if both ends of the range are in the same one."""
    names = []
    for classify in (step10.group_by_generation.classify, step10.group_by_age.classify):
        first, last = classify((birth[0], birth[0])), classify((birth[1], birth[1]))
        if first and first == last:  # on both sides of a boundary: left open (decided by the author, 2026-11-25)
            names.append(f"age_{first}")
    return names


def agreement(flair_groups, layer) -> dict[str, str]:
    """Per family that both the flairs and the statements settle: "same" or "different" (age: young/old, and the generation)."""
    result = {}
    flair_gender, stated_gender = set(flair_groups) & set(GENDER), set(layer) & set(GENDER)
    if len(flair_gender) == 1 and stated_gender:
        result["gender"] = "same" if flair_gender == stated_gender else "different"
    if young_or_old(flair_groups) and young_or_old(layer):
        result["age"] = "same" if young_or_old(flair_groups) == young_or_old(layer) else "different"
    if generation(flair_groups) and generation(layer):
        result["generation"] = "same" if generation(flair_groups) == generation(layer) else "different"
    return result


def shown_per_year(authors: set[str], work: Path) -> dict[str, dict[int, tuple[int, int]]]:
    """author -> year -> (comments shown in the discussions, of them with "OP"), as step 10 counts them."""
    con = duckdb.connect()
    con.register("listed", pa.table({"author": sorted(authors)}))
    con.execute("CREATE TABLE users AS SELECT author FROM listed")
    con.execute(f"""CREATE TABLE mine AS
        SELECT r.id, lower(r.author) AS author, year(to_timestamp(r.created_utc)) AS year
        FROM read_parquet('{work / 'texts' / 'RC' / '*.parquet'}') r WHERE lower(r.author) IN (SELECT author FROM users)""")
    # comment_ids are "t1_" + base 36; the texts have the integer ids
    con.execute(f"""CREATE TABLE ids AS
        SELECT DISTINCT list_reduce(list_transform(string_split(substr(cid, 4), ''),
                   c -> CAST(strpos('0123456789abcdefghijklmnopqrstuvwxyz', c) - 1 AS BIGINT)), (acc, d) -> acc * 36 + d) AS id
        FROM (SELECT unnest(comment_ids) AS cid FROM read_parquet('{work / 'discussions' / 'part-*.parquet'}'))""")
    shown: dict[str, dict[int, tuple[int, int]]] = defaultdict(dict)
    for author, year, comments, with_op in con.execute(f"""
            SELECT author, year, count(*), count(*) FILTER (WHERE o.id IS NOT NULL)
            FROM mine JOIN ids USING (id) LEFT JOIN read_parquet('{work / 'op_ids.parquet'}') o USING (id)
            GROUP BY 1, 2""").fetchall():
        shown[author][year] = (comments, with_op)
    return shown


def evidence_by_author(path: Path):
    """(author, their pieces of evidence), one author at a time: the table is sorted by author and need not fit in memory."""
    current, rows, seen = None, [], set()
    for batch in pq.ParquetFile(path).iter_batches(batch_size=50_000):
        for row in batch.to_pylist():
            if row["author"] != current:
                if rows:
                    yield current, rows
                if row["author"] in seen:
                    raise SystemExit(f"{path} is not sorted by author ({row['author']})")
                seen.add(row["author"])
                current, rows = row["author"], []
            rows.append(row)
    if rows:
        yield current, rows


def share(part: int, whole: int) -> str:
    return f"{part:,} of {whole:,} ({part / whole:.1%})" if whole else f"{part:,} of 0"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--data", type=Path, default=DATA)
    parser.add_argument("--out", type=Path, default=HERE)
    parser.add_argument("--work-dir", type=Path, default=WORK)
    parser.add_argument("--summary", default="summary.txt", help="the name of the summary in --out (summary_all.txt for all users)")
    args = parser.parse_args()
    with open(args.data / "slice_users.tsv", encoding="utf-8", newline="") as handle:
        listed = {row["author"]: row for row in csv.DictReader(handle, delimiter="\t", quoting=csv.QUOTE_NONE)}
    low, high = min(float(row["fraction"]) for row in listed.values()), max(float(row["fraction"]) for row in listed.values())
    history = {row["author"]: row for row in pq.read_table(args.data / "evidence" / "users.parquet").to_pylist()}
    table = {row["author"]: row for row in pq.read_table(decide.STEP10_TABLE).to_pylist() if row["author"] in listed}

    rows, layer, flair_in_history, pieces = [], {}, Counter(), 0

    def settle(author: str, evidence: list[dict]) -> None:
        result = layer_groups(evidence)
        layer[author] = {"groups": result["groups"], "birth": result["birth"], "trans": result["trans"]}
        rows.append({"author": author, "groups": sorted(result["groups"]),
                     "basis": [f"{group}: {basis}" for group, basis in sorted(result["groups"].items())],
                     "birth_lo": result["birth"][0] if result["birth"] else None,
                     "birth_hi": result["birth"][1] if result["birth"] else None, "trans": result["trans"],
                     "statements": [f"{key} {n}" for key, n in sorted(result["count"].items()) if n],
                     "items": history[author]["comments"] + history[author]["submissions"],
                     "rule_user": listed[author]["rule_user"] == "1"})
        # Not part of the layer: relevant flairs that the history shows and the study data do not.
        own = set(table[author]["groups"]) if author in table else set()
        groups, birth, _conflicts = decide.flair_groups(evidence)
        if set(groups) & set(GENDER) and not own & set(GENDER):
            flair_in_history["gender"] += 1
        if birth and not families(own) & {"age"}:
            flair_in_history["age"] += 1

    for author, evidence in evidence_by_author(args.data / "evidence" / "claims.parquet"):
        if author in listed and author in history:
            pieces += len(evidence)
            settle(author, evidence)
    for author in sorted(set(listed) & set(history) - set(layer)):  # users with a history and no evidence
        settle(author, [])
    rows.sort(key=lambda row: row["author"])
    layer = {row["author"]: layer[row["author"]] for row in rows}
    args.data.mkdir(parents=True, exist_ok=True)
    pq.write_table(pa.Table.from_pylist(rows, schema=SCHEMA), args.data / "statement_layer.parquet", compression="zstd")

    def kind(author: str) -> str:
        if author not in table:
            return "not in the table of the groups"
        return "baseline" if table[author]["route"] == "baseline" else "flair"

    scale = 1 / (high - low) if high > low else 1.0
    lines = [f"Run of {datetime.now(timezone.utc):%Y-%m-%d %H:%M} UTC.",
             f"{'Users of the slice' if scale > 1.5 else 'Users'}: {len(listed):,} (fractions {low:.4f} to {high:.4f}); with a history: "
             f"{len(rows):,}, with "
             f"{sum(row['items'] for row in rows):,} comments and submissions and {pieces:,} "
             f"pieces of evidence.", "",
             "Users by what their statements settle (the layer)",
             "users\tall\tgender\tof them female\tmale\tage\tof them on one statement\tgender and age\ttrans by statements"]
    by_kind = defaultdict(list)
    for author in layer:
        by_kind[kind(author)].append(author)
    for name in ("flair", "baseline", "not in the table of the groups", "all"):
        authors = list(layer) if name == "all" else by_kind.get(name, [])
        settled = [families(layer[author]["groups"]) for author in authors]
        lines.append("\t".join([name, f"{len(authors):,}", f"{sum('gender' in s for s in settled):,}",
                                f"{sum('gender_female' in layer[a]['groups'] for a in authors):,}",
                                f"{sum('gender_male' in layer[a]['groups'] for a in authors):,}",
                                f"{sum('age' in s for s in settled):,}",
                                f"{sum(decide.ONE_STATEMENT in layer[a]['groups'].values() for a in authors):,}",
                                f"{sum(len(s) == 2 for s in settled):,}", f"{sum(layer[a]['trans'] for a in authors):,}"]))

    with_years = [result for result in layer.values() if result["birth"]]
    lines += ["", f"Users whose statements settle birth years: {len(with_years):,}. The years lie on both sides of a generation "
              f"boundary for {sum(generation(r['groups']) is None for r in with_years):,} of them (no generation), and on both "
              f"sides of 1980/1981 for {sum(young_or_old(r['groups']) is None for r in with_years):,} (neither young nor old, so "
              f"no age in the layer)."]

    flair_users = by_kind.get("flair", [])
    own = {author: families(table[author]["groups"]) for author in flair_users}
    gains = {author: families(layer[author]["groups"]) - own[author] for author in flair_users}
    crossed_before = sum(len(own[author]) == 2 for author in flair_users)
    crossed_after = sum(len(own[author] | families(layer[author]["groups"])) == 2 for author in flair_users)
    baseline = by_kind.get("baseline", [])
    known = [author for author in baseline if layer[author]["groups"]]
    lines += ["", "Yield (in the slice; for all users about the figure times " + f"{scale:.0f})" if scale > 1.5 else "Yield",
              f"Flair users who gain a family they have no flair for: {share(sum(bool(g) for g in gains.values()), len(flair_users))}; "
              f"gender {sum('gender' in g for g in gains.values()):,}, age {sum('age' in g for g in gains.values()):,}.",
              f"Flair users with both gender and age: {crossed_before:,} by flairs alone, {crossed_after:,} with the layer.",
              f"Baseline users whose statements settle age or gender (known, not shown): {share(len(known), len(baseline))}; "
              f"gender {sum('gender' in families(layer[a]['groups']) for a in known):,}, "
              f"age {sum('age' in families(layer[a]['groups']) for a in known):,}, "
              f"both {sum(len(families(layer[a]['groups'])) == 2 for a in known):,}."]

    agree = defaultdict(Counter)
    trans_with_flair = Counter()
    for author in flair_users:
        flair_groups = table[author]["groups"]
        for family, verdict in agreement(flair_groups, layer[author]["groups"]).items():
            agree[family][verdict] += 1
        if layer[author]["trans"]:
            for group in set(flair_groups) & set(GENDER):
                trans_with_flair[group] += 1
    lines += ["", "Agreement of statements and flairs (users who have both)", "family\tusers\tsame\tdifferent\tagreement"]
    for family in ("gender", "age", "generation"):
        same, different = agree[family]["same"], agree[family]["different"]
        lines.append(f"{family}\t{same + different:,}\t{same:,}\t{different:,}\t"
                     + (f"{same / (same + different):.3f}" if same + different else "-"))
    lines.append("age: the same of young and old; generation: the same generation. Users with a gender flair whose statements "
                 "say they are trans (no gender is compared): "
                 + (", ".join(f"{group} {n:,}" for group, n in sorted(trans_with_flair.items())) or "none") + ".")

    shown = shown_per_year(set(layer), args.work_dir)
    per_year = defaultdict(Counter)
    for author in layer:
        for year, (comments, with_op) in shown.get(author, {}).items():
            cell = per_year[year]
            cell["all"] += comments
            cell["all_op"] += with_op
            if author in gains and gains[author]:
                cell["gain"] += comments
                cell["gain_op"] += with_op
            if kind(author) == "baseline":
                cell["baseline"] += comments
                if layer[author]["groups"]:
                    cell["known"] += comments
                    cell["known_op"] += with_op
            elif kind(author) == "flair":
                cell["flair"] += comments
    lines += ["", f"Comments shown in the discussions per year, by {'users of the slice' if scale > 1.5 else 'these users'} (of them with 'OP')",
              "year\tall\tflair users\tof them: users who gain a family\tbaseline users\tof them: known, not shown"]
    for year in sorted(per_year):
        cell = per_year[year]
        lines.append(f"{year}\t{cell['all']:,} ({cell['all_op']:,})\t{cell['flair']:,}\t{cell['gain']:,} ({cell['gain_op']:,})"
                     f"\t{cell['baseline']:,}\t{cell['known']:,} ({cell['known_op']:,})")
    lines += ["", "Not part of the layer: users whose history shows a relevant flair for a family that they have no group for "
                  f"in the table of the groups: gender {flair_in_history['gender']:,}, age {flair_in_history['age']:,}."]
    (args.out / args.summary).write_text("\n".join(lines) + "\n")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
