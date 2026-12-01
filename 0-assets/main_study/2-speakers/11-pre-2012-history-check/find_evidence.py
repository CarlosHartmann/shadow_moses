"""Step 11, part 2: collect the evidence about the users from their histories.

Reads data/histories/ (extract_histories.py) and writes, in data/evidence/ (gitignored):
- claims.parquet: one row per piece of evidence, with author, name (the comment or submission),
  subreddit, created_utc, family, value, birth_lo, birth_hi, rule and context. Two kinds:
  - statements of the user about themselves, found by the rules of statements.py (family age,
    gender, trans, political or gender_political; context: the text around the match, which is
    marked as ⟦...⟧);
  - relevant flairs, by the rules of step 10 (family "flair"; value: the step 3a group, e.g.
    gender_female or age; context: the flair; birth_lo and birth_hi for age flairs). A flair
    that step 10 already saw in the discussions is found here again.
- users.parquet: author, comments, submissions, first_utc, last_utc.
- flairs.parquet: author, subreddit, flair, n: every flair of a user and the number of comments
  with it (shown to the annotators of the samples; the decisions only use the relevant ones).

Also reads the flair annotations as step 10 does (../03a-grouping/grouped_flairs.xlsx and
subreddit_lists/, ../10-discussion-users/new_flairs.xlsx and late_flairs.xlsx).

Run: poetry run python 0-assets/main_study/2-speakers/11-pre-2012-history-check/find_evidence.py [--workers N]
(a few minutes). The script prints its progress and writes no log; data/find_evidence.log and, in
step 12, data/evidence.log are redirected output of earlier runs.
"""

from __future__ import annotations

import argparse
import multiprocessing
import sys
import time
from collections import defaultdict
from datetime import datetime
from pathlib import Path

import pyarrow as pa
import pyarrow.parquet as pq

HERE = Path(__file__).resolve().parent
MAIN = HERE.parents[1]
sys.path.insert(0, str(MAIN / "shared"))
from steps import step_dir  # noqa: E402
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(step_dir("10")))
import discussion_users as step10  # noqa: E402
import statements  # noqa: E402
from discussion_users import grouping  # noqa: E402

DATA = HERE / "data"
CONTEXT = 160
REMOVED = {"[deleted]", "[removed]"}
CLAIMS = pa.schema([("author", pa.string()), ("name", pa.string()), ("subreddit", pa.string()), ("created_utc", pa.int64()),
                    ("family", pa.string()), ("value", pa.string()), ("birth_lo", pa.int32()), ("birth_hi", pa.int32()),
                    ("rule", pa.string()), ("context", pa.string())])
USERS = pa.schema([("author", pa.string()), ("comments", pa.int64()), ("submissions", pa.int64()),
                   ("first_utc", pa.int64()), ("last_utc", pa.int64())])
FLAIRS = pa.schema([("author", pa.string()), ("subreddit", pa.string()), ("flair", pa.string()), ("n", pa.int64())])
NOTES = None  # the flair annotations, loaded once per worker


def flair_claims(row: dict, notes: dict) -> list[dict]:
    """The step 3a groups that the flair of a comment admits its author to, as step 10 decides it."""
    if not row["flair"] or str(row["subreddit"]).casefold() not in grouping.ALL_TARGET_SUBREDDITS:
        return []
    comment = {"subreddit": row["subreddit"], "score": row["score"] if row["score"] is not None else 0,
               "created_utc": row["created_utc"], "author_flair_text": row["flair"], "author": row["author"]}
    pair = (str(row["subreddit"]).casefold(), grouping.flair_of(comment))
    found = []
    for group in grouping.matching_groups(comment):
        if group in notes["exclusions"].get(row["author"], ()) or not pair[1] or pair not in notes["relevant"][group]:
            continue
        birth = step10.flair_birth_range(comment, pair, row["author"], notes) if group == grouping.AGE_GROUP else None
        found.append({"family": "flair", "value": group, "birth": birth, "rule": "flair", "context": pair[1]})
    return found


def claims_of(row: dict, is_comment: bool, notes: dict) -> list[dict]:
    """The pieces of evidence in one comment or submission (a row as extract_histories.py writes it)."""
    rows = []
    base = {"author": row["author"], "name": row["name"], "subreddit": row["subreddit"], "created_utc": row["created_utc"]}
    if is_comment:  # flairs count on comments only, as in steps 3-10
        for claim in flair_claims(row, notes):
            birth = claim.pop("birth")
            rows.append({**base, **claim, "birth_lo": birth[0] if birth else None, "birth_hi": birth[1] if birth else None})
    text = row["text"] or ""
    if text in REMOVED:
        return rows
    found = statements.claims(text, row["subreddit"], row["created_utc"])
    if found:
        cleaned = statements.clean(text)
        for claim in found:
            start, end = claim["start"], claim["end"]
            context = (cleaned[max(0, start - CONTEXT):start] + "⟦" + cleaned[start:end] + "⟧"
                       + cleaned[end:end + CONTEXT]).replace("\n", " ")
            birth = claim["value"] if claim["family"] == "age" else None
            rows.append({**base, "family": claim["family"],
                         "value": f"{birth[0]}-{birth[1]}" if birth else claim["value"],
                         "birth_lo": birth[0] if birth else None, "birth_hi": birth[1] if birth else None,
                         "rule": claim["rule"], "context": context})
    return rows


def scan(path: str) -> tuple[list[dict], dict[str, list[int]], dict[tuple[str, str, str], int]]:
    global NOTES
    if NOTES is None:
        NOTES = step10.flair_annotations(step10.HERE)
    is_comment = Path(path).parent.name == "comments"
    rows, users, flairs = [], defaultdict(lambda: [0, 0, 2**62, 0]), defaultdict(int)
    for row in (row for batch in pq.ParquetFile(path).iter_batches(batch_size=20_000) for row in batch.to_pylist()):
        user = users[row["author"]]
        user[0 if is_comment else 1] += 1
        user[2], user[3] = min(user[2], row["created_utc"]), max(user[3], row["created_utc"])
        if is_comment and row["flair"]:
            flairs[(row["author"], str(row["subreddit"]).casefold(), str(row["flair"]).strip())] += 1
        rows += claims_of(row, is_comment, NOTES)
    return rows, dict(users), dict(flairs)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--workers", type=int, default=6)
    parser.add_argument("--data", type=Path, default=DATA)
    args = parser.parse_args()
    files = sorted(str(path) for path in (args.data / "histories").glob("*/*.parquet"))
    started, claims, users, flairs = time.monotonic(), [], defaultdict(lambda: [0, 0, 2**62, 0]), defaultdict(int)
    print(f"{datetime.now():%H:%M:%S} {len(files)} files", flush=True)
    with multiprocessing.Pool(args.workers) as pool:
        for done, (rows, seen, counts) in enumerate(pool.imap_unordered(scan, sorted(files, key=lambda f: -Path(f).stat().st_size)), 1):
            claims += rows
            for key, n in counts.items():
                flairs[key] += n
            for author, (comments, submissions, first, last) in seen.items():
                user = users[author]
                user[0] += comments
                user[1] += submissions
                user[2], user[3] = min(user[2], first), max(user[3], last)
            if done % 50 == 0:
                print(f"{datetime.now():%H:%M:%S} {done}/{len(files)} files, {len(claims):,} pieces of evidence", flush=True)
    claims.sort(key=lambda row: (row["author"], row["created_utc"], row["name"], row["family"], row["rule"], row["value"]))
    out = args.data / "evidence"
    out.mkdir(parents=True, exist_ok=True)
    pq.write_table(pa.Table.from_pylist(claims, schema=CLAIMS), out / "claims.parquet", compression="zstd")
    pq.write_table(pa.Table.from_pylist(
        [{"author": author, "comments": c, "submissions": s, "first_utc": first, "last_utc": last}
         for author, (c, s, first, last) in sorted(users.items())], schema=USERS), out / "users.parquet", compression="zstd")
    pq.write_table(pa.Table.from_pylist(
        [{"author": author, "subreddit": subreddit, "flair": flair, "n": n} for (author, subreddit, flair), n in sorted(flairs.items())],
        schema=FLAIRS), out / "flairs.parquet", compression="zstd")
    items = sum(c + s for c, s, _first, _last in users.values())
    print(f"{datetime.now():%H:%M:%S} {len(users):,} users, {items:,} comments and submissions, {len(claims):,} pieces of "
          f"evidence ({(time.monotonic() - started) / 60:.1f} min)")


if __name__ == "__main__":
    main()
