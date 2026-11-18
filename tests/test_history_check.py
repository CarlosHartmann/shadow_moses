import sys
import unittest
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parents[1] / "0-assets" / "raw_data" / "main" / "11-pre-2012-history-check"
sys.path.insert(0, str(SCRIPT_DIR))

import check_sample  # noqa: E402
import decide_groups as decide  # noqa: E402
import extract_histories  # noqa: E402
import statements  # noqa: E402

IN_2015 = 1433116800  # 2015-06-01


def found(text: str, subreddit: str = "AskReddit") -> set[tuple[str, object]]:
    return {(claim["family"], claim["value"]) for claim in statements.claims(text, subreddit, IN_2015)}


def claim(family: str, value: str, name: str, birth: tuple[int, int] | None = None, rule: str = "test") -> dict:
    return {"family": family, "value": value, "name": name, "rule": rule,
            "birth_lo": birth[0] if birth else None, "birth_hi": birth[1] if birth else None}


class StatementTests(unittest.TestCase):
    def test_age_statements_give_birth_years(self):
        self.assertEqual(found("I'm 30 years old."), {("age", (1984, 1985))})
        self.assertEqual(found("I'm 30, and it still happens"), {("age", (1984, 1985))})
        self.assertEqual(found("As a 30 year old, I agree"), {("age", (1984, 1985))})
        self.assertEqual(found("I was born in 1985 in Ohio"), {("age", (1985, 1985))})
        self.assertEqual(found("I was born in '85"), {("age", (1985, 1985))})
        self.assertEqual(found("I am in my late twenties"), {("age", (1985, 1988))})
        self.assertEqual(found("I just turned 30"), {("age", (1984, 1985))})
        self.assertEqual(found("I'm turning 30 next week"), {("age", (1985, 1986))})
        self.assertEqual(found("I'm a millennial, so"), {("age", (1981, 1996))})
        self.assertEqual(found("I (26F) asked him"), {("age", (1988, 1989)), ("gender", "female")})
        self.assertEqual(found("22M here, same story"), {("age", (1992, 1993)), ("gender", "male")})

    def test_numbers_that_are_not_ages(self):
        for text in ("I'm 99% sure", "I'm 20 minutes away", "I'm 13 years older than him", "I'm 12 and what is this",
                     "I'm 50/50 on this", "when I'm 64 I will retire", "If I'm 30 by then", "I'm 5 months in",
                     "I'm 13 and you are old", "by the time I'm 34 I will be done", "I am 29, 30, 31 whatever",
                     "it's supposed to be 70F here, this afternoon", "13F here right now", "the M14 here is full auto",
                     "I am a 32F and my bra never fit", "I'm 18m pp and tired", "I'm 13/f/CA",
                     "I've convinced people I'm a 30 year old", "So here I am 18, staying in a hotel", "wait till I'm 80."):
            self.assertEqual(found(text), set(), text)
        self.assertEqual(found("As a 13 year old girl I spent many a day there"), {("gender", "female")})  # the past

    def test_gender_statements(self):
        self.assertEqual(found("I'm a guy and I agree"), {("gender", "male")})
        self.assertEqual(found("As a woman, I find this odd"), {("gender", "female")})
        self.assertEqual(found("Speaking as a father, this is hard"), {("gender", "male")})
        self.assertEqual(found("I am female, by the way"), {("gender", "female")})
        self.assertEqual(found("Girl here. It is true."), {("gender", "female")})
        self.assertEqual(found("That happened when I was pregnant"), {("gender", "female")})
        self.assertEqual(found("I'm a 30 year old white guy"), {("age", (1984, 1985)), ("gender", "male")})

    def test_statements_that_are_not_the_users_own(self):
        for text in ("If I'm a guy then so are you", "She said I'm a girl", "I'm not a woman", "As a woman you should know",
                     "I'm a guy friend of hers", "He strikes me as a cool guy, I think", "I live as a man in my head",
                     "> I'm a guy\nwhat?", "I'm a man hater", "people think that I'm a guy", "[I'm a Girl](http://x) is a song",
                     "Generally speaking as a woman, you are safer"):
            self.assertEqual(found(text), set(), text)
        for text in ("I'm a vintage Sony guy", "I'm a tech guy", "I'm a Mulder kinda guy", "I'm a simple man. I see cats, I upvote",
                     "I'm a nice guy", "I'm a fan boy", "I'm a mother fucker", "TIL I'm a guy", "Apparently I'm a lady",
                     "I AM A GOD FEARING WOMAN", "As a mother, I love it when kids scream /s", "I'm a woman? Since when",
                     "held to the same standards as a man, I think", "if I tell him I'm a woman he will leave",
                     "I'm a Dapper Dan man", "I'm already a cat lady", "I am male-mentally-attracted"):
            self.assertEqual(found(text), set(), text)
        self.assertEqual(found("I'm an American guy"), {("gender", "male")})
        self.assertEqual(found("I'm a man-hating lesbian"), {("gender", "female")})
        self.assertEqual(found("but as a woman I disagree"), {("gender", "female")})
        self.assertEqual(found("I'm a guy", "circlejerk"), set())
        self.assertEqual(found("I'm a guy", "ShitRedditSays"), set())
        self.assertEqual(found("I'm a woman", "TumblrInAction"), set())

    def test_trans_statements(self):
        self.assertEqual(found("I'm a trans woman"), {("trans", "trans_fem")})
        self.assertEqual(found("I'm FtM and it helped"), {("trans", "trans_masc")})
        self.assertEqual(found("As a trans guy, I see it"), {("trans", "trans_masc")})
        self.assertEqual(found("I identify as non-binary"), {("trans", "nonbinary")})
        self.assertEqual(found("I am transgender."), {("trans", "trans")})
        self.assertEqual(found("I'm a cis woman"), {("trans", "cis"), ("gender", "female")})
        self.assertEqual(found("I am female to male"), {("trans", "trans_masc")})
        self.assertEqual(found("I'm a non-trans gay man"), {("gender", "male")})
        for text in ("I'm a huge trans ally", "I'm pro-trans", "I'm not trans", "I'm trans-atlantic these days",
                     "I'm sure any trans men here agree", "I'm including transwomen", "I'm a FTM and my baby is due"):
            self.assertEqual(found(text), set(), text)
        self.assertEqual(found("I'm a FTM", "BabyBumps"), set())  # a first-time mom

    def test_political_statements(self):
        self.assertEqual(found("I'm a conservative and I vote"), {("political", "conservative")})
        self.assertEqual(found("As a lifelong Democrat, I am tired"), {("political", "progressive")})
        self.assertEqual(found("I'm a social democrat, basically"), {("political", "progressive")})
        self.assertEqual(found("Leftist here. He is right."), {("political", "progressive")})
        self.assertEqual(found("we liberals should know"), {("political", "progressive")})
        self.assertEqual(found("Unlike us lefties who vote"), {("political", "progressive")})
        self.assertEqual(found("I'm pretty right-wing"), {("political", "conservative")})
        self.assertEqual(found("I'm a feminist."), {("political", "feminist")})
        self.assertEqual(found("I'm an MRA"), {("gender_political", "conservative")})
        for text in ("I'm a fiscal conservative", "I'm a former Republican", "I'm a liberal arts major", "the US Republicans did",
                     "I'm a conservative Democrat", "I'm a classical liberal", "Republican vs. Democrat here.",
                     "Are you suggesting that I am a TERF?", "I'm a conservative dresser", "I'm not a liberal",
                     "I'm a lefty and I write badly", "us lefties need left-handed scissors", "I'm a relationship anarchist",
                     "I'm a registered Republican", "I am a bit liberal with the salt", "Palin as a conservative, I think, is weak",
                     "they tell us Republicans are all about freedom", "I'm gonna red pill him", "as an MRA issue, I think",
                     "I am a non terf detrans person", "as us democrats would say"):
            self.assertEqual(found(text), set(), text)


class DecisionTests(unittest.TestCase):
    def test_birth_years_need_agreement(self):
        self.assertEqual(decide.birth_years([(1984, 1985), (1985, 1986)]), (1985, 1985))
        self.assertEqual(decide.birth_years([(1984, 1985)]), None)                                # one statement
        self.assertEqual(decide.birth_years([(1984, 1985), (1960, 1961)]), None)                  # they disagree
        self.assertEqual(decide.birth_years([(1984, 1985)] * 3 + [(1960, 1961)]), (1984, 1985))   # one stray statement
        self.assertEqual(decide.birth_years([(1984, 1985)] * 2 + [(1960, 1961)] * 2), None)       # a tie
        self.assertEqual(decide.birth_years([(1981, 1996), (1985, 1986)]), (1985, 1986))

    def test_statements_need_two_comments(self):
        rows = [claim("gender", "female", "t1_a"), claim("gender", "female", "t1_b")]
        self.assertEqual(decide.statement_groups(rows)[0], {"gender_female": decide.STATEMENTS})
        self.assertEqual(decide.statement_groups(rows[:1])[0], {})
        rows.append(claim("gender", "male", "t1_c"))                       # two against one: not settled
        self.assertEqual(decide.statement_groups(rows)[0], {})
        rows += [claim("gender", "female", f"t1_{n}") for n in range(3)]   # five against one
        self.assertEqual(decide.statement_groups(rows)[0], {"gender_female": decide.STATEMENTS})
        twice = [claim("gender", "female", "t1_a"), claim("gender", "female", "t1_a")]  # the same comment twice
        self.assertEqual(decide.statement_groups(twice)[0], {})

    def test_trans_statements_decide_the_gender_groups(self):
        man = [claim("gender", "male", "t1_a"), claim("gender", "male", "t1_b")]
        self.assertEqual(decide.statement_groups(man + [claim("trans", "trans", "t1_c")])[0], {})  # not a cis man for sure
        often = [claim("gender", "male", f"t1_{n}") for n in range(5)] + [claim("trans", "trans", "t1_x")]  # a stray statement
        self.assertEqual(decide.statement_groups(often)[0], {"gender_male": decide.STATEMENTS})
        self.assertEqual(decide.statement_groups([claim("trans", "trans", "t1_c")])[0], {})  # one statement is not enough
        ftm = man + [claim("trans", "trans_masc", "t1_c"), claim("trans", "trans_masc", "t1_d")]
        self.assertEqual(decide.statement_groups(ftm)[0],
                         {"gender_political_progressive": decide.STATEMENTS, "gender_female": decide.STATEMENTS})
        mtf = [claim("gender", "female", "t1_a"), claim("trans", "trans_fem", "t1_c"), claim("trans", "trans_fem", "t1_d")]
        self.assertEqual(decide.statement_groups(mtf)[0], {"gender_political_progressive": decide.STATEMENTS})
        cis = man + [claim("trans", "cis", "t1_c")]
        self.assertEqual(decide.statement_groups(cis)[0], {"gender_male": decide.STATEMENTS})

    def test_political_statements_must_be_one_sided(self):
        rows = [claim("political", "progressive", "t1_a"), claim("political", "progressive", "t1_b")]
        self.assertEqual(decide.statement_groups(rows)[0], {"political_progressive": decide.STATEMENTS})
        self.assertEqual(decide.statement_groups(rows + [claim("political", "conservative", "t1_c")])[0], {})
        self.assertEqual(decide.statement_groups(rows[:1])[0], {})  # one statement is not enough
        many = [claim("political", "progressive", f"t1_{n}") for n in range(10)] + [claim("political", "conservative", "t1_x")]
        self.assertEqual(decide.statement_groups(many)[0], {"political_progressive": decide.STATEMENTS})
        feminist = [claim("political", "feminist", "t1_a"), claim("political", "feminist", "t1_b")]
        self.assertEqual(decide.statement_groups(feminist)[0], {})
        activist = [claim("gender_political", "conservative", "t1_c"), claim("gender_political", "conservative", "t1_d")]
        self.assertEqual(decide.statement_groups(activist)[0], {"gender_political_conservative": decide.STATEMENTS})
        self.assertEqual(decide.statement_groups(activist + feminist)[0], {})  # a feminist as often

    def test_history_groups_combine_flairs_and_statements(self):
        flair = {"family": "flair", "value": "gender_male", "name": "t1_f", "rule": "flair", "birth_lo": None, "birth_hi": None}
        result = decide.history_groups([flair])
        self.assertEqual(result["groups"], {"gender_male": decide.FLAIR})
        women = [claim("gender", "female", "t1_a"), claim("gender", "female", "t1_b")]
        result = decide.history_groups([flair] + women)           # flair and statements disagree: neither
        self.assertEqual((result["groups"], len(result["conflicts"])), ({}, 1))
        trans = [claim("trans", "trans_fem", "t1_c"), claim("trans", "trans_fem", "t1_d")]
        for group in ("gender_male", "gender_female"):                   # a gender flair of a trans woman: not that group
            result = decide.history_groups([dict(flair, value=group)] + trans)
            self.assertEqual((result["groups"], len(result["conflicts"])), ({"gender_political_progressive": decide.STATEMENTS}, 1))
        result = decide.history_groups([flair] + trans[:1])       # one statement does not outweigh a flair
        self.assertEqual(result["groups"], {"gender_male": decide.FLAIR})
        ages = [claim("age", "1984-1985", "t1_a", (1984, 1985)), claim("age", "1985-1986", "t1_b", (1985, 1986))]
        result = decide.history_groups(ages)
        self.assertEqual((result["groups"], result["birth"]),
                         ({"age_millennial": decide.STATEMENTS, "age_young": decide.STATEMENTS}, (1985, 1985)))
        self.assertEqual(decide.history_groups(ages[:1])["groups"], {})  # one "I'm 30" is not enough ...
        explicit = [claim("age", "1984-1985", "t1_a", (1984, 1985), "age_years_old")]  # ... one "I'm 30 years old" is
        result = decide.history_groups(explicit)
        self.assertEqual((result["groups"], result["birth"]),
                         ({"age_millennial": decide.ONE_STATEMENT, "age_young": decide.ONE_STATEMENT}, (1984, 1985)))
        between = [claim("age", "1980-1981", "t1_a", (1980, 1981), "age_years_old")]   # ... if it settles the generation
        self.assertEqual(decide.history_groups(between)["groups"], {})
        self.assertEqual(decide.history_groups(between + [dict(between[0], name="t1_b")])["groups"],
                         {"age_X": decide.STATEMENTS, "age_old": decide.STATEMENTS})   # two: the older one, as in step 3b

    def test_merge_with_the_groups_a_user_has(self):
        self.assertEqual(decide.merge(set(), {"gender_female": "x"}), (["gender_female"], [], []))
        self.assertEqual(decide.merge({"gender_female"}, {"gender_female": "x", "age_Z": "x", "age_young": "x"}),
                         (["age_Z", "age_young"], [], []))
        added, lost, conflicts = decide.merge({"gender_male", "age_X", "age_old"}, {"gender_female": "x", "age_Z": "x"})
        self.assertEqual((added, lost, len(conflicts)), ([], ["gender_male"], 1))


class ToolTests(unittest.TestCase):
    def test_author_is_read_without_parsing(self):
        self.assertEqual(extract_histories.author_of(b'{"author": "Some_User", "body": "x"}'), b"some_user")
        self.assertEqual(extract_histories.author_of(b'{"body": "\\"author\\": \\"x", "author":"Other"}'), b"other")
        self.assertEqual(extract_histories.author_of(b"not json"), None)

    def test_rows_of_comments_and_submissions(self):
        comment = {"id": "c1", "author": "A", "subreddit": "s", "created_utc": "1433116800", "body": "hi", "score": 3}
        self.assertEqual(extract_histories.row_of(comment, "comments"),
                         {"name": "t1_c1", "author": "a", "subreddit": "s", "created_utc": 1433116800, "flair": None,
                          "score": 3, "text": "hi"})
        post = {"id": "p1", "author": "A", "subreddit": "s", "created_utc": 1433116800, "title": "T", "selftext": "body"}
        self.assertEqual(extract_histories.row_of(post, "submissions")["text"], "T\n\nbody")

    def test_extraction_keeps_the_listed_users_in_parts(self):
        import json
        import tempfile

        import pyarrow.parquet as pq
        with tempfile.TemporaryDirectory() as folder:
            source, batch = Path(folder) / "x_RC_2015-06.zst.jsonl", extract_histories.BATCH
            with open(source, "w", encoding="utf-8") as handle:
                for number in range(7):
                    handle.write(json.dumps({"author": "Kept" if number % 2 else "other", "id": f"c{number}", "subreddit": "s",
                                             "created_utc": 1433116800 + number, "body": f"text {number}"}) + "\n")
            try:
                extract_histories.BATCH = 2  # three kept rows: one full part and a rest
                for users, expected in ((frozenset({b"kept"}), ["t1_c1", "t1_c3", "t1_c5"]), (frozenset({b"nobody"}), [])):
                    target = Path(folder) / f"{len(expected)}.parquet"
                    _target, lines, kept, _seconds = extract_histories.extract((str(source), "comments", str(target), users))
                    self.assertEqual((lines, kept), (7, len(expected)))
                    self.assertEqual(pq.read_table(target).column("name").to_pylist(), expected)
                    self.assertEqual(pq.read_schema(target).names, extract_histories.SCHEMA.names)
            finally:
                extract_histories.BATCH = batch

    def test_annotations_become_groups(self):
        self.assertEqual(check_sample.gold_groups({"gender": "male"}), ({"gender_male"}, None))
        self.assertEqual(check_sample.gold_groups({"gender": "female", "trans": "mtf"}), ({"gender_political_progressive"}, None))
        self.assertEqual(check_sample.gold_groups({"gender": "male", "trans": "ftm"}),
                         ({"gender_political_progressive", "gender_female"}, None))
        self.assertEqual(check_sample.gold_groups({"trans": "nb afab"}), ({"gender_political_progressive", "gender_female"}, None))
        self.assertEqual(check_sample.gold_groups({"political": "progressive", "birth": "1984-1985"}),
                         ({"political_progressive", "age_millennial", "age_young"}, (1984, 1985)))


if __name__ == "__main__":
    unittest.main()
