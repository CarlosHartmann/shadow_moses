"""Step 11, part 1: copy the comment and submission histories of the users to be checked.

The users are those of ../10-discussion-users/pre2012_rule_users.tsv: only the pre-2012 subreddit
rule of step 3a puts them in a group, and step 10 no longer accepts that. Their histories are in
the "OP sayer histories" that step 9 scanned (all authors of study comments, one file per month and
stream on two external disks, about 500 GB compressed; see ../09-native-speakers/notes.txt). This
script reads every file once and keeps the items of the listed users, so that the later parts of
this step can be rerun in minutes without the disks.

Output (gitignored): data/histories/{comments,submissions}/R[CS]_<year>-<month>.parquet with the
columns name (t1_... or t3_...), author (lower case), subreddit, created_utc, flair, score and text
(the body of a comment; title and selftext of a submission, separated by an empty line), and
data/extract.log. A file that is already there is not read again, so the run can be stopped and
started again at any time.

Run: poetry run python 0-assets/main_study/2-speakers/11-pre-2012-history-check/extract_histories.py [--workers N]
(--workers is 4 by default; the run of 2026-11-18 used --workers 5 and took 96 minutes.)
Both history disks must be mounted: their paths are fixed in ../09-native-speakers/scan_histories.py
(INPUT_ROOTS), and the script stops if one of them is missing.
Step 12 runs it for its own users with --users and --output.
"""

from __future__ import annotations

import argparse
import io
import json
import multiprocessing
import re
import sys
import time
from datetime import datetime
from pathlib import Path

import pyarrow as pa
import pyarrow.parquet as pq
import zstandard

HERE = Path(__file__).resolve().parent
MAIN = HERE.parents[1]
sys.path.insert(0, str(MAIN / "shared"))
from steps import step_dir  # noqa: E402
sys.path.insert(0, str(step_dir("09")))
import scan_histories  # noqa: E402  (the list of history files)

USERS = step_dir("10") / "pre2012_rule_users.tsv"
OUTPUT = HERE / "data"
AUTHOR_KEY = b'"author": "'
BATCH = 50_000  # rows written at a time
MONTH = re.compile(r"_(R[CS]_\d{4}-\d{2})\.zst\.jsonl")  # the month and stream in the name of a history file
SCHEMA = pa.schema([("name", pa.string()), ("author", pa.string()), ("subreddit", pa.string()),
                    ("created_utc", pa.int64()), ("flair", pa.string()), ("score", pa.int64()),
                    ("text", pa.string())])


def load_users(path: Path = USERS) -> frozenset[bytes]:
    with open(path, encoding="utf-8") as handle:
        next(handle)
        return frozenset(line.split("\t", 1)[0].lower().encode() for line in handle if line.strip())


def author_of(line: bytes) -> bytes | None:
    """The author of a JSON line, lower case, without parsing the line where the usual layout is found."""
    start = line.find(AUTHOR_KEY)
    if start >= 0:
        start += len(AUTHOR_KEY)
        end = line.find(b'"', start)
        if end > start:
            return line[start:end].lower()
    try:
        author = json.loads(line).get("author")
    except ValueError:
        return None
    return str(author).lower().encode() if author else None


def row_of(item: dict, stream: str) -> dict:
    if stream == "comments":
        name, text = f"t1_{item['id']}", item.get("body") or ""
    else:
        name = f"t3_{item['id']}"
        text = "\n\n".join(part for part in (item.get("title") or "", item.get("selftext") or "") if part)
    score = item.get("score")
    return {"name": name, "author": str(item["author"]).lower(), "subreddit": item.get("subreddit"),
            "created_utc": int(float(item["created_utc"])), "flair": item.get("author_flair_text"),
            "score": int(score) if isinstance(score, (int, float)) else None, "text": text}


def open_lines(path: Path):
    if path.name.endswith(".zst"):
        raw = open(path, "rb")
        return io.BufferedReader(zstandard.ZstdDecompressor(max_window_size=2**31).stream_reader(raw), 16 * 1024 * 1024)
    return open(path, "rb", buffering=16 * 1024 * 1024)


def extract(task: tuple[str, str, str, frozenset[bytes]]) -> tuple[str, int, int, float]:
    source, stream, target, users = task
    started, lines, kept, rows = time.monotonic(), 0, 0, []
    temporary = Path(target).with_suffix(".tmp")
    with open_lines(Path(source)) as handle, pq.ParquetWriter(temporary, SCHEMA, compression="zstd") as writer:
        for line in handle:
            lines += 1
            if author_of(line) in users:
                rows.append(row_of(json.loads(line), stream))
                if len(rows) == BATCH:  # written in parts: a month of many users does not fit in memory
                    writer.write_table(pa.Table.from_pylist(rows, schema=SCHEMA))
                    kept, rows = kept + len(rows), []
        if rows:
            writer.write_table(pa.Table.from_pylist(rows, schema=SCHEMA))
    temporary.rename(target)
    return target, lines, kept + len(rows), time.monotonic() - started


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument("--output", type=Path, default=OUTPUT)
    parser.add_argument("--users", type=Path, default=USERS,
                        help="a tab-separated table with a header line and the user names in its first column")
    args = parser.parse_args()
    users = load_users(args.users)
    files = scan_histories.discover_files()
    tasks, targets = [], set()
    for file in sorted(files, key=lambda f: -f["size"]):
        folder = args.output / "histories" / file["stream"]
        folder.mkdir(parents=True, exist_ok=True)
        target = folder / (MONTH.search(Path(file["path"]).name).group(1) + ".parquet")
        if target in targets:
            raise SystemExit(f"Two history files for {target.name}: {file['path']}")
        targets.add(target)
        if not target.exists():
            tasks.append((file["path"], file["stream"], str(target), users))

    def log(message: str) -> None:
        line = f"{datetime.now():%Y-%m-%d %H:%M:%S} {message}"
        print(line, flush=True)
        with open(args.output / "extract.log", "a", encoding="utf-8") as handle:
            handle.write(line + "\n")

    log(f"{len(users):,} users; {len(files)} history files, {len(tasks)} still to read; {args.workers} workers")
    started, lines_total, rows_total = time.monotonic(), 0, 0
    with multiprocessing.Pool(args.workers) as pool:
        for done, (target, lines, rows, seconds) in enumerate(pool.imap_unordered(extract, tasks), start=1):
            lines_total += lines
            rows_total += rows
            log(f"{done}/{len(tasks)} {Path(target).parent.name}/{Path(target).name[-18:]}: {lines:,} lines, "
                f"{rows:,} kept, {seconds / 60:.1f} min (in all {lines_total:,} lines, {rows_total:,} kept, "
                f"{(time.monotonic() - started) / 60:.0f} min)")
    log("done")


if __name__ == "__main__":
    main()
