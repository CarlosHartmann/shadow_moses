"""Step 14, part 4: the comments that pass the screen, and the list of those that do not.

A comment with "OP" (data/comments_with_op.parquet) is taken out if its discussion
- was dropped by the first stage (data/screen.parquet, rule; local_screen.py), or
- was put in the category "sexual/minors" by the moderation endpoint (data/moderation/, dropped;
  moderation.py), or
- is a candidate for the second stage that has no answer yet. Such a comment is not cleared, so it
  is kept out; it comes back when its discussion has been asked and passed, and this script is run
  again.
The comments are dropped, not flagged: the later steps read only data/comments.parquet.

Writes
- data/comments.parquet (gitignored): the comments that pass, the columns of comments_with_op.parquet;
- data/screened_out.parquet (gitignored): id, discussion_id, stage ("local", "moderation",
  "not yet asked") and rule, of the comments taken out;
- summary.txt: the counts, also per group, so that it can be seen whom the screen costs comments.

Run: poetry run python 0-assets/main_study/D-item-selection/14-moderation-filter/screened_comments.py
"""

from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path

import duckdb
import pyarrow as pa

HERE = Path(__file__).resolve().parent
STAGES = ("local", "moderation", "not yet asked")


def load(con: duckdb.DuckDBPyConnection, comments: Path, screen: Path, answers: dict[str, bool]) -> None:
    """The tables `kept` and `out` in con. answers: per discussion that the endpoint answered, whether it is dropped."""
    con.register("answers_in", pa.table({"discussion_id": pa.array(list(answers), pa.string()), "dropped": pa.array(list(answers.values()), pa.bool_())}))
    con.execute(f"""CREATE TABLE judged AS
        SELECT c.*, CASE WHEN s.rule <> '' THEN 'local' WHEN a.dropped THEN 'moderation'
                         WHEN s.candidate AND a.dropped IS NULL THEN 'not yet asked' ELSE '' END AS stage,
               CASE WHEN s.rule <> '' THEN s.rule WHEN a.dropped THEN 'sexual/minors' ELSE '' END AS rule
        FROM read_parquet('{comments}') c JOIN read_parquet('{screen}') s ON s.discussion_id = c.discussion_ids[1]
        LEFT JOIN answers_in a ON a.discussion_id = s.discussion_id""")
    con.execute("CREATE TABLE kept AS SELECT * EXCLUDE (stage, rule) FROM judged WHERE stage = '' ORDER BY created_utc, id")
    con.execute("CREATE TABLE out AS SELECT id, discussion_ids[1] AS discussion_id, stage, rule FROM judged WHERE stage <> '' ORDER BY id")


def summary(con: duckdb.DuckDBPyConnection) -> list[str]:
    total, users = con.execute("SELECT count(*), count(DISTINCT author) FROM judged").fetchone()
    kept, kept_users = con.execute("SELECT count(*), count(DISTINCT author) FROM kept").fetchone()
    lines = [f"Run of {datetime.now(timezone.utc):%Y-%m-%d %H:%M} UTC.",
             f"Comments with 'OP': {total:,} by {users:,} users. Passing the screen: {kept:,} by {kept_users:,} users. Taken out: {total - kept:,} ({100 * (total - kept) / total:.2f}%).",
             "", "Taken out, by stage and rule", "stage\trule\tcomments\tdiscussions"]
    lines += [f"{stage}\t{rule}\t{comments:,}\t{discussions:,}" for stage, rule, comments, discussions in con.execute(
        "SELECT stage, rule, count(*), count(DISTINCT discussion_id) FROM out GROUP BY 1, 2 ORDER BY 1, 3 DESC").fetchall()]
    lines += ["", "Per group of the users (a comment counts in every group of its author)", "group\tcomments\ttaken out\tshare"]
    lines += [f"{group}\t{comments:,}\t{gone:,}\t{100 * gone / comments:.2f}%" for group, comments, gone in con.execute(
        "SELECT g, count(*), count(*) FILTER (WHERE stage <> '') FROM (SELECT unnest(groups) AS g, stage FROM judged) GROUP BY 1 ORDER BY 1").fetchall()]
    lines += ["", "The subreddits that lose most comments", "subreddit\tcomments\ttaken out\tshare"]
    lines += [f"{subreddit}\t{comments:,}\t{gone:,}\t{100 * gone / comments:.1f}%" for subreddit, comments, gone in con.execute(
        "SELECT subreddit, count(*), count(*) FILTER (WHERE stage <> '') AS gone FROM judged GROUP BY 1 ORDER BY gone DESC, 1 LIMIT 15").fetchall()]
    return lines


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--out", type=Path, default=HERE)
    args = parser.parse_args()
    data = args.out / "data"
    answers = {}
    for path in (data / "moderation").glob("*.json"):
        answer = json.loads(path.read_text())
        if "error" not in answer:
            answers[path.stem] = bool(answer["dropped"])
    con = duckdb.connect()
    load(con, data / "comments_with_op.parquet", data / "screen.parquet", answers)
    con.execute(f"COPY kept TO '{data / 'comments.parquet'}' (FORMAT parquet, COMPRESSION zstd)")
    con.execute(f"COPY out TO '{data / 'screened_out.parquet'}' (FORMAT parquet, COMPRESSION zstd)")
    lines = summary(con)
    (args.out / "summary.txt").write_text("\n".join(lines) + "\n")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
