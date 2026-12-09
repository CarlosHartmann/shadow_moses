"""Step 1, a record of the input: the dump files with their sizes and SHA-256 checksums.

The study reads the monthly dumps of Reddit comments (RC_YYYY-MM.zst; step 1 through otacon, step 13
for the texts) and of submissions (RS_YYYY-MM.zst; step 13). They are not part of the repository.
This script lists the files of one folder of dumps in a table with tabs, one line per file in the
order of the names: file, bytes, modified (UTC), sha256. Whoever has dumps of their own can compare
them with the list (shasum -a 256 FILE).

Every file is read once from beginning to end, which takes hours for a whole folder (the comment
dumps are about 2 TB). The table is written anew after each file, so the script can be stopped and
started again: a file that is in the table with the same size and time of change is not read again.

Run: poetry run python 0-assets/main_study/A-raw/01-extraction_stage/dump_checksums.py [--dumps FOLDER] [--out FILE]
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import os
import time
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
DUMPS = Path("/Volumes/rdisk2/redditdata/comments")
COLUMNS = ["file", "bytes", "modified", "sha256"]
BLOCK = 8 * 1024 * 1024


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        while block := handle.read(BLOCK):
            digest.update(block)
    return digest.hexdigest()


def facts(path: Path) -> tuple[str, str]:
    """The size in bytes and the time of the last change (UTC, to the second) of a file, as the table holds them."""
    status = path.stat()
    return str(status.st_size), datetime.fromtimestamp(int(status.st_mtime), timezone.utc).strftime("%Y-%m-%d %H:%M:%S")


def read(table: Path) -> dict[str, dict[str, str]]:
    if not table.exists():
        return {}
    with table.open(newline="", encoding="utf-8") as handle:
        return {row["file"]: row for row in csv.DictReader(handle, delimiter="\t")}


def write(table: Path, rows: dict[str, dict[str, str]]) -> None:
    temporary = table.with_name(table.name + ".tmp")
    with temporary.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, COLUMNS, delimiter="\t", lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows[name] for name in sorted(rows))
    os.replace(temporary, table)


def record(dumps: Path, table: Path, pattern: str = "*.zst", say=print) -> dict[str, dict[str, str]]:
    """Bring the table up to date with the files of the folder; returns its rows by file name.

    A row is kept if its file still has the size and the time of change of the row; a file that is
    new or changed is read; the row of a file that is no longer in the folder is taken out.
    """
    known, rows = read(table), {}
    files = sorted(path for path in dumps.glob(pattern) if path.is_file())
    for path in files:
        size, modified = facts(path)
        row = known.get(path.name)
        if row and (row["bytes"], row["modified"]) == (size, modified):
            rows[path.name] = row
    for path in files:
        if path.name in rows:
            continue
        size, modified = facts(path)
        start = time.time()
        rows[path.name] = {"file": path.name, "bytes": size, "modified": modified, "sha256": sha256(path)}
        write(table, rows)
        seconds = max(time.time() - start, 0.001)
        say(f"{datetime.now():%Y-%m-%d %H:%M:%S}  {path.name}  {int(size):,} bytes  {int(size) / seconds / 1e6:.0f} MB/s  ({len(rows)} of {len(files)})")
    write(table, rows)
    return rows


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--dumps", type=Path, default=DUMPS, help=f"the folder of the dumps (default: {DUMPS})")
    parser.add_argument("--out", type=Path, default=None, help="the table (default: dumps_FOLDERNAME.tsv next to this script)")
    args = parser.parse_args()
    if not args.dumps.is_dir():
        raise SystemExit(f"{args.dumps} is not there (is the volume attached?)")
    table = args.out or HERE / f"dumps_{args.dumps.name}.tsv"
    rows = record(args.dumps, table)
    print(f"{len(rows)} files, {sum(int(row['bytes']) for row in rows.values()):,} bytes: {table}", flush=True)


if __name__ == "__main__":
    main()
