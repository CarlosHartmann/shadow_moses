"""How many target comments are by writers whose age the statement layer knows.

For H8 (H9 when this was written), which the author put to young commenters on 2026-12-10 (../analysis_plan.txt).
The script counts comments and their writers and nothing about the anaphora. It prints
only and writes no file.

    poetry run python 0-assets/main_study/F-analysis/check/age_of_comment_writers.py
"""

from pathlib import Path

import duckdb

MAIN = Path(__file__).resolve().parents[2]
COMMENTS = MAIN / "D-item-selection" / "15-language-filter" / "data" / "target_comments.parquet"
LAYER = MAIN / "B-speakers" / "11-statement-layer" / "data" / "all" / "statement_layer.parquet"

QUERY = f"""
    select case when layer.author is null then 'not in the layer'
                when list_contains(layer.groups, 'age_young') then 'young (born 1981 or later)'
                when list_contains(layer.groups, 'age_old') then 'old (born 1980 or earlier)'
                else 'age not known' end as age,
           count(*) as comments,
           count(distinct comments.author) as users
    from read_parquet('{COMMENTS}') as comments
    left join read_parquet('{LAYER}') as layer on layer.author = comments.author
    group by all
    order by comments desc
"""


def main() -> None:
    rows = duckdb.connect().sql(QUERY).fetchall()
    total = sum(comments for _, comments, _ in rows)
    print(f"{'age of the writer':<28}{'comments':>12}{'share':>8}{'users':>10}{'comments per user':>20}")
    for age, comments, users in rows:
        print(f"{age:<28}{comments:>12,}{comments / total:>8.0%}{users:>10,}{comments / users:>20.1f}")
    print(f"{'all':<28}{total:>12,}")


if __name__ == "__main__":
    main()
