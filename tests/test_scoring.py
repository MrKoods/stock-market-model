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
    return {"ticker": ticker, "p_model": p_model, "p_market": p_market, "outcome": outcome, "status": status,
            "made_utc": "2026-12-29T23:41:16Z"} | more  # fmt: skip


def test_an_old_and_a_new_forecast_of_one_deal_count_once():
    # Penske Automotive has one from the old project (odds saved as text) and one from this one.
    c = scoring.live([
        graded("PAG", "0.9600", "0.9900", 1, id="588d75aa93d24218"),
        graded("PAG", 0.9858, 0.9857, 1, id="000114036126049638", cik=1019849),
        graded("INSM", 0.9654, 0.9658, 1),
        graded("PTC", 0.86, 0.87, None, status="void"),
    ])  # fmt: skip
    assert c.deals == 2


def test_nothing_graded_means_no_score():
    assert scoring.live([graded("SLAB", 0.9, 0.93, None, status="open")]) is None


def test_early_grades_wait_for_the_rest_of_their_month():
    """Deals that close are graded first, so scoring them at once would flatter us."""
    january = [graded("AAA", 0.97, 0.95, 1, made_utc="2027-01-05T00:00:00Z"),
               graded("BBB", 0.97, 0.95, None, "open", made_utc="2027-01-06T00:00:00Z")]  # fmt: skip
    february = [graded("CCC", 0.97, 0.95, 0, made_utc="2027-02-05T00:00:00Z")]
    assert scoring.live(january) is None
    assert scoring.live(january + february).deals == 1
    assert scoring.progress(january)[0] == {"month": "2027-01", "open": 1, "graded": 1, "void": 0}


def test_updates_stay_out_of_the_score():
    first = graded("AAA", 0.97, 0.95, 1)
    update = graded("AAA", 0.20, 0.95, 1, update=True)
    assert scoring.live([first, update]) == scoring.live([first])
    assert scoring.progress([first, update])[0]["graded"] == 1


def test_calibration():
    assert scoring.calibration([0.95, 0.95, 1.0, 0.2], [1, 0, 1, 0]) == [
        {"from": 0.2, "n": 1, "said": 0.2, "happened": 0.0},
        {"from": 0.9, "n": 3, "said": pytest.approx(0.9667), "happened": pytest.approx(0.6667)},
    ]
