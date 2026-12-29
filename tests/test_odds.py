import sys
from datetime import date
from pathlib import Path

import numpy as np
import pytest

from stock_market_model import odds
from stock_market_model.pricing import Refused

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "research" / "past_deals"))
import judge  # noqa: E402

TERMS = {
    "consideration": "cash", "cash_per_share": 50, "stock_ratio": 0, "price_before_announcement": 40,
    "outside_date": "2027-07-01", "financing_condition": False, "regulatory_approvals": ["HSR", "CFIUS"],
    "shareholder_votes": ["target stockholders"],
}  # fmt: skip


def made_up(n, insight, seed, broken_share=0.05, keep=0.25):
    """Deals whose true odds are the market's, shifted by one fact the market ignores when `insight` > 0."""
    rng = np.random.default_rng(seed)
    x = np.zeros((n, len(odds.FACTS)))
    x[:, 0] = rng.normal(2.6 if broken_share < 0.1 else 1.5, 1, n)
    x[:, 1:] = rng.normal(size=(n, len(odds.FACTS) - 1))
    y = (rng.random(n) < 1 / (1 + np.exp(-(x[:, 0] + insight * x[:, 1])))).astype(int)
    kept = (y == 0) | (rng.random(n) < keep)
    return {"rows": x[kept], "happened": y[kept], "counts": np.where(y[kept] == 0, 1.0, 1 / keep)}


def test_raw_odds_and_facts():
    assert odds.raw_odds(TERMS, 48, None) == pytest.approx(0.8)
    assert odds.raw_odds(TERMS, 30, None) == 0.01  # below the old price: kept, not dropped
    row = dict(zip(odds.FACTS, odds.facts(TERMS, 48, None, date(2027, 1, 1)), strict=True))
    assert row["all_cash"] == 1 and row["foreign_review"] == 1 and row["buyer_vote"] == 0
    assert row["premium"] == pytest.approx(0.25) and row["years_to_deadline"] == pytest.approx(181 / 365)
    with pytest.raises(Refused):
        odds.raw_odds(TERMS | {"price_before_announcement": 49}, 49.5, None)


def test_the_fit_recovers_the_true_odds_despite_uneven_sampling():
    d = made_up(20_000, 0.0, 1)
    m = odds.corrected_market(d["rows"], d["happened"], d["counts"])
    assert m.predict([[2.0], [0.0]]) == pytest.approx([0.881, 0.5], abs=0.03)


def test_a_model_with_no_insight_rarely_passes():
    results = [judge.verdict(made_up(3000, 0, s), made_up(3000, 0, 100 + s), s)["verdict"] for s in range(20)]
    assert results.count("pass") <= 2


def test_a_truly_better_model_passes():
    results = [judge.verdict(made_up(3000, 1.5, s), made_up(3000, 1.5, 100 + s), s)["verdict"] for s in range(5)]
    assert results.count("pass") >= 4


def test_too_few_broken_deals_keeps_the_test_sealed():
    small = made_up(200, 0, 3)
    assert (np.asarray(small["happened"]) == 0).sum() < judge.MIN_BROKEN
    r = judge.verdict(made_up(3000, 0, 1), small)
    assert r["verdict"] == "not enough data" and r["opened"] is False and "gain" not in r
