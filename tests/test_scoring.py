import math

import numpy as np
import pytest

from stock_market_model import scoring


def world(n=2000, seed=0):
    rng = np.random.default_rng(seed)
    truth = rng.uniform(0.5, 0.99, n)
    return truth, (rng.random(n) < truth).astype(int), [str(i) for i in range(n)]


def test_knowing_more_than_the_market_shows_up():
    truth, y, deals = world()
    c = scoring.compare(truth, np.full(len(y), y.mean()), y, deals)
    assert c.edge > 0 and c.t > 2


def test_copying_the_market_is_not_skill():
    truth, y, deals = world()
    c = scoring.compare(truth, truth, y, deals)
    assert c.edge == 0 and math.isnan(c.t)


def test_a_deal_forecast_every_month_counts_once():
    c = scoring.compare([0.9] * 6, [0.8, 0.7] * 3, [1] * 6, ["a", "a", "a", "b", "b", "b"])
    assert c.deals == 2


def test_calibration():
    assert scoring.calibration([0.95, 0.95, 1.0, 0.2], [1, 0, 1, 0]) == [
        {"from": 0.2, "n": 1, "said": 0.2, "happened": 0.0},
        {"from": 0.9, "n": 3, "said": pytest.approx(0.9667), "happened": pytest.approx(0.6667)},
    ]
