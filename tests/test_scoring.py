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


def graded(ticker, p_model, p_market, outcome, status="graded", **more):
    return {"ticker": ticker, "p_model": p_model, "p_market": p_market, "outcome": outcome, "status": status, **more}


def test_an_old_and_a_new_forecast_of_one_deal_count_once():
    # Penske Automotive has one from the old project (odds saved as text) and one from this one.
    c = scoring.live([
        graded("PAG", "0.9600", "0.9900", 1, id="588d75aa93d24218"),
        graded("PAG", 0.9858, 0.9857, 1, id="000114036126049638", cik=1019849),
        graded("INSM", 0.9654, 0.9658, 1),
        graded("SLAB", 0.9, 0.93, None, status="open"),
        graded("PTC", 0.86, 0.87, None, status="void"),
    ])  # fmt: skip
    assert c.deals == 2


def test_nothing_graded_means_no_score():
    assert scoring.live([graded("SLAB", 0.9, 0.93, None, status="open")]) is None


def test_calibration():
    assert scoring.calibration([0.95, 0.95, 1.0, 0.2], [1, 0, 1, 0]) == [
        {"from": 0.2, "n": 1, "said": 0.2, "happened": 0.0},
        {"from": 0.9, "n": 3, "said": pytest.approx(0.9667), "happened": pytest.approx(0.6667)},
    ]
