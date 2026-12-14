"""Why the mixed model of power.py mixed finds almost nothing at a share of 0.12 (2026-12-13; ../notes.txt, "The mixed model").

single: three data sets of H5 at each share; per data set the difference and its standard error by the clustered
        regression and by the mixed model with random effects for users and subreddits, the intercept and the two
        variances of the mixed model. At 0.12 the user variance runs away.
compare: 60 data sets each of H5 (cap 1) and H3 (cap 5) at a share of 0.12 and a subreddit SD of 0.5, with and
        without a difference: how often the difference is found by the clustered regression, by a mixed model with
        the subreddit's random effect alone, and by the one with both.
It prints and writes nothing. A few minutes on one core.

Run: poetry run python 0-assets/main_study/D-item-selection/16-packages/check/mixed_fit.py single|compare
"""

from __future__ import annotations

import math
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import power  # noqa: E402


def fit(data: dict, groups: np.ndarray):
    import gpboost

    model = gpboost.GPModel(group_data=groups, likelihood="bernoulli_logit", num_parallel_threads=1)
    model.fit(y=data["y"], X=data["X"], params={"trace": False})
    return np.asarray(model.get_coef(std_err=True)), np.asarray(model.get_cov_pars())


def single() -> None:
    lists = power.read_lists(1)
    for share in power.SHARES:
        rng = np.random.default_rng(7)
        for _ in range(3):
            data = power.data_set(rng, lists, "H5 L1, L2", 150, power.YIELD["measured"], share, 0.25, power.DIFFERENCE)
            beta, covariance = power.clustered(data["X"], data["y"], data["user"], data["subreddit"])
            table, variances = fit(data, np.column_stack([data["user"], data["subreddit"]]))
            print(f"share {share}: {len(data['y'])} comments of {len(set(data['user']))} users | clustered {beta[1]:.3f} (error {math.sqrt(covariance[1, 1]):.3f})"
                  f" | mixed {table[0, 1]:.3f} (error {table[1, 1]:.3f}), intercept {table[0, 0]:.2f}, variances of user and subreddit {variances.round(3).tolist()}", flush=True)


def compare(data_sets: int = 60) -> None:
    for test, cap in (("H5 L1, L2", 1), ("H3 women, men", 5)):
        lists = power.read_lists(cap)
        for difference in (power.DIFFERENCE, 0.0):
            rng = np.random.default_rng(11)
            found = {"clustered": 0, "subreddit alone": 0, "user and subreddit": 0}
            for _ in range(data_sets):
                data = power.data_set(rng, lists, test, 100, power.YIELD["measured"], 0.12, 0.5, difference)
                beta, covariance = power.clustered(data["X"], data["y"], data["user"], data["subreddit"])
                found["clustered"] += data["direction"] * beta[1] / math.sqrt(covariance[1, 1]) > 1.96
                table, _ = fit(data, data["subreddit"].reshape(-1, 1))
                found["subreddit alone"] += data["direction"] * table[0, 1] / table[1, 1] > 1.96
                coefficient, error = power.mixed(data["X"], data["y"], data["user"], data["subreddit"], 1)
                found["user and subreddit"] += bool(error > 0 and data["direction"] * coefficient / error > 1.96)
            print(f"{test}, cap {cap}, difference {difference}: found in {found} of {data_sets} data sets", flush=True)


if __name__ == "__main__":
    {"single": single, "compare": compare}[sys.argv[1]]()
