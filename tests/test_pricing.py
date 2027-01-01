from datetime import date, timedelta

import pytest

from stock_market_model import market, pricing

# Real deals the old version got wrong, with the terms in their filings (docs/mistakes.md).
REAL = {
    "Penumbra: cash or stock, prorated": (
        {"consideration": "election", "cash_per_share": 374.0, "stock_ratio": 3.8721, "cash_fraction": 0.7326,
         "stock_issuer": "acquirer", "unaffected_price": 300.97}, 47.05, 322.71, 327.23, 0.99),
    "Corebridge: shares of a new parent": (
        {"consideration": "stock", "cash_per_share": 0, "stock_ratio": 1.0, "stock_issuer": "new_parent",
         "acquirer_ratio": 1.55516, "unaffected_price": 23.60}, 51.15, 32.89, 32.95, 0.99),
    "Caesars: cash": (
        {"consideration": "cash", "cash_per_share": 31.0, "unaffected_price": 20.77}, None, 31.0, 29.70, 0.873),
    "Dominion: cash and stock": (
        {"consideration": "cash_and_stock", "cash_per_share": 0.4082, "stock_ratio": 0.8138,
         "stock_issuer": "acquirer", "unaffected_price": 61.73}, 83.95, 68.73, 66.98, 0.750),
}  # fmt: skip


@pytest.mark.parametrize("terms,buyer,offer,price,odds", REAL.values(), ids=REAL)
def test_real_deals(terms, buyer, offer, price, odds):
    m = pricing.market_odds(terms, price, buyer)
    assert m["offer"] == pytest.approx(offer, abs=0.01)
    assert m["odds"] == pytest.approx(odds, abs=0.003)


@pytest.mark.parametrize(
    "terms,why",
    [
        ({"cash_per_share": 374.0, "stock_ratio": 3.8}, "unknown kind"),
        ({"consideration": "cash", "cash_per_share": 0}, "needs a cash price"),
        ({"consideration": "stock", "stock_ratio": 1.0}, "issuer"),
        ({"consideration": "stock", "stock_ratio": 1.0, "stock_issuer": "new_parent"}, "exchange ratio"),
        (
            {"consideration": "stock", "stock_ratio": 1.0, "cash_per_share": 5, "stock_issuer": "acquirer"},
            "election",
        ),
        (
            {"consideration": "election", "cash_per_share": 9, "stock_ratio": 1, "stock_issuer": "acquirer"},
            "in cash",
        ),
    ],
)
def test_deals_we_cannot_price_are_refused(terms, why):
    with pytest.raises(pricing.Refused, match=why):
        pricing.offer_value(terms, 50.0)


def test_stock_deal_without_a_buyer_price_is_refused():
    with pytest.raises(pricing.Refused, match="no price for the buyer"):
        pricing.offer_value({"consideration": "stock", "stock_ratio": 1.0, "stock_issuer": "acquirer"}, None)


@pytest.mark.parametrize(
    "price,offer,before,why",
    [
        (97.32, 98.86, 97.95, "too close"),  # 0.9% premium: a few cents would swing the odds from 0 to 1
        (16.29, 13.25, 11.88, "better bid"),  # MoneyGram, 2017: a rival had offered more
        (20.00, 36.00, 26.00, "below the pre-deal"),
    ],
)
def test_odds_without_meaning_are_refused(price, offer, before, why):
    with pytest.raises(pricing.Refused, match=why):
        pricing.implied_odds(price, offer, before)


def test_an_implausible_gap_is_held_for_a_person():
    terms = {"consideration": "cash", "cash_per_share": 556.18, "unaffected_price": 300.97}
    with pytest.raises(pricing.Refused, match="held for review"):
        pricing.market_odds(terms, 327.23)


def test_a_falling_market_lowers_the_break_price_and_raises_the_odds():
    fell = market.Conditions(bill_rate=0.04, index_move=0.85, credit_gap=3.0)
    assert pricing.break_price(150, 100, fell) == pytest.approx(85)
    assert pricing.fair_odds(145, 150, 100, 0.5, fell) == pytest.approx(60 / 65)
    assert pricing.fair_odds(145, 150, 100, 0.5, fell, moved=False) == pytest.approx(0.9)


def test_a_break_price_too_close_to_the_offer_is_not_used():
    rose = market.Conditions(bill_rate=0.04, index_move=1.45, credit_gap=1.5)
    assert pricing.break_price(150, 100, rose) == 100


def test_interest_discounts_the_offer_for_the_usual_wait():
    c = market.Conditions(bill_rate=0.05, index_move=1.0, credit_gap=1.5)
    worth = 150 / (1 + 0.05 * 44 / 365)
    assert pricing.fair_odds(145, 150, 100, 0.5, c, interest=True) == pytest.approx(45 / (worth - 100))


# Modelled on Clayton Williams, 2017, where the reader took the close from one day too early: $106.40
# instead of $103.98. The other prices are made up.
CLOSES = [
    (date(2017, 1, 10), 105.0), (date(2017, 1, 11), 107.0), (date(2017, 1, 12), 106.40), (date(2017, 1, 13), 103.98),
    (date(2017, 1, 17), 142.0), (date(2017, 1, 18), 141.5),
]  # fmt: skip


@pytest.mark.parametrize(
    "terms,why",
    [
        ({"price_before_announcement": 103.98}, ""),
        ({"price_before_announcement": 106.40}, "closed at 103.98"),
        ({"unaffected_price": 105.0}, ""),
        ({"unaffected_price": 99.0}, "not a closing price"),
        ({"consideration": "cash", "cash_per_share": 138.0, "premium_percent": 32.7}, ""),
    ],
)
def test_the_pre_deal_price_is_checked_against_the_stocks_history(terms, why):
    found = pricing.wrong_before({"signed_date": "2017-01-13"} | terms, CLOSES)
    assert why in found and bool(found) is bool(why)


def test_without_price_history_the_pre_deal_price_is_not_trusted():
    assert pricing.wrong_before({"signed_date": "2017-01-13", "price_before_announcement": 103.98}, [])


def test_market_numbers_never_come_from_a_later_day():
    series = [(date(2027, 1, 4), 1.0), (date(2027, 1, 6), 2.0)]
    assert market.on_or_before(series, date(2027, 1, 5), "x") == 1.0
    for day in (date(2027, 1, 3), date(2027, 1, 6) + timedelta(days=11)):
        with pytest.raises(RuntimeError):
            market.on_or_before(series, day, "x")
