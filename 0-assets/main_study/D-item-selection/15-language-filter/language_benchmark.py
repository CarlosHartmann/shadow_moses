"""Step 15, part 3: the sample in which the author says whether a comment is in English.

Comments that are not in English are rare, so a sample in which every comment has the same chance
would hold too few of them to measure anything. The sample is therefore drawn from four parts of
data/language.parquet (detect_language.py), STRATA, and only from comments that passed the screen of
step 14 (../14-moderation-filter/data/comments.parquet): the others are shown to nobody.
- both: both detectors give another language than English;
- one: exactly one of them does;
- near: both say English, and the comment is in a subreddit where the detectors agree on another
  language for at least NEAR_SHARE of the comments (of at least NEAR_COMMENTS): the places where a
  missed comment is most likely;
- rest: every other comment with letters.
Within a part the order is that of md5(SEED + comment id), so the draw can be repeated and
extended; the rows of the workbook are in the order of a second hash, md5("rows:" + SEED + comment id),
so that a part cannot be told from the place of a row. How many comments each part has in the material is written to
benchmark_strata.tsv; with it, figures from the sample can be weighted back to the material.

The author labels the sample on a page (annotate_language.py), which shows neither the part a
comment was drawn from nor what a detector or a language model said. Until 2026-12-03 this script
also wrote a workbook for that (annotation/language_benchmark.xlsx); the author's labels were
carried over to the page's file and the workbook was removed.

The sample is on record in annotation/language_sample.tsv (every column of an item but the text):
the labels refer to the item numbers, so the comments behind the numbers must not change when the
tables before this step are made anew. If that file is there, the script takes its comments as
they are and only fetches their texts; it draws only if the file is missing. benchmark_strata.tsv
is written at the draw and says how many comments each part had in the material then, which is
what figures from the sample are weighted with.

Writes
- data/benchmark/items.parquet (gitignored): item (L0001 ...), stratum, id, link_id, subreddit,
  month, the detectors' answers, body;
- at a draw: annotation/language_sample.tsv, and benchmark_strata.tsv (per part, the comments in the
  material and in the sample).

Run: poetry run python 0-assets/main_study/D-item-selection/15-language-filter/language_benchmark.py
"""

from __future__ import annotations

import csv
import hashlib
import sys
from pathlib import Path

import duckdb
import pyarrow as pa
import pyarrow.parquet as pq

HERE = Path(__file__).resolve().parent
MAIN = HERE.parents[1]
sys.path.insert(0, str(MAIN / "shared"))
from steps import step_dir  # noqa: E402
from workbooks import number  # noqa: E402

WORK = step_dir("13") / "work"
PASSED = step_dir("14") / "data" / "comments.parquet"  # the comments that passed the screen of step 14
SEED = "language-2026-12-01:"
KEY = HERE / "annotation" / "language_sample.tsv"
KEY_COLUMNS = ("item", "stratum", "id", "link_id", "subreddit", "month", "letters", "fasttext", "fasttext_score", "lingua", "lingua_score")
STRATA = {"both": 100, "one": 100, "near": 50, "rest": 50}
NEAR_SHARE, NEAR_COMMENTS = 0.2, 25
LANGUAGES = ("english", "not_english", "unclear")
STRATUM = """CASE WHEN fasttext <> 'en' AND lingua <> 'en' THEN 'both' WHEN fasttext <> 'en' OR lingua <> 'en' THEN 'one'
                  WHEN subreddit IN (SELECT subreddit FROM near) THEN 'near' ELSE 'rest' END"""


def strata(con: duckdb.DuckDBPyConnection, language: str, comments: str) -> None:
    """The table `parts` in con: every comment with letters, with its part of the material."""
    con.execute(f"CREATE TABLE joined AS SELECT l.*, c.subreddit, c.month, c.link_id FROM read_parquet('{language}') l "
                f"JOIN read_parquet('{comments}') c USING (id) WHERE l.letters > 0")
    con.execute(f"""CREATE TABLE near AS SELECT subreddit FROM joined GROUP BY subreddit
                    HAVING count(*) >= {NEAR_COMMENTS} AND avg(CAST(fasttext <> 'en' AND lingua <> 'en' AS INT)) >= {NEAR_SHARE}""")
    con.execute(f"CREATE TABLE parts AS SELECT {STRATUM} AS stratum, * FROM joined")


def draw(con: duckdb.DuckDBPyConnection, texts: str, sizes: dict[str, int] = STRATA) -> list[dict]:
    wanted = " OR ".join(f"(stratum = '{name}' AND place <= {size})" for name, size in sizes.items())
    picked = con.execute(f"""SELECT stratum, id, link_id, subreddit, month, letters, fasttext, fasttext_score, lingua, lingua_score
        FROM (SELECT *, row_number() OVER (PARTITION BY stratum ORDER BY md5('{SEED}' || id)) AS place FROM parts) WHERE {wanted}""").fetchall()
    ids = ", ".join(str(number(row[1])) for row in picked) or "NULL"
    bodies = dict(con.execute(f"SELECT id, body FROM read_parquet('{texts}') WHERE id IN ({ids})").fetchall())
    # A second hash for the order of the rows: by the hash of the draw, the parts would follow each other, the largest first.
    picked.sort(key=lambda row: hashlib.md5(("rows:" + SEED + row[1]).encode()).hexdigest())
    names = ("stratum", "id", "link_id", "subreddit", "month", "letters", "fasttext", "fasttext_score", "lingua", "lingua_score")
    return [{"item": f"L{place:04d}", **dict(zip(names, row)), "body": bodies[number(row[1])]} for place, row in enumerate(picked, start=1)]


def read_key(path: Path) -> list[dict]:
    """The sample as the key file has it: every column of an item but the text of the comment."""
    with path.open(newline="", encoding="utf-8") as handle:
        return [{**row, "letters": int(row["letters"]), "fasttext_score": float(row["fasttext_score"]), "lingua_score": float(row["lingua_score"])}
                for row in csv.DictReader(handle, delimiter="\t")]


def write_key(path: Path, items: list[dict]) -> None:
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle, delimiter="\t", lineterminator="\n")
        writer.writerow(KEY_COLUMNS)
        writer.writerows([item[name] for name in KEY_COLUMNS] for item in items)


def main() -> None:
    con = duckdb.connect()
    texts = str(WORK / "texts" / "RC" / "*.parquet")
    (HERE / "data" / "benchmark").mkdir(parents=True, exist_ok=True)
    if KEY.exists():  # the sample is on record: its comments are taken as they are, and only their texts are fetched
        items = read_key(KEY)
        ids = ", ".join(str(number(item["id"])) for item in items)
        bodies = dict(con.execute(f"SELECT id, body FROM read_parquet('{texts}') WHERE id IN ({ids})").fetchall())
        items = [{**item, "body": bodies[number(item["id"])]} for item in items]
        pq.write_table(pa.Table.from_pylist(items), HERE / "data" / "benchmark" / "items.parquet", compression="zstd")
        print(f"{len(items)} comments of the sample on record ({KEY.name}); benchmark_strata.tsv is left as it was written at the draw")
        return
    strata(con, str(HERE / "data" / "language.parquet"), str(PASSED))
    items = draw(con, texts)
    write_key(KEY, items)
    pq.write_table(pa.Table.from_pylist(items), HERE / "data" / "benchmark" / "items.parquet", compression="zstd")
    sizes = dict(con.execute("SELECT stratum, count(*) FROM parts GROUP BY 1").fetchall())
    lines = ["part\tcomments in the material\tcomments in the sample"] + [
        f"{name}\t{sizes.get(name, 0)}\t{sum(item['stratum'] == name for item in items)}" for name in STRATA]
    lines.append(f"subreddits of the part 'near'\t{con.execute('SELECT count(*) FROM near').fetchone()[0]}\t")
    (HERE / "benchmark_strata.tsv").write_text("\n".join(lines) + "\n")
    print("\n".join(lines))

if __name__ == "__main__":
    main()
