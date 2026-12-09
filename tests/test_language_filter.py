"""Tests for step 15 (0-assets/main_study/D-item-selection/15-language-filter) and the shared helpers it uses.

They need no data, no detector and no model."""

import json
import sys
import tempfile
import unittest
from pathlib import Path

import duckdb
import pyarrow as pa
import pyarrow.parquet as pq

MAIN = Path(__file__).resolve().parents[1] / "0-assets" / "main_study"
sys.path.insert(0, str(MAIN / "shared"))
from steps import step_dir  # noqa: E402

sys.path.insert(0, str(step_dir("15")))
import annotate_language  # noqa: E402
import detect_language  # noqa: E402
import language_audit  # noqa: E402
import language_benchmark  # noqa: E402
import openrouter  # noqa: E402
import review_language  # noqa: E402
import score_language  # noqa: E402
import target_comments  # noqa: E402
import workbooks  # noqa: E402


class CleanTests(unittest.TestCase):
    def test_only_the_writers_running_text_is_left(self):
        body = "> a quoted line\nOP said `x = 1` &amp; see [this page](https://a.b/c) or www.x.org, u/some_one in r/de: 100% wrong!! 😀"
        self.assertEqual(detect_language.clean(body), "said see this page or in wrong!!")

    def test_letters(self):
        self.assertEqual(detect_language.letters("Não sei, 2 vezes!"), 11)
        self.assertEqual(detect_language.letters(detect_language.clean("OP https://x.y 123")), 0)

    def test_nominated(self):
        self.assertFalse(detect_language.nominated(30, "en", "en"))
        self.assertTrue(detect_language.nominated(30, "pt", "en"))
        self.assertTrue(detect_language.nominated(30, "en", "tl"))
        self.assertFalse(detect_language.nominated(0, "", ""))  # nothing to judge


class TargetTests(unittest.TestCase):
    def test_listed_comments_are_dropped(self):
        with tempfile.TemporaryDirectory() as folder:
            comments, listed = Path(folder) / "comments.parquet", Path(folder) / "not_english.parquet"
            pq.write_table(pa.table({"id": ["t1_a", "t1_b", "t1_c"], "created_utc": [3, 1, 2]}), comments)
            con = duckdb.connect()
            self.assertEqual(target_comments.load(con, comments, listed), (3, None))  # no list: every comment is taken
            self.assertEqual(con.execute("SELECT id FROM targets").fetchall(), [("t1_b",), ("t1_c",), ("t1_a",)])
            pq.write_table(pa.table({"id": ["t1_c", "t1_x"]}), listed)
            con = duckdb.connect()
            self.assertEqual(target_comments.load(con, comments, listed), (3, 1))
            self.assertEqual(con.execute("SELECT id FROM targets").fetchall(), [("t1_b",), ("t1_a",)])


class ReviewTests(unittest.TestCase):
    def test_parse(self):
        self.assertEqual(review_language.parse('Sure.\n{"verdict": "not_english", "language": "Portuguese"}'),
                         ({"verdict": "not_english", "language": "Portuguese"}, ""))
        self.assertEqual(review_language.parse('{"verdict": "english"}')[0], {"verdict": "english", "language": ""})
        self.assertIsNone(review_language.parse('{"verdict": "german"}')[0])
        self.assertIsNone(review_language.parse("It is English.")[0])

    def test_the_last_object_counts(self):
        answer = '{"verdict": "english", "language": "English"}\nCorrection: {"verdict": "not_english", "language": "Tagalog"}'
        self.assertEqual(review_language.parse(answer)[0]["verdict"], "not_english")

    def test_only_not_english_is_listed(self):
        records = {"t1_a": {"parsed": {"verdict": "not_english"}}, "t1_b": {"parsed": {"verdict": "english"}},
                   "t1_c": {"parsed": {"verdict": "unclear"}}, "t1_d": {"parsed": None}}
        self.assertEqual(review_language.not_english(records), ["t1_a"])

    def test_request_text(self):
        self.assertEqual(review_language.request_text("a &gt; b"), "a > b")
        self.assertEqual(len(review_language.request_text("x" * 10_000)), review_language.CUT)
        self.assertEqual(review_language.request_text(None), "")

    def test_run_name(self):
        self.assertEqual(openrouter.run_name("openai/gpt-6-luna", "high", "benchmark"), "openai_gpt-6-luna__reasoning-high__benchmark")
        self.assertEqual(openrouter.run_name("a/b"), "a_b")
        self.assertEqual(openrouter.run_name("tencent/hy4", "low", "prompt-1234abcd", "deepinfra/fp8"), "tencent_hy4__reasoning-low__host-deepinfra-fp8__prompt-1234abcd")

    def test_who_may_serve_a_request(self):
        self.assertEqual(openrouter.provider(), {"data_collection": "deny"})
        self.assertEqual(openrouter.provider("deepinfra/fp8"), {"data_collection": "deny", "only": ["deepinfra/fp8"], "allow_fallbacks": False})   # one endpoint and no other
        self.assertEqual(openrouter.provider(allow_data_collection=True), {})

    def test_a_run_is_named_after_the_wording_of_its_prompt(self):
        mark = review_language.prompt_mark("Say whether it is English.")
        self.assertRegex(mark, r"^prompt-[0-9a-f]{8}$")
        self.assertEqual(mark, review_language.prompt_mark("Say whether it is English."))
        self.assertNotEqual(mark, review_language.prompt_mark("Say whether it is English. The sentence with OP decides."))


class BenchmarkTests(unittest.TestCase):
    def tables(self, folder: Path) -> tuple[str, str, str]:
        rows = []  # (id, subreddit, fasttext, lingua, letters)
        rows += [(f"t1_d{n:02d}", "de", "de", "de", 50) for n in range(10)]          # both
        rows += [(f"t1_e{n:02d}", "de", "en", "en", 50) for n in range(20)]          # near: a subreddit with a third of "both"
        rows += [(f"t1_o{n:02d}", "funny", "en", "pt", 5) for n in range(6)]         # one
        rows += [(f"t1_r{n:02d}", "funny", "en", "en", 80) for n in range(40)]       # rest
        rows += [("t1_zero", "funny", "", "", 0)]                                    # without a letter: in no part
        ids = [row[0] for row in rows]
        pq.write_table(pa.table({"id": ids, "letters": [r[4] for r in rows], "fasttext": [r[2] for r in rows], "fasttext_score": [0.9] * len(rows),
                                 "lingua": [r[3] for r in rows], "lingua_score": [0.9] * len(rows),
                                 "nominated": [r[2] != "en" or r[3] != "en" for r in rows]}), folder / "language.parquet")
        pq.write_table(pa.table({"id": ids, "subreddit": [r[1] for r in rows], "month": ["2015-06"] * len(rows), "link_id": ["t3_p"] * len(rows)}),
                       folder / "comments.parquet")
        pq.write_table(pa.table({"id": [workbooks.number(i) for i in ids], "body": [f"body of {i}" for i in ids]}), folder / "texts.parquet")
        return str(folder / "language.parquet"), str(folder / "comments.parquet"), str(folder / "texts.parquet")

    def test_parts_and_draw(self):
        with tempfile.TemporaryDirectory() as name:
            language, comments, texts = self.tables(Path(name))
            con = duckdb.connect()
            language_benchmark.strata(con, language, comments)
            self.assertEqual(dict(con.execute("SELECT stratum, count(*) FROM parts GROUP BY 1").fetchall()), {"both": 10, "near": 20, "one": 6, "rest": 40})
            items = language_benchmark.draw(con, texts, {"both": 3, "one": 10, "near": 2, "rest": 4})
            self.assertEqual(sorted(item["stratum"] for item in items), ["both"] * 3 + ["near"] * 2 + ["one"] * 6 + ["rest"] * 4)
            self.assertEqual([item["item"] for item in items], [f"L{n:04d}" for n in range(1, 16)])
            self.assertGreater(len({item["stratum"] for item in items[:8]}), 1)  # the parts are mixed, not one after the other
            self.assertTrue(all(item["body"] == f"body of {item['id']}" for item in items))
            again = language_benchmark.draw(con, texts, {"both": 5, "one": 10, "near": 2, "rest": 4})  # a larger draw holds the smaller one
            self.assertTrue({item["id"] for item in items} <= {item["id"] for item in again})

    def test_the_sample_is_kept_on_record(self):
        item = {"item": "L0001", "stratum": "both", "id": "t1_abc", "link_id": "t3_xyz", "subreddit": "de", "month": "2019-01", "letters": 12,
                "fasttext": "de", "fasttext_score": 0.5, "lingua": "de", "lingua_score": 0.25, "body": "not kept in the key"}
        with tempfile.TemporaryDirectory() as name:
            path = Path(name) / "sample.tsv"
            language_benchmark.write_key(path, [item])
            self.assertEqual(path.read_text().splitlines()[0].split("\t"), list(language_benchmark.KEY_COLUMNS))
            self.assertEqual(language_benchmark.read_key(path), [{k: v for k, v in item.items() if k != "body"}])

    def test_the_page_shows_only_the_comment(self):
        task = annotate_language.task([{"item": "L0001", "id": "t1_abc", "link_id": "t3_xyz", "subreddit": "de", "month": "2019-01", "body": "Ja &amp; nein",
                                        "stratum": "both", "fasttext": "de", "lingua": "de"}])
        self.assertEqual(task["items"], [{"id": "L0001", "meta": "r/de · 2019-01", "link": "https://www.reddit.com/r/de/comments/xyz/_/abc/",
                                          "panes": [{"title": "The comment", "text": "Ja & nein", "role": "target"}]}])
        self.assertNotIn("both", json.dumps(task))  # the part of the sample is not shown


class ScoreTests(unittest.TestCase):
    SAMPLE = [{"item": "L1", "stratum": "both", "id": "t1_a"}, {"item": "L2", "stratum": "both", "id": "t1_b"},
              {"item": "L3", "stratum": "both", "id": "t1_c"}, {"item": "L4", "stratum": "both", "id": "t1_d"},
              {"item": "L5", "stratum": "one", "id": "t1_e"}, {"item": "L6", "stratum": "rest", "id": "t1_f"},
              {"item": "L7", "stratum": "rest", "id": "t1_g"}]
    LABELS = {"L1": "not_english", "L2": "not_english", "L3": "english", "L4": "english", "L5": "english", "L6": "not_english", "L7": "english"}
    SAID = {"t1_a": "not_english", "t1_b": "english", "t1_c": "not_english", "t1_d": "english", "t1_e": "unclear", "t1_f": "not_english", "t1_g": "english"}

    def test_counts_per_part(self):
        counts = score_language.count(self.SAMPLE, self.LABELS, self.SAID)
        self.assertEqual(counts["both"], {"comments": 4, "not English (author)": 2, "taken out rightly": 1, "taken out wrongly": 1,
                                          "left in wrongly": 1, "not English (model)": 2})
        self.assertEqual(counts["one"]["taken out wrongly"], 0)  # unclear takes nothing out
        # nobody reads a comment that the detectors let pass: what the model would say does not help it
        self.assertEqual(counts["rest"], {"comments": 2, "not English (author)": 1, "taken out rightly": 0, "taken out wrongly": 0,
                                          "left in wrongly": 1, "not English (model)": 1})
        self.assertEqual(counts["near"]["comments"], 0)

    def test_weighting_by_the_size_of_the_parts(self):
        counts = score_language.count(self.SAMPLE, self.LABELS, self.SAID)
        sizes = {"both": 400, "one": 100, "near": 50, "rest": 1000}
        self.assertEqual(score_language.weighted(counts, sizes, "not English (author)"), 400 * 2 / 4 + 1000 * 1 / 2)
        self.assertEqual(score_language.weighted(counts, sizes, "left in wrongly"), 400 * 1 / 4 + 1000 * 1 / 2)
        self.assertEqual(len(score_language.report(counts, sizes)[0].split("\t")), 2 + len(score_language.COUNTS))

    def test_margin_when_nothing_is_found(self):
        self.assertAlmostEqual(score_language.margin(0, 50), 1 - 0.05 ** (1 / 50))
        self.assertLess(score_language.margin(0, 5000), 0.001)
        self.assertIsNone(score_language.margin(1, 50))
        self.assertIsNone(score_language.margin(0, 0))
        self.assertAlmostEqual(score_language.upper(0, 50), score_language.margin(0, 50), places=6)  # the same margin when nothing is found
        self.assertGreater(score_language.upper(2, 30000), 2 / 30000)
        self.assertLess(score_language.upper(2, 30000), 0.0003)

    def test_labels_and_verdicts(self):
        with tempfile.TemporaryDirectory() as name:
            path = Path(name) / "labels.tsv"
            path.write_text("item\tlanguage\tnote\nL1\tenglish\t\nL2\t\tonly a note\nL3\tnot_english\tPortuguese\n")
            self.assertEqual(score_language.read_labels(path), {"L1": "english", "L3": "not_english"})
        self.assertEqual(score_language.verdicts({"t1_a": {"parsed": {"verdict": "english"}}, "t1_b": {"parsed": None}, "t1_c": {}}),
                         {"t1_a": "english", "t1_b": "unread", "t1_c": "unread"})


class AuditTests(unittest.TestCase):
    SAID = {f"t1_n{n:02d}": "not_english" for n in range(8)} | {f"t1_e{n:02d}": "english" for n in range(9)} | {"t1_u00": "unclear"}
    PASSED = {"t1_p00": "not_english", "t1_p01": "english"}

    def test_the_sample_is_drawn_from_what_the_filter_did(self):
        picked = language_audit.pick(self.SAID, self.PASSED, {"t1_n00", "t1_e00"}, {"removed": 3, "kept": 4})
        self.assertEqual(sorted(row["part"] for row in picked), ["kept"] * 4 + ["passed"] + ["removed"] * 3)
        self.assertFalse({"t1_n00", "t1_e00"} & {row["id"] for row in picked})          # the benchmark's comments are left out
        self.assertEqual({row["of"] for row in picked if row["part"] == "removed"}, {7})  # the size of the part, without them
        self.assertEqual({row["of"] for row in picked if row["part"] == "kept"}, {9})     # an unclear comment stays, so it is "kept"
        self.assertEqual([row["id"] for row in picked if row["part"] == "passed"], ["t1_p00"])
        self.assertTrue(all(row["verdict"] == "not_english" for row in picked if row["part"] != "kept"))
        again = language_audit.pick(self.SAID, self.PASSED, {"t1_n00", "t1_e00"}, {"removed": 5, "kept": 4})  # a larger draw holds the smaller one
        self.assertTrue({row["id"] for row in picked} <= {row["id"] for row in again})

    def test_key_and_score(self):
        key = [{"item": "A0001", "part": "removed", "id": "t1_a", "link_id": "t3_x", "subreddit": "de", "month": "2019-01", "verdict": "not_english", "of": 1000},
               {"item": "A0002", "part": "removed", "id": "t1_b", "link_id": "t3_x", "subreddit": "de", "month": "2019-01", "verdict": "not_english", "of": 1000},
               {"item": "A0003", "part": "kept", "id": "t1_c", "link_id": "t3_x", "subreddit": "de", "month": "2019-01", "verdict": "english", "of": 4000},
               {"item": "A0004", "part": "kept", "id": "t1_d", "link_id": "t3_x", "subreddit": "de", "month": "2019-01", "verdict": "english", "of": 4000}]
        with tempfile.TemporaryDirectory() as name:
            path = Path(name) / "audit.tsv"
            language_audit.write_key(path, key)
            self.assertEqual(language_audit.read_key(path), key)
        lines = language_audit.score(key, {"A0001": "not_english", "A0002": "english", "A0003": "english"})
        self.assertIn("removed\t1,000\t2\t2\t1\t1\t0", lines)
        self.assertIn("kept\t4,000\t2\t1\t0\t1\t0", lines)
        self.assertTrue(any(line.startswith("removed: 1 of 2 taken out wrongly (English), 50.0%; over the 1,000 comments of the part about 500") for line in lines))
        self.assertTrue(any(line.startswith("kept: 0 of 1 left in wrongly (not English)") and "allows up to" in line for line in lines))

    def test_the_audit_page_shows_no_verdict(self):
        task = annotate_language.task([{"item": "A0001", "part": "removed", "id": "t1_abc", "link_id": "t3_xyz", "subreddit": "de", "month": "2019-01",
                                        "verdict": "not_english", "of": 1000, "body": "Ja"}], annotate_language.AUDIT_LABELS, "test")
        self.assertNotIn("removed", json.dumps(task["items"]))
        self.assertNotIn("not_english", json.dumps(task["items"]))
        self.assertTrue(task["labels"].endswith("language_audit_labels.tsv"))


if __name__ == "__main__":
    unittest.main()
