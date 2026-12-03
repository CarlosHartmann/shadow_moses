"""Step 14, part 2: the first stage of the screen, on this machine. Discussions that may hold sexual content involving minors.

Why there is a screen at all: the later steps send comments and whole discussions to language
models. The providers of such models forbid sexual content that involves minors, look for it, and
may close an account over it (../../decisions_taken.txt, 2026-12-02). Ordinary adult content is not
the concern, and it is not taken out: removing it would change what the material is.

This stage reads the discussions as step 13 rendered them (that text is what would be sent) and
uses only patterns. Nothing leaves the machine. It does two things.

1. It drops, without asking anybody, the discussions of which it is most likely that they hold such
   content (RULES, the first that applies):
   - "close": a word of EXPLICIT within CLOSE characters of an age under 18 (AGE) or of a word for
     a minor (MINOR_NARROW);
   - "teen subreddit, adult-marked post": the post is marked over 18 in a subreddit for teenagers
     (TEEN);
   - "adult-marked post, age under 18": the post is marked over 18 and an age under 18 is stated
     somewhere in the discussion.
   These are meant to err on the side of dropping: a discussion in which a parent asks about a
   sixteen-year-old's first relationship can be among them.
2. It names the candidates for the second stage (moderation.py), among the other discussions:
   those in which a word of EXPLICIT or ABUSE stands within WIDE characters of an age under 18 or
   of any word for a minor or a child (MINOR_BROAD), and every discussion of a subreddit for
   teenagers that holds a word of EXPLICIT anywhere. Whether these are dropped is decided there.
   (The second kind was a rule of stage 1 at first. The author decided on 2026-12-02 to have them
   checked by the endpoint instead: stage 1 took about 12% of the comments of those subreddits.)

Writes
- data/screen.parquet (gitignored): per discussion, discussion_id, comments (the comments with "OP"
  that it is the discussion of), subreddit, over_18, teen_subreddit, explicit, abuse, age, close,
  wide, rule ("" if stage 1 does not drop it), candidate;
- summary_screen.txt: the counts.

Run: poetry run python 0-assets/main_study/D-item-selection/14-moderation-filter/local_screen.py (about 6 minutes)
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import duckdb

HERE = Path(__file__).resolve().parent
MAIN = HERE.parents[1]
sys.path.insert(0, str(MAIN / "shared"))
from steps import step_dir  # noqa: E402

WORK = step_dir("13") / "work"
CLOSE, WIDE = 120, 400


def word(pattern: str) -> str:
    """The pattern as whole words."""
    return r"\b(?:" + pattern + r")\b"


EXPLICIT = word(r"porn\w*|nudes?|naked|horny|masturbat\w*|jerk(?:ing|ed)? off|jack(?:ing|ed)? off|orgasm\w*|blow ?jobs?|hand ?jobs?|cum(?:ming|shot)?|"
                r"cock|pussy|tits|titties|boobs?|nipples?|clit\w*|erotic\w*|fetish\w*|sexting|sext(?:s|ed)?|hentai|nsfw|boner|erection|dildo|vibrator|"
                r"anal sex|oral sex|have sex|having sex|had sex|sex with|sexually|sexy|lewd|fap\w*|deepthroat\w*|creampie|gangbang\w*|threesome")
ABUSE = word(r"rap(?:e|ed|es|ing|ist)|molest\w*|grop(?:e|ed|ing)|groom(?:ed|ing|er)|pedo\w*|paedo\w*|statutory|child porn|cp")
# An age under 18: "14 years old", "16yo"; "I'm 15", "she's only 13", "turned 17"; "was 16" where the sentence shows that an age is
# meant ("was 16 when", "was 16."); and the tags "(16F)", "[M17]", which have no word boundary at their brackets.
SOFTENER = r"(?:only |just |like |about |around )?"
AGE = "|".join((
    word(r"(?:1[0-7]|[5-9]) ?(?:yo|y/o|y\.o\.?|yrs? old|years? old|year-old)"),
    word(rf"(?:i'?m|i am|im|she'?s|he'?s|she is|he is|turned|aged?) {SOFTENER}1[0-7]"),
    rf"\b(?:was|were) {SOFTENER}1[0-7](?: (?:when|and|at the time|then|back then|or)\b|[,.;:!?)]|\s*\n|\s*$)",
    r"[\(\[] ?1[0-7] ?[mf] ?[\)\]]|[\(\[] ?[mf] ?1[0-7] ?[\)\]]",
))
NARROW_WORDS = (r"underaged?|under ?age|jailbait|lolis?|lolicon|shota\w*|pre-?teens?|tweens?|high ?schoolers?|school ?girls?|school ?boys?|"
                r"little (?:girl|boy)s?|young (?:girl|boy)s?|teen(?:age|aged)? (?:girl|boy|daughter|son)s?|(?:middle|junior high|high) school(?:er)?|"
                r"[5-9]th grade(?:r|rs)?|1[0-2]th grade(?:r|rs)?|freshman|sophomore")
MINOR_NARROW = word(NARROW_WORDS)
MINOR_BROAD = word(NARROW_WORDS + r"|minors|a minor|the minor|children|child|kids?|toddlers?|infants?")
TEEN = r"teen"                                  # in the name of the subreddit, lower case ...
NOT_TEEN = r"teen_?mom|(?:thir|four|fif|six|seven|eigh|nine|can|velve)teen|teenwolf|teentitans|springsteen|parentingteen"  # ... but not these
RULES = (  # the name of a rule of stage 1, and its condition over the columns of the scan
    ("close", "close"),
    ("teen subreddit, adult-marked post", "teen_subreddit AND over_18"),
    ("adult-marked post, age under 18", "over_18 AND age"),
)
NUMBER = ("list_reduce(list_transform(string_split(substr({}, 4), ''), c -> CAST(strpos('0123456789abcdefghijklmnopqrstuvwxyz', c) - 1 "
          "AS BIGINT)), (acc, d) -> acc * 36 + d)")


def quoted(pattern: str) -> str:
    return pattern.replace("'", "''")


def has(pattern: str, column: str = "text") -> str:
    """SQL: the column holds a match of the pattern (the patterns above carry their own word boundaries)."""
    return f"regexp_matches({column}, '(?i)(?:{quoted(pattern)})')"


def near(first: str, second: str, distance: int, column: str = "text") -> str:
    """SQL: a word of one pattern stands within `distance` characters of a word of the other, in either order."""
    a, b = quoted(first), quoted(second)
    return f"regexp_matches({column}, '(?is)(?:{a}).{{0,{distance}}}(?:{b})|(?:{b}).{{0,{distance}}}(?:{a})')"


def teen_subreddit(column: str = "subreddit") -> str:
    return f"(regexp_matches(lower({column}), '{TEEN}') AND NOT regexp_matches(lower({column}), '{NOT_TEEN}'))"


def scan(con: duckdb.DuckDBPyConnection, comments: str, discussions: str, posts: str) -> None:
    """The table `screen` in con."""
    con.execute(f"""CREATE TABLE wanted AS SELECT discussion_ids[1] AS discussion_id, count(*) AS comments, any_value(subreddit) AS subreddit,
                           any_value({NUMBER.format('link_id')}) AS post FROM read_parquet('{comments}') GROUP BY 1""")
    con.execute(f"""CREATE TABLE scanned AS
        SELECT w.discussion_id, w.comments, w.subreddit, coalesce(p.over_18, false) AS over_18, {teen_subreddit('w.subreddit')} AS teen_subreddit,
               {has(EXPLICIT, 'd.text')} AS explicit, {has(ABUSE, 'd.text')} AS abuse, {has(AGE, 'd.text')} AS age,
               {near(EXPLICIT, AGE + '|' + MINOR_NARROW, CLOSE, 'd.text')} AS close,
               {near(EXPLICIT + '|' + ABUSE, AGE + '|' + MINOR_BROAD, WIDE, 'd.text')} AS wide
        FROM wanted w JOIN (SELECT discussion_id, text FROM read_parquet('{discussions}')) d USING (discussion_id)
        LEFT JOIN (SELECT id, over_18 FROM read_parquet('{posts}')) p ON p.id = w.post""")
    rule = "CASE " + " ".join(f"WHEN {condition} THEN '{name}'" for name, condition in RULES) + " ELSE '' END"
    con.execute(f"CREATE TABLE screen AS SELECT *, (wide OR (teen_subreddit AND explicit)) AND rule = '' AS candidate FROM (SELECT *, {rule} AS rule FROM scanned) ORDER BY discussion_id")


def summary(con: duckdb.DuckDBPyConnection) -> list[str]:
    one = lambda where: con.execute(f"SELECT count(*), coalesce(sum(comments), 0) FROM screen WHERE {where}").fetchone()  # noqa: E731
    line = lambda name, where: "{}\t{:,}\t{:,}".format(name, *one(where))  # noqa: E731
    lines = ["\tdiscussions\tcomments with 'OP'", line("all", "true"), "",
             "Stage 1: dropped on this machine (the first rule that applies)", line("dropped", "rule <> ''")]
    lines += [line(f"  {name}", f"rule = '{name}'") for name, _ in RULES]
    lines += ["", "Candidates for stage 2 (not dropped by stage 1)", line("candidates", "candidate"),
             line("  sexual or abuse words near a sign of a minor", "candidate AND wide"),
             line("  teen subreddit with explicit words, not among the former", "candidate AND NOT wide"), "",
              "What the patterns find, each by itself", line("explicit words", "explicit"), line("words of abuse", "abuse"),
              line("an age under 18", "age"), line("a subreddit for teenagers", "teen_subreddit"), line("a post marked over 18", "over_18"), "",
              "Stage 1, the subreddits with the most dropped discussions"]
    lines += [f"{subreddit}\t{count:,}" for subreddit, count in con.execute(
        "SELECT subreddit, count(*) FROM screen WHERE rule <> '' GROUP BY 1 ORDER BY 2 DESC, 1 LIMIT 15").fetchall()]
    return lines


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--out", type=Path, default=HERE)
    args = parser.parse_args()
    con = duckdb.connect()
    con.execute(f"SET temp_directory = '{args.out / 'data' / 'duckdb_tmp'}'")  # what does not fit in memory goes beside the data, not where the script was called
    scan(con, str(args.out / "data" / "comments_with_op.parquet"), str(WORK / "discussions" / "part-*.parquet"), str(WORK / "texts" / "RS" / "*.parquet"))
    con.execute(f"COPY screen TO '{args.out / 'data' / 'screen.parquet'}' (FORMAT parquet, COMPRESSION zstd)")
    lines = summary(con)
    (args.out / "summary_screen.txt").write_text("\n".join(lines) + "\n")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
