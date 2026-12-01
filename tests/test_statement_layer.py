import sys
import unittest
from pathlib import Path

MAIN = Path(__file__).resolve().parents[1] / "0-assets" / "main_study"
sys.path.insert(0, str(MAIN / "shared"))
from steps import step_dir  # noqa: E402
sys.path.insert(0, str(step_dir("11")))
sys.path.insert(0, str(step_dir("10")))

import check_layer  # noqa: E402
import check_sample  # noqa: E402
import decide_layer  # noqa: E402
import draw_slice  # noqa: E402


def claim(family: str, value: str, name: str, birth: tuple[int, int] | None = None, rule: str = "test") -> dict:
    return {"family": family, "value": value, "name": name, "rule": rule,
            "birth_lo": birth[0] if birth else None, "birth_hi": birth[1] if birth else None}


class LayerTests(unittest.TestCase):
    def test_layer_has_age_and_gender_only(self):
        rows = ([claim("gender", "male", f"g{number}") for number in range(3)]
                + [claim("political", "progressive", f"p{number}") for number in range(5)]
                + [claim("gender_political", "conservative", f"c{number}") for number in range(5)]
                + [claim("age", "1985-1986", f"a{number}", (1985, 1986)) for number in range(2)]
                + [claim("flair", "gender_female", f"f{number}") for number in range(9)])  # flairs play no part
        result = decide_layer.layer_groups(rows)
        self.assertEqual(result["groups"], {"gender_male": "statements", "age_millennial": "statements", "age_young": "statements"})
        self.assertEqual((result["birth"], result["trans"]), ((1985, 1986), False))

    def test_trans_users_get_no_gender_from_gender_words(self):
        rows = [claim("gender", "female", f"g{number}") for number in range(6)]
        rows += [claim("trans", "trans_fem", "t1"), claim("trans", "trans", "t2")]
        self.assertEqual(decide_layer.layer_groups(rows), {"groups": {}, "birth": None, "trans": True,
                                                           "count": decide_layer.layer_groups(rows)["count"]})
        rows = [claim("trans", "trans_masc", "t1"), claim("trans", "afab", "t2")]
        self.assertEqual(decide_layer.layer_groups(rows)["groups"], {"gender_female": "statements"})

    def test_one_explicit_age_statement(self):
        result = decide_layer.layer_groups([claim("age", "1990-1991", "a1", (1990, 1991), rule="age_years_old")])
        self.assertEqual(result["groups"], {"age_millennial": "one statement", "age_young": "one statement"})
        self.assertEqual(decide_layer.layer_groups([claim("age", "1990-1991", "a1", (1990, 1991), rule="age_bare")])["groups"], {})

    def test_birth_years_on_both_sides_of_a_boundary(self):
        said = lambda birth: [claim("age", f"{birth[0]}-{birth[1]}", f"a{number}", birth) for number in range(2)]  # noqa: E731
        self.assertEqual(decide_layer.layer_groups(said((1996, 1997)))["groups"], {"age_young": "statements"})
        self.assertEqual(decide_layer.layer_groups(said((1964, 1965)))["groups"], {"age_old": "statements"})
        result = decide_layer.layer_groups(said((1980, 1981)))
        self.assertEqual((result["groups"], result["birth"]), ({}, (1980, 1981)))
        self.assertEqual(decide_layer.layer_groups(said((1997, 1998)))["groups"], {"age_Z": "statements", "age_young": "statements"})
        self.assertEqual(decide_layer.age_groups((1981, 1996)), ["age_millennial", "age_young"])
        # no generation to compare: only young or old is
        self.assertEqual(decide_layer.agreement(["age_Z", "age_young"], {"age_young": "x"}), {"age": "same"})

    def test_one_comment_that_contradicts_itself_gives_no_birth_years(self):
        rows = [claim("age", "1998-1999", "a1", (1998, 1999), rule="age_years_old"),
                claim("age", "1991-1992", "a1", (1991, 1992), rule="age_born")]
        result = decide_layer.layer_groups(rows)
        self.assertEqual((result["groups"], result["birth"]), ({}, None))

    def test_families_and_agreement_with_flairs(self):
        self.assertEqual(decide_layer.families(["gender_male", "political_progressive"]), {"gender"})
        self.assertEqual(decide_layer.families(["age_Z", "age_young", "gender_female"]), {"gender", "age"})
        self.assertEqual(decide_layer.families(["baseline"]), set())
        self.assertEqual(decide_layer.agreement(["gender_male", "age_X", "age_old"], {"gender_male": "x", "age_millennial": "x",
                                                                                      "age_young": "x"}),
                         {"gender": "same", "age": "different", "generation": "different"})
        self.assertEqual(decide_layer.agreement(["gender_female", "age_boomer", "age_old"], {"gender_male": "x", "age_X": "x",
                                                                                            "age_old": "x"}),
                         {"gender": "different", "age": "same", "generation": "different"})
        self.assertEqual(decide_layer.agreement(["political_progressive"], {"gender_male": "x"}), {})


class DrawSliceTests(unittest.TestCase):
    NAMES = [f"User_{number}" for number in range(2000)]

    def test_same_hash_as_step_11(self):
        self.assertEqual(draw_slice.fraction("some_user"), check_sample.fraction("some_user"))

    def test_slice_is_lower_case_without_repeats_and_bots(self):
        users = draw_slice.draw(self.NAMES + ["user_7", "USER_8", "", "  "], 0.0, 1.0, bots={"user_9"})
        names = [author for author, _fraction in users]
        self.assertEqual(len(names), 1999)
        self.assertEqual(names, sorted(set(names)))
        self.assertNotIn("user_9", names)
        self.assertTrue(all(name == name.lower() for name in names))

    def test_parts_of_a_slice_add_up_and_ignore_the_order(self):
        whole = draw_slice.draw(self.NAMES, 0.0, 0.05)
        parts = draw_slice.draw(self.NAMES, 0.0, 0.025) + draw_slice.draw(list(reversed(self.NAMES)), 0.025, 0.05)
        self.assertEqual(sorted(parts), whole)
        self.assertTrue(50 < len(whole) < 150)  # about 5% of 2000
        self.assertTrue(all(0.0 <= value < 0.05 for _author, value in whole))


class SampleTests(unittest.TestCase):
    @staticmethod
    def said(family, value, name, when, birth=None):
        return dict(claim(family, value, name, birth, rule="age_years_old" if family == "age" else "test"), created_utc=when,
                    subreddit="s", context=f"before ⟦{value} {name}⟧ after")

    def test_kinds_of_decision_in_the_development_sample(self):
        rows = [self.said("gender", "male", f"g{number}", number) for number in range(3)]
        result = decide_layer.layer_groups(rows)
        self.assertEqual(check_layer.cells_of(result, rows, ["gender_female"]), {"gender_male: statements", "differs from the flair"})
        self.assertEqual(check_layer.cells_of(result, rows, ["baseline"]), {"gender_male: statements"})
        one = [self.said("gender", "male", "g1", 1)]
        self.assertEqual(check_layer.cells_of(decide_layer.layer_groups(one), one, []), {"no decision, with statements"})
        self.assertEqual(check_layer.cells_of(decide_layer.layer_groups([]), [], []), set())

    def test_review_shows_what_speaks_for_and_against_a_decision(self):
        in_2015 = 1433116800
        rows = [self.said("gender", "male", f"m{number}", in_2015 + number) for number in range(9)]
        rows += [self.said("gender", "female", "f1", in_2015), self.said("trans", "cis", "c1", in_2015)]
        rows += [self.said("age", "1985-1986", f"a{number}", in_2015 + number, (1985, 1986)) for number in range(3)]
        rows += [self.said("age", "1944-1945", "old", in_2015, (1944, 1945))]
        result = decide_layer.layer_groups(rows)
        decision, lines = check_layer.review_lines("gender", result, rows, [{"subreddit": "x", "flair": "F", "n": 2}], "T001")
        self.assertEqual(decision, "gender_male: 9 comments say male, 1 say female, 0 say trans or non-binary")
        self.assertEqual([kind for kind, _text in lines], ["for"] * 4 + ["against", "flair"])
        self.assertIn("female f1", lines[4][1])
        decision, lines = check_layer.review_lines("age", result, rows, [], "T002")
        self.assertEqual(decision, "born 1985-1986: age_millennial, age_young: 3 comments fit these years, 1 do not")
        self.assertEqual([kind for kind, _text in lines], ["for"] * 3 + ["against"])
        self.assertIn("[born 1944-1945]", lines[3][1])

    def test_interval_of_a_share(self):
        low, high = check_layer.wilson(120, 120)
        self.assertTrue(0.96 < low < 0.975 and high == 1.0)
        low, high = check_layer.wilson(116, 120)
        self.assertTrue(0.91 < low < 0.93 and 0.98 < high < 0.99)


if __name__ == "__main__":
    unittest.main()
