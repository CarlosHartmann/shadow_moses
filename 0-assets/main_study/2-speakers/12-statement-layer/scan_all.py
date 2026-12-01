"""Step 12, part 3: collect the evidence for all users, straight from the history files.

The histories of all users (3.07 billion comments and submissions, see ../09-native-speakers) do not
fit on the local disk as a copy, so this script does in one pass what extract_histories.py and
find_evidence.py of step 11 do in two for a list of users: it reads every history file once and
keeps only the evidence. The rules and the code that finds the evidence in a comment are step 11's
(find_evidence.claims_of). Two things differ from find_evidence.py, neither of which changes a
decision:
- a relevant flair is recorded once per month, user, subreddit, flair and birth-year range, not once
  per comment (in the slice five of six pieces of evidence were such repeats);
- flairs.parquet (every flair of a user, for the annotators' sheets) is not written.

Users: those of DATA/slice_users.tsv, written by `draw_slice.py --low 0 --high 1 --data DATA` (all
users of step 7's list without the bot accounts).

Output in DATA/evidence/ (gitignored):
- parts/{claims,users}_{stream}_{month}.parquet: one pair per history file. A month that is there is
  not read again, so the run can be stopped and started again at any time;
- claims.parquet (sorted by author; the columns of find_evidence.py) and users.parquet, written when
  every history file has been read. The parts are kept.
A history disk that is not mounted is waited for (--wait, the default); with --no-wait the script
stops after the files it can reach.

Run: poetry run python 0-assets/main_study/2-speakers/12-statement-layer/scan_all.py [--workers N]
(--workers is 7 by default. The run of 2026-11-25 and 26 used --workers 8 and read for 7 hours
24 minutes: 4 h 52 min for the first disk, 2 h 32 min for the second; "about 11 hours with 7
workers" was the estimate before it. Log in DATA/scan.log.)
"""

from __future__ import annotations

import argparse
import multiprocessing
import sys
import time
from collections import defaultdict
from datetime import datetime
from pathlib import Path

import duckdb
import orjson
import pyarrow as pa
import pyarrow.parquet as pq

HERE = Path(__file__).resolve().parent
MAIN = HERE.parents[1]
sys.path.insert(0, str(MAIN / "shared"))
from steps import step_dir  # noqa: E402
sys.path.insert(0, str(step_dir("11")))
sys.path.insert(0, str(step_dir("09")))
import extract_histories as extract  # noqa: E402
import find_evidence  # noqa: E402
import scan_histories  # noqa: E402
from find_evidence import step10  # noqa: E402

DATA = HERE / "data" / "all"
BATCH = 50_000
USERS: frozenset[bytes] = frozenset()  # per worker
NOTES = None


def start_worker(users_path: str) -> None:
    global USERS, NOTES
    USERS = extract.load_users(Path(users_path))
    NOTES = step10.flair_annotations(step10.HERE)


def scan(task: tuple[str, str, str, str]) -> tuple[str, int, int, int, float]:
    """One history file: its evidence and the activity of its users, written as a pair of parts."""
    source, stream, claims_path, users_path = task
    started, is_comment = time.monotonic(), stream == "comments"
    lines = kept = written = 0
    users, rows, flairs_seen = defaultdict(lambda: [0, 0, 2**62, 0]), [], set()
    temporary = Path(claims_path).with_suffix(".tmp")
    with extract.open_lines(Path(source)) as handle, pq.ParquetWriter(temporary, find_evidence.CLAIMS, compression="zstd") as writer:
        for line in handle:
            lines += 1
            if extract.author_of(line) not in USERS:
                continue
            row = extract.row_of(orjson.loads(line), stream)
            kept += 1
            user = users[row["author"]]
            user[0 if is_comment else 1] += 1
            user[2], user[3] = min(user[2], row["created_utc"]), max(user[3], row["created_utc"])
            for claim in find_evidence.claims_of(row, is_comment, NOTES):
                if claim["family"] == "flair":
                    key = (claim["author"], claim["subreddit"], claim["value"], claim["birth_lo"], claim["birth_hi"], claim["context"])
                    if key in flairs_seen:
                        continue
                    flairs_seen.add(key)
                rows.append(claim)
            if len(rows) >= BATCH:
                writer.write_table(pa.Table.from_pylist(rows, schema=find_evidence.CLAIMS))
                written, rows = written + len(rows), []
        if rows:
            writer.write_table(pa.Table.from_pylist(rows, schema=find_evidence.CLAIMS))
            written += len(rows)
    pq.write_table(pa.Table.from_pylist(
        [{"author": author, "comments": c, "submissions": s, "first_utc": first, "last_utc": last}
         for author, (c, s, first, last) in sorted(users.items())], schema=find_evidence.USERS), users_path, compression="zstd")
    temporary.rename(claims_path)  # last: the claims file marks the month as done
    return claims_path, lines, kept, written, time.monotonic() - started


def history_files() -> tuple[list[dict], list[Path]]:
    """The history files that can be reached, and the folders that cannot (a disk that is not mounted)."""
    files, missing = [], []
    for root in scan_histories.INPUT_ROOTS:
        if not root.is_dir():
            missing.append(root)
            continue
        for stream in scan_histories.STREAMS:
            for path in sorted((root / stream).iterdir()):
                if not path.name.startswith(".") and path.name.endswith((".jsonl", ".jsonl.zst")):
                    files.append({"path": str(path), "stream": stream, "size": path.stat().st_size,
                                  "month": extract.MONTH.search(path.name).group(1)})
    return files, missing


def merge(parts: Path, out: Path, memory: str) -> tuple[int, int]:
    """All parts as one sorted table of evidence and one table of users."""
    con = duckdb.connect()
    con.execute(f"SET memory_limit = '{memory}'")
    con.execute(f"SET temp_directory = '{out / 'duckdb_tmp'}'")
    con.execute("SET preserve_insertion_order = true")
    con.execute(f"""COPY (SELECT author, sum(comments)::BIGINT AS comments, sum(submissions)::BIGINT AS submissions,
                                 min(first_utc)::BIGINT AS first_utc, max(last_utc)::BIGINT AS last_utc
                          FROM read_parquet('{parts}/users_*.parquet') GROUP BY author ORDER BY author)
                    TO '{out / 'users.parquet'}' (FORMAT parquet, COMPRESSION zstd)""")
    con.execute(f"""COPY (SELECT * FROM read_parquet('{parts}/claims_*.parquet')
                          ORDER BY author, created_utc, name, family, rule, value)
                    TO '{out / 'claims.parquet'}' (FORMAT parquet, COMPRESSION zstd, ROW_GROUP_SIZE 100000)""")
    users = con.execute(f"SELECT count(*) FROM '{out / 'users.parquet'}'").fetchone()[0]
    return users, pq.ParquetFile(out / "claims.parquet").metadata.num_rows


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--workers", type=int, default=7)
    parser.add_argument("--data", type=Path, default=DATA)
    parser.add_argument("--wait", action=argparse.BooleanOptionalAction, default=True,
                        help="wait for a history disk that is not mounted")
    parser.add_argument("--only", help="read only the history files whose month contains this text (for a trial)")
    parser.add_argument("--memory", default="6GB", help="memory for the final sort")
    args = parser.parse_args()
    users_path = args.data / "slice_users.tsv"
    if not users_path.exists():
        raise SystemExit(f"{users_path} is missing: run draw_slice.py --low 0 --high 1 --data {args.data}")
    out = args.data / "evidence"
    parts = out / "parts"
    parts.mkdir(parents=True, exist_ok=True)

    def log(message: str) -> None:
        line = f"{datetime.now():%Y-%m-%d %H:%M:%S} {message}"
        print(line, flush=True)
        with open(args.data / "scan.log", "a", encoding="utf-8") as handle:
            handle.write(line + "\n")

    started, lines_total, kept_total, claims_total, finished = time.monotonic(), 0, 0, 0, 0
    with multiprocessing.Pool(args.workers, initializer=start_worker, initargs=(str(users_path),)) as pool:
        while True:
            files, missing = history_files()
            if args.only:
                files = [file for file in files if args.only in file["month"]]
            names = [f"{file['stream']}_{file['month']}" for file in files]
            if len(set(names)) != len(names):
                raise SystemExit("Two history files for the same month and stream")
            tasks = [(file["path"], file["stream"], str(parts / f"claims_{name}.parquet"), str(parts / f"users_{name}.parquet"))
                     for file, name in sorted(zip(files, names), key=lambda pair: -pair[0]["size"])
                     if not (parts / f"claims_{name}.parquet").exists()]
            log(f"{len(files)} history files within reach, {len(tasks)} still to read; {args.workers} workers"
                + (f"; not mounted: {', '.join(str(root) for root in missing)}" if missing else ""))
            for target, lines, kept, claims, seconds in pool.imap_unordered(scan, tasks):
                lines_total, kept_total, claims_total, finished = lines_total + lines, kept_total + kept, claims_total + claims, finished + 1
                log(f"{finished} {Path(target).stem}: {lines:,} lines, {kept:,} of the users, {claims:,} pieces of evidence, "
                    f"{seconds / 60:.1f} min (in all {lines_total:,} lines, {(time.monotonic() - started) / 60:.0f} min)")
            if not missing or not args.wait:
                break
            log(f"waiting for {', '.join(str(root) for root in missing)}")
            while any(not root.is_dir() for root in missing):
                time.sleep(60)
    if missing or args.only:
        log("not every history file was read: claims.parquet and users.parquet are not written")
        return
    log("all history files read; sorting the evidence")
    users, claims = merge(parts, out, args.memory)
    log(f"done: {users:,} users, {claims:,} pieces of evidence in {out / 'claims.parquet'} ({(time.monotonic() - started) / 60:.0f} min)")


if __name__ == "__main__":
    main()
