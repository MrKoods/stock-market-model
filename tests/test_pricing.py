import pytest

from stock_market_model import pricing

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
