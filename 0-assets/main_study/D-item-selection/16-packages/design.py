"""Step 16: the values that decide which comments are drawn, in one place.

draw_packages.py, package_counts.py and the power calculation read them here. They are the author's
decisions (notes.txt, "The author's answers" and what follows it; ../../decisions_taken.txt,
2026-12-08). A value that is not fixed yet is None, and nothing can be drawn with it.
"""

from __future__ import annotations

from fractions import Fraction

# Three orders of the comments, each the order of md5(seed + comment id). They are independent of each other.
SEED = "packages-2026-12-05:"                       # the order in which the comments of a cell are drawn
USER_SEED = "packages-2026-12-05:user-cap:"         # which comments of a user and year the cap per user keeps
SUBREDDIT_SEED = "packages-2026-12-05:subreddit-cap:"  # which comments of a subreddit the cap per subreddit keeps

# The groups that have cells, by family. Comparisons are made only inside a family; the baseline can serve
# as a third in any of them. Age is taken in generations (age_young and age_old have no cells); the silent
# generation is dropped; the boomers have cells and no quota. L1 and L2 are the labels of step 8.
FAMILIES = {
    "gender": ("gender_male", "gender_female"),
    "age": ("age_Z", "age_millennial", "age_X", "age_boomer"),
    "political": ("political_progressive", "political_conservative"),
    "gender_political": ("gender_political_progressive", "gender_political_conservative"),
    "language": ("L1", "L2"),
    "baseline": ("baseline",),
}
GROUPS = tuple(group for groups in FAMILIES.values() for group in groups)
FAMILY_OF = {group: family for family, groups in FAMILIES.items() for group in groups}

# A cell is a group in a year. The comments are those of 2010-01 to 2021-09.
YEARS = tuple(str(year) for year in range(2010, 2022))

# The cap per user: the most comments that one user gives to a group in one year. 1 in the baseline. In the
# other groups it is the smallest value with which the quotas can be met; the power calculation names it.
# The groups of a family have the same cap; it can differ between families (the author, 2026-12-08).
USER_CAP: dict[str, int | None] = {group: None for group in GROUPS}
USER_CAP["baseline"] = 1
CANDIDATE_CAPS = (1, 2, 3, 5, 10)  # the caps for which cells.tsv says what a cell would have

# The cap per subreddit: the largest share of a cell's list that one subreddit may have.
SUBREDDIT_SHARE = Fraction(1, 10)
