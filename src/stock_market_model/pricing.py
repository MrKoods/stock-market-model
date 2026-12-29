"""The market's odds that a deal closes, worked out from prices.

    odds = (price now - price before the deal) / (offer - price before the deal)

One formula per kind of deal, and anything that can't be priced is refused. An earlier version added cash and
stock together for every deal. For a cash-OR-stock choice that turned a $323 offer into $556, and a deal the
market saw as nearly certain looked like a 10% chance (docs/mistakes.md).
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

KINDS = ("cash", "stock", "cash_and_stock", "election")
MIN_PREMIUM = 0.05  # below this the formula divides by almost nothing and noise swings the odds
MAX_SPREAD = 0.20  # a wider gap is far more often a misread offer than a real one
MIN_ODDS = 0.60  # same reason


class Refused(ValueError):
    """No odds for this deal. The message says why."""


def number(value: Any) -> float | None:
    try:
        return None if value in (None, "") else float(str(value).replace(",", "").replace("$", ""))
    except ValueError:
        return None


def before_price(terms: Mapping[str, Any]) -> float | None:
    """The stock's price before the market knew: before a leak if there was one, else before the announcement.

    Many filings give only "a premium of 47.1%". For an all-cash offer that is enough to work the price out.
    """
    direct = number(terms.get("unaffected_price")) or number(terms.get("price_before_announcement"))
    if direct:
        return direct
    premium, cash = number(terms.get("premium_percent")), number(terms.get("cash_per_share"))
    if premium is None or premium <= -100 or not cash or terms.get("consideration") != "cash":
        return None
    return round(cash / (1 + premium / 100), 4)


def offer_value(terms: Mapping[str, Any], buyer_price: float | None = None) -> float:
    """Dollars one target share receives if the deal closes, at the buyer's price now."""
    kind = terms.get("consideration")
    cash = number(terms.get("cash_per_share")) or 0.0
    ratio = number(terms.get("stock_ratio")) or 0.0
    if kind not in KINDS:
        raise Refused(f"unknown kind of deal: {kind!r}")
    if kind == "cash":
        if cash <= 0 or ratio:
            raise Refused("a cash deal needs a cash price and no stock")
        return cash
    if ratio <= 0:
        raise Refused(f"{kind}: no stock ratio")
    if not buyer_price:
        raise Refused(f"{kind}: no price for the buyer's stock")
    share = buyer_price
    issuer = terms.get("stock_issuer")
    if issuer == "new_parent":
        # Each buyer share becomes `acquirer_ratio` new shares, so one new share is worth price / ratio.
        per = number(terms.get("acquirer_ratio")) or 0.0
        if per <= 0:
            raise Refused("shares of a new parent company, but the buyer's own exchange ratio is missing")
        share = buyer_price / per
    elif issuer != "acquirer":
        raise Refused(f"unknown issuer of the shares: {issuer!r}")
    if kind == "stock":
        if cash:
            raise Refused("a stock deal that also names cash: is it both, or an election?")
        return ratio * share
    if cash <= 0:
        raise Refused(f"{kind}: no cash amount")
    if kind == "cash_and_stock":
        return cash + ratio * share
    mix = number(terms.get("cash_fraction")) or 0.0
    if not 0 < mix < 1:
        raise Refused("election: the overall share paid in cash is missing")
    return mix * cash + (1 - mix) * ratio * share


def implied_odds(price: float, offer: float, before: float) -> float:
    """The formula above. Refuses the cases where it has no meaning."""
    if offer - before < MIN_PREMIUM * offer:
        raise Refused(f"offer {offer:.2f} is too close to the pre-deal price {before:.2f}")
    if price > offer * 1.02:
        raise Refused(f"price {price:.2f} is above the offer {offer:.2f}: a better bid may be expected")
    if price < before - 0.02 * offer:
        raise Refused(f"price {price:.2f} is below the pre-deal price {before:.2f}")
    return min(0.99, max(0.01, (price - before) / (offer - before)))


def market_odds(terms: Mapping[str, Any], price: float, buyer_price: float | None = None) -> dict[str, float]:
    """Offer value and odds for one deal, or Refused."""
    before = before_price(terms)
    if not before:
        raise Refused("no pre-deal price in the filing")
    offer = offer_value(terms, buyer_price)
    odds = implied_odds(price, offer, before)
    spread = offer / price - 1
    if spread > MAX_SPREAD or odds < MIN_ODDS:
        raise Refused(f"held for review: gap {spread:.0%}, odds {odds:.0%}. Check the offer against the filing")
    return {"offer": round(offer, 4), "price": round(price, 4), "before": before,
            "spread": round(spread, 4), "odds": round(odds, 4), "buyer_price": buyer_price or 0.0}  # fmt: skip
