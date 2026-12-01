import sys
import unittest
from pathlib import Path

MAIN = Path(__file__).resolve().parents[1] / "0-assets" / "main_study"
sys.path.insert(0, str(MAIN / "shared"))
from steps import step_dir  # noqa: E402

SCRIPT_DIR = step_dir("11")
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


class CorrectionTests(unittest.TestCase):
    """What the author's annotation of the test sample showed (2026-11-18)."""

    def test_statements_inside_quotation_marks_are_someone_elses_voice(self):
        for text in ('I hear this all the time. "I don\'t agree with them on most things, but I voted for them because '
                     'I\'m a Republican" or whatever.',
                     'Your daughter says "Mum, dad, I want you to know I\'m still a virgin, but a ghost came in and now '
                     'I\'m pregnant!" Would you believe her?',
                     "People are amazed when he says 'No, I'm a girl!' and nobody believes it.",
                     "“I'm a liberal” is what they all say."):
            self.assertEqual(found(text), set(), text)

    def test_quotation_marks_that_are_closed_or_no_quotation_marks(self):
        self.assertEqual(found('He called it "fine". I\'m a woman and I disagree.'), {("gender", "female")})
        self.assertEqual(found("I'm 5'10\" and I'm a guy who lifts."), {("gender", "male")})
        self.assertEqual(found("'cause I'm a guy, that's why"), {("gender", "male")})
        self.assertEqual(found("My friends' advice was bad. I'm a woman, so I know."), {("gender", "female")})
        self.assertEqual(found("As a woman, I think the 'nice guy' label is overused."), {("gender", "female")})

    def test_trans_positive_is_not_trans(self):
        self.assertEqual(found("I'm trans* positive :)"), set())
        self.assertEqual(found("I'm trans* and bisexual"), {("trans", "trans")})
        self.assertIn(("trans", "trans_fem"), found("I'm a trans* woman"))

    def test_cis_after_trans_speaks_against_trans(self):
        at = lambda row, when: dict(row, created_utc=when)  # noqa: E731
        male = [at(claim("gender", "male", f"m{number}"), number) for number in range(8)]
        stray = [at(claim("trans", "trans_fem", "t1"), 10), at(claim("trans", "trans_masc", "t2"), 11)]
        cis = [at(claim("trans", "cis", f"c{number}"), 20 + number) for number in range(10)]
        self.assertEqual(decide.statement_groups(male + stray)[0], {"gender_political_progressive": "statements"})
        self.assertEqual(decide.statement_groups(male + stray + cis)[0], {"gender_male": "statements"})
        # as many of the one as of the other: nothing is settled
        self.assertEqual(decide.statement_groups(male + stray + cis[:3])[0], {})
        # said before coming out: no objection
        early = [at(claim("trans", "cis", f"c{number}"), number) for number in range(10)]
        self.assertEqual(decide.statement_groups(male + stray + early)[0], {"gender_political_progressive": "statements"})

    def test_a_line_posted_again_is_one_statement(self):
        line = "this is the same long line that I post again and again: ⟦I'm a woman⟧ and I think that it is true in every thread"
        copies = [dict(claim("gender", "female", f"g{number}"), context=line, created_utc=number) for number in range(4)]
        self.assertEqual(decide.statement_groups(copies)[0], {})
        other = dict(claim("gender", "female", "g9"), context="another comment where ⟦I'm a woman⟧ comes with other words around it")
        self.assertEqual(decide.statement_groups(copies + [other])[0], {"gender_female": "statements"})
        short = [dict(claim("gender", "female", f"s{number}"), context="⟦I'm a woman⟧.", created_utc=number) for number in range(2)]
        self.assertEqual(decide.statement_groups(short)[0], {"gender_female": "statements"})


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


class LayerDevelopmentTests(unittest.TestCase):
    """What the development sample of step 12 showed (2026-11-18)."""

    def test_transgender_male_does_not_say_which_way(self):
        for text in ("Actually, I'm a 25 year old transgender male", "I'm a transgender male", "As a trans female, I get this a lot.",
                     "I'm a transsexual female"):
            self.assertEqual({pair for pair in found(text) if pair[0] == "trans"}, {("trans", "trans")}, text)
        self.assertIn(("trans", "trans_masc"), found("I'm a trans man"))
        self.assertIn(("trans", "trans_fem"), found("I'm a transgender woman"))
        self.assertIn(("trans", "trans_fem"), found("I'm male to female and proud of it"))
        self.assertIn(("trans", "trans_masc"), found("I'm FtM"))

    def test_lyrics_and_set_phrases(self):
        for text in ("I am a man of culture, s'wit", "I'm just a poor boy, nobody loves me",
                     "Ok, you got me. I'm a woman trapped in a mans body"):
            self.assertEqual(found(text), set(), text)


class LayerTestSampleTests(unittest.TestCase):
    """What the author's test sample of step 12 showed (2026-11-25)."""

    def test_escaped_quotation_line(self):
        self.assertEqual(found("\\>Now I'm 26, own and operate my own little 40 room on the beach\n\nThat sounds amazing."), set())
        self.assertEqual(found("> I'm a woman and I disagree\n\nFair enough."), set())

    def test_first_time_mom(self):
        self.assertEqual(found("I am a FTM mom too and no one close to me has ever breastfed", "breastfeeding"), {("gender", "female")})
        self.assertEqual(found("I'm a FTM this summer. I have picked out the bulk of my stash for my registry", "clothdiaps"), set())
        self.assertIn(("trans", "trans_masc"), found("I'm FTM and started T last year", "ftm"))

    def test_a_place_in_a_queue_is_not_an_age(self):
        self.assertEqual(found("I'm late to this thread, but I'm 24,xxx and I haven't received mine yet"), set())
        self.assertEqual({family for family, _value in found("I'm 24, and I haven't received mine yet")}, {"age"})

    def test_tastes_in_lower_case(self):
        for text in ("I'm a heavy switch guy, but Clears sound good too.", "Though I am a GMK/Cherry profile guy, that looks sweet",
                     "I'm a heavyarmorswordandshield guy", "because I'm a free-to-play guy.", "I'm an r/ggplot/plotly guy"):
            self.assertEqual(found(text), set(), text)
        self.assertEqual(found("I'm a pretty quiet guy."), {("gender", "male")})
        self.assertEqual(found("I'm a late 20s guy."), {("gender", "male")})
        self.assertEqual(found("I'm a 26 y/o guy from Texas.") - {("age", (1988, 1989))}, {("gender", "male")})
        self.assertEqual(found("I'm a tall/big guy."), {("gender", "male")})

    def test_reported_or_asked_statements_of_being_trans(self):
        self.assertEqual(found("I'll always be gender critical because by trans rhetoric I am a closeted trans man just because"), set())
        self.assertEqual(found("How do you know I am trans or not trans? Are you just assuming?"), set())
        self.assertEqual(found("Lmao. You know I'm a dude, right?"), {("gender", "male")})  # "know" alone does not report
        self.assertEqual(found("By American standards I am very left wing, but still."), {("political", "progressive")})
        self.assertEqual(found("By that logic, I am a dedicated husband and a car."), set())
        self.assertEqual(found("I don't know if it's because I'm a girl or not, but it's ridiculous."), {("gender", "female")})
        self.assertEqual(found("How did you know I turned 50 this year!")
                         , {("age", (1964, 1965))})

    def test_copypasta(self):
        self.assertEqual(found("My name is Yoshikage Kira. I'm 33 years old. My house is in the  northeast section of Morioh"), set())


class RulePlanTests(unittest.TestCase):
    def test_every_rule_has_its_needs_and_the_shortcut_changes_nothing(self):
        self.assertEqual({rule for rule, _pattern in statements.COMPILED}, set(statements.NEEDS))
        texts = ["I'm a 26 year old guy and I was born in 1989.", "As a woman, I think so. Liberal here. I'm pregnant.",
                 "I'm trans and we liberals know it. I (26F) am in my late twenties. I'm an MRA. I'm a millennial.",
                 "I'm left-wing, I just turned 30, I'm turning 31 next month, 22M here", "ım a guy", "I\u2019m a KING, a man"]
        for text in texts:
            self.assertEqual(statements.claims(text, "AskReddit", IN_2015), statements.claims(text, "AskReddit", IN_2015, every_rule=True))
        self.assertGreater(len(statements.claims(texts[2], "AskReddit", IN_2015)), 4)


if __name__ == "__main__":
    unittest.main()
