import sys
from datetime import date
from pathlib import Path

import numpy as np
import pytest

from stock_market_model import odds
from stock_market_model.market import Conditions
from stock_market_model.pricing import Refused

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "research" / "past_deals"))
import judge  # noqa: E402

TERMS = {
    "consideration": "cash", "cash_per_share": 50, "stock_ratio": 0, "price_before_announcement": 40,
    "outside_date": "2027-07-01", "financing_condition": False, "regulatory_approvals": ["HSR", "CFIUS"],
}  # fmt: skip
DAY = date(2027, 1, 1)
CALM = Conditions(bill_rate=0.04, index_move=1.0, credit_gap=1.6)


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
    assert odds.raw_odds(TERMS, 48, None, DAY, CALM) == pytest.approx(0.8)
    assert odds.raw_odds(TERMS, 30, None, DAY, CALM) == 0.01  # below the old price: kept, not dropped
    row = odds.every_fact(TERMS, 48, None, DAY, CALM)
    assert row["all_cash"] == 1 and row["foreign_review"] == 1 and row["buyer_vote"] == 0 and row["above_offer"] == 0
    assert row["premium"] == pytest.approx(0.25) and row["years_to_deadline"] == pytest.approx(181 / 365)
    assert odds.every_fact(TERMS, 50.5, None, DAY, CALM)["above_offer"] == 1
    assert odds.facts(TERMS, 48, None, DAY, CALM) == [row[n] for n in odds.FACTS]
    with pytest.raises(Refused):
        odds.raw_odds(TERMS | {"price_before_announcement": 49}, 49.5, None, DAY, CALM)


def test_every_fact_the_odds_use_can_change():
    """The buyer's vote was 0 for all 219 past deals, because it was looked up under a name the reader never filled."""
    stock = TERMS | {"consideration": "stock", "cash_per_share": 0, "stock_ratio": 1, "stock_issuer": "acquirer"}
    other = {"buyer_vote": True, "financing_condition": True, "regulatory_approvals": [],
             "outside_date": "2028-01-01",
             "acquirer_ticker": "BRCH"}  # fmt: skip
    a = odds.facts(stock | {"buyer_vote": False}, 48, 50, DAY, CALM)
    b = odds.facts(stock | other, 50.5, 50, DAY, Conditions(0.04, 1.0, 5.0))
    assert all(x != y for x, y in zip(a, b, strict=True))


def test_a_stock_deal_is_refused_until_the_vote_question_is_answered():
    stock = TERMS | {"consideration": "stock", "cash_per_share": 0, "stock_ratio": 1, "stock_issuer": "acquirer"}
    for unknown in ({}, {"buyer_vote": None}):
        with pytest.raises(Refused, match="must vote"):
            odds.facts(stock | unknown, 48, 50, DAY, CALM)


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
