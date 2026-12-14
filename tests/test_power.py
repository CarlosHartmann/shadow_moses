"""Tests for the power calculation of step 16 (0-assets/main_study/D-item-selection/16-packages/power.py). They need no data: the lists are made up."""

import sys
import unittest
from pathlib import Path

import numpy as np

MAIN = Path(__file__).resolve().parents[1] / "0-assets" / "main_study"
sys.path.insert(0, str(MAIN / "shared"))
from steps import step_dir  # noqa: E402

sys.path.insert(0, str(step_dir("16")))
import design  # noqa: E402
import power  # noqa: E402


def made_up_lists(per_cell: int = 400, short: tuple[str, ...] = ()) -> dict:
    """Every cell has `per_cell` comments by users of its own in 40 subreddits that all groups share; the groups in `short` have 30."""
    rng = np.random.default_rng(0)
    lists, user = {}, 0
    for group in design.GROUPS:
        for year in design.YEARS:
            n = 30 if group in short else per_cell
            lists[(group, year)] = (np.arange(user, user + n, dtype=np.int32), rng.integers(0, 40, n).astype(np.int32), n)
            user += n
    return lists


class DataTests(unittest.TestCase):
    def test_a_cell_is_read_until_its_quota_or_its_end(self):
        rng = np.random.default_rng(1)
        taken = power.qualifying(rng, 10_000, 50, 0.1)
        self.assertEqual(len(taken), 50)
        self.assertTrue((np.diff(taken) > 0).all())
        self.assertLess(len(power.qualifying(rng, 100, 50, 0.1)), 50)
        self.assertEqual(len(power.qualifying(rng, 0, 50, 0.1)), 0)
        depths = [power.qualifying(rng, 100_000, 50, 0.1)[-1] + 1 for _ in range(400)]
        self.assertAlmostEqual(np.mean(depths), 500, delta=25)  # the quota divided by the yield

    def test_what_is_read_is_the_whole_list_where_it_runs_out(self):
        lists = made_up_lists(short=("gender_female",))
        drawn = power.sample(np.random.default_rng(2), lists, ("gender_female", "gender_male"), 20, {"gender_female": 0.2, "gender_male": 0.2})
        self.assertEqual(drawn["read"][0], 30 * len(design.YEARS))
        self.assertLess(drawn["read"][1], 400 * len(design.YEARS))
        self.assertEqual((drawn["group"] == 1).sum(), 20 * len(design.YEARS))
        self.assertLess((drawn["group"] == 0).sum(), 20 * len(design.YEARS))

    def test_the_shares_hold_on_average_over_the_random_effects(self):
        rng = np.random.default_rng(3)
        for share in (0.07, 0.2, 0.5):
            intercept = power.intercepts(np.array([share]), 0.8)[0]
            self.assertAlmostEqual(power.expit(intercept + rng.normal(0, 0.8, 400_000)).mean(), share, delta=0.002)
        self.assertAlmostEqual(power.intercepts(np.array([0.2]), 0.0)[0], np.log(0.2 / 0.8), places=6)
        n = 200_000
        y = power.outcomes(rng, np.full(n, 0.12), rng.integers(0, n, n), rng.integers(0, 300, n), 0.5)
        self.assertAlmostEqual(y.mean(), 0.12, delta=0.01)


class FitTests(unittest.TestCase):
    def test_the_regression_finds_known_coefficients(self):
        rng = np.random.default_rng(4)
        n = 60_000
        X = np.column_stack([np.ones(n), rng.integers(0, 2, n), rng.normal(size=n)])
        y = (rng.random(n) < power.expit(X @ np.array([-1.5, 0.4, 0.3]))).astype(float)
        beta, fitted, _ = power.logistic(X, y)
        np.testing.assert_allclose(beta, [-1.5, 0.4, 0.3], atol=0.05)
        self.assertAlmostEqual(fitted.mean(), y.mean(), places=6)

    def test_the_errors_allow_for_subreddits(self):
        """Where each subreddit lies on one side and moves the share, the plain error is too small and the clustered one about right."""
        rng = np.random.default_rng(5)
        estimates, clustered, plain = [], [], []
        for _ in range(300):
            subreddit = rng.integers(0, 40, 2000)
            side = (subreddit < 20).astype(float)
            X = np.column_stack([np.ones(2000), side])
            y = (rng.random(2000) < power.expit(-1.4 + rng.normal(0, 0.5, 40)[subreddit])).astype(float)
            beta, covariance = power.clustered(X, y, np.arange(2000), subreddit)
            estimates.append(beta[1])
            clustered.append(np.sqrt(covariance[1, 1]))
            plain.append(np.sqrt(power.logistic(X, y)[2][1, 1]))
        self.assertAlmostEqual(np.mean(clustered) / np.std(estimates), 1, delta=0.15)
        self.assertLess(np.mean(plain) / np.std(estimates), 0.8)

    def test_the_difference_in_points(self):
        rng = np.random.default_rng(6)
        n = 40_000
        side = rng.integers(0, 2, n).astype(float)
        X = np.column_stack([np.ones(n), side])
        y = (rng.random(n) < 0.175 + 0.05 * side).astype(float)
        beta, covariance = power.clustered(X, y, np.arange(n), rng.integers(0, 500, n))
        points, error = power.in_points(X, beta, covariance, 1)
        self.assertAlmostEqual(points, y[side == 1].mean() - y[side == 0].mean(), places=6)
        self.assertAlmostEqual(error, np.sqrt(0.225 * 0.775 / (n / 2) + 0.175 * 0.825 / (n / 2)), delta=0.0005)


class LineTests(unittest.TestCase):
    def setUp(self):
        power._lists[99] = made_up_lists()
        self.addCleanup(power._lists.pop, 99)

    def line(self, test, difference, quota=60, share=0.2, replicates=60):
        return power.line((test, 99, "measured", share, 0.25, difference, quota, replicates, False))

    def test_a_difference_is_found_more_often_than_none(self):
        for test in ("H3 women, men", "H6 progressive, conservative", "H5 L1, L2", "H4 generations", "H1 trend"):
            with self.subTest(test):
                self.assertGreater(float(self.line(test, 0.15)["found"]), 0.8)
                self.assertLess(float(self.line(test, 0.0)["found"]), 0.15)

    def test_the_same_line_comes_out_the_same(self):
        self.assertEqual(self.line("H3 women, men", 0.05), self.line("H3 women, men", 0.05))

    def test_the_language_test_reads_more_for_the_same_quota(self):
        plain, language = self.line("H3 women, men", 0.05, quota=10), self.line("H5 L1, L2", 0.05, quota=10)
        self.assertGreater(language["comments read"], 1.5 * plain["comments read"])  # only users with a known generation count

    def test_the_user_names_are_an_interval_test(self):
        """With no difference and many contexts the difference is shown to lie below the margin; with a difference at the margin it is not."""
        test = "H8 user names, 1 per 5 unknown"
        power._lists[99] = made_up_lists(per_cell=3000)
        self.assertGreater(float(self.line(test, 0.0, quota=100)["found"]), 0.9)
        self.assertLess(float(self.line(test, power.MARGIN, quota=100)["found"]), 0.15)

    def test_every_line_of_the_grids_names_a_test_and_a_cap_that_exist(self):
        for task in power.grid() + power.mixed_grid():
            self.assertIn(task[0], power.TESTS)
            self.assertIn(task[1], design.CANDIDATE_CAPS)
            self.assertIn(task[2], power.YIELD)



if __name__ == "__main__":
    unittest.main()
