"""Step 19, a check for the power calculation: how alike the anaphora of one comment are, on the author's benchmark.

The tests count every anaphor once (the author, 2026-12-13), while the simulation of step 16 drew
"they" once per comment. How many comments the unweighted test needs for the same precision depends
on how alike the anaphora of a comment are. This prints, over all benchmark comments together and
without any group: the counted words per comment, the share of "they" among them, the likeness within
a comment (intraclass correlation, one-way) and the factor by which the variance of the share among
the anaphora exceeds p(1-p)/comments, which is what one draw per comment has.

It reads the author's labels (annotation/anaphora_labels.tsv, anaphora_candidates.tsv) and writes nothing.
Run: poetry run python 0-assets/main_study/E-annotation/19-anaphora-annotation/check/alike_within_comment.py
"""

import csv
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(HERE), str(HERE.parents[1] / "shared")]
from anaphora_models import kind  # noqa: E402


def factor(comments: list[tuple[int, int]]) -> tuple[float, float, float]:
    """comments: (counted words, of them "they") -> the share, the likeness within a comment and the factor on the variance."""
    count, words = len(comments), sum(n for n, _ in comments)
    share = sum(they for _, they in comments) / words
    between = sum((they - n * share) ** 2 for n, they in comments)  # the squared sums per comment: what a cluster-robust error uses
    variance_factor = (between / words ** 2) / (share * (1 - share) / count)
    # one-way intraclass correlation from the comments with two and more words (ANOVA estimator)
    several = [(n, they) for n, they in comments if n > 1]
    total, k = sum(n for n, _ in several), len(several)
    mean = sum(they for _, they in several) / total
    ms_between = sum(n * (they / n - mean) ** 2 for n, they in several) / (k - 1)
    ms_within = sum(they * (1 - they / n) for n, they in several) / (total - k)
    n0 = (total - sum(n * n for n, _ in several) / total) / (k - 1)
    return share, (ms_between - ms_within) / (ms_between + (n0 - 1) * ms_within), variance_factor


def main() -> None:
    words = {}
    for row in csv.DictReader((HERE / "annotation" / "anaphora_candidates.tsv").open(encoding="utf-8"), delimiter="\t"):
        words[(row["item"], row["number"])] = row["word"]
    comments = []
    for row in csv.DictReader((HERE / "annotation" / "anaphora_labels.tsv").open(encoding="utf-8"), delimiter="\t"):
        numbers = [number for number in row["anaphora"].split(",") if number.strip() not in ("", "0")]
        if numbers:
            comments.append((len(numbers), sum(kind(words[(row["item"], number.strip())]) == "they" for number in numbers)))
    share, likeness, variance_factor = factor(comments)
    print(f"{len(comments)} comments with counted words, {sum(n for n, _ in comments)} words; {sum(n > 1 for n, _ in comments)} comments with two and more")
    print(f"share of they among the words: {share:.3f}; comments with they and another kind: {sum(0 < they < n for n, they in comments)}")
    print(f"likeness within a comment (intraclass correlation): {likeness:.2f}")
    print(f"variance of the share among the anaphora, as a multiple of p(1-p)/comments: {variance_factor:.2f}")


if __name__ == "__main__":
    main()
