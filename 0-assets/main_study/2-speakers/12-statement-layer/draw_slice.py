"""Step 12, part 1: draw the users of the pilot.

Takes the users with a history (../07-unique-usernames-and-subreddits/unique_usernames.txt, in lower
case), leaves out the bot accounts of step 8 (../../3-discussion-threads/08-full-contexts/programmatic/work/bots/) and keeps
those whose name hashes into [--low, --high): the sha1 of the name as a fraction, as for the samples
of step 11, so the slice does not depend on the order of the list and any part of it can be drawn
again.

Writes data/slice_users.tsv (gitignored): author, fraction, and rule_user (1 for the users of
../10-discussion-users/pre2012_rule_users.tsv, on whom the rules of step 11 were developed; they are
kept out of the samples of this step).

Run: poetry run python 0-assets/main_study/2-speakers/12-statement-layer/draw_slice.py [--low 0 --high 0.05]
"""

from __future__ import annotations

import argparse
import hashlib
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
MAIN = HERE.parents[1]
sys.path.insert(0, str(MAIN / "shared"))
from steps import step_dir  # noqa: E402

USERNAMES = step_dir("07") / "unique_usernames.txt"
BOTS = step_dir("08") / "programmatic" / "work" / "bots" / "bot_accounts.tsv"
RULE_USERS = step_dir("10") / "pre2012_rule_users.tsv"
DATA = HERE / "data"


def fraction(author: str) -> float:
    """Where a user name falls in [0, 1): the same hash as in step 11 (check_sample.fraction)."""
    return int(hashlib.sha1(author.encode()).hexdigest()[:12], 16) / 16**12


def first_column(path: Path) -> set[str]:
    with open(path, encoding="utf-8") as handle:
        next(handle)
        return {line.split("\t", 1)[0].lower() for line in handle if line.strip()}


def draw(names, low: float, high: float, bots: set[str] = frozenset()) -> list[tuple[str, float]]:
    """The users of the slice with their fractions, in name order; every name once, in lower case."""
    users = {name.strip().lower() for name in names} - {""} - set(bots)
    return sorted((author, value) for author, value in ((author, fraction(author)) for author in users) if low <= value < high)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--low", type=float, default=0.0)
    parser.add_argument("--high", type=float, default=0.05)
    parser.add_argument("--data", type=Path, default=DATA)
    args = parser.parse_args()
    with open(USERNAMES, encoding="utf-8") as handle:
        names = handle.read().splitlines()
    bots, rule_users = first_column(BOTS), first_column(RULE_USERS)
    users = draw(names, args.low, args.high, bots)
    args.data.mkdir(parents=True, exist_ok=True)
    with open(args.data / "slice_users.tsv", "w", encoding="utf-8") as handle:
        handle.write("author\tfraction\trule_user\n")
        handle.writelines(f"{author}\t{value:.6f}\t{int(author in rule_users)}\n" for author, value in users)
    distinct = len({name.strip().lower() for name in names} - {""})
    print(f"{len(names):,} names, {distinct:,} distinct in lower case, {len(bots):,} bot accounts left out; "
          f"{len(users):,} users in [{args.low}, {args.high}), {sum(author in rule_users for author, _value in users):,} "
          f"of them users of the pre-2012 rule")


if __name__ == "__main__":
    main()
