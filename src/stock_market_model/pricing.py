"""The market's odds that a deal closes, worked out from prices.

    odds = (price now - price before the deal) / (offer - price before the deal)

One formula per kind of deal, and anything that can't be priced is refused. An earlier version added cash and
stock together for every deal. For a cash-OR-stock choice that turned a $323 offer into $556, and a deal the
market saw as nearly certain looked like a 10% chance (docs/mistakes.md).
"""

from __future__ import annotations

from collections.abc import Mapping
from datetime import date, timedelta
from typing import Any

from .market import Conditions

KINDS = ("cash", "stock", "cash_and_stock", "election")
MIN_PREMIUM = 0.05  # below this the formula divides by almost nothing and noise swings the odds
MAX_SPREAD = 0.20  # a wider gap is far more often a misread offer than a real one
MIN_ODDS = 0.60  # same reason
USUAL_WAIT = 44 / 365  # years from the filing to the close: the median of past deals (research/past_deals/RULES.md)


class Refused(ValueError):
    """No odds for this deal. The message says why."""


class Odd(Refused):
    """Odds can be worked out, but they look strange. Either the deal is in trouble or a fact was misread."""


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


def wrong_before(terms: Mapping[str, Any], closes: list[tuple[date, float]]) -> str:
    """Why the pre-deal price doesn't fit the stock's own price history, or "" if it does.

    The reader's most common mistake is a price from one day too early. The announcement shows up as a jump, and
    the right price is the close just before it.
    """
    before, signed = before_price(terms), date.fromisoformat(str(terms["signed_date"]))
    if not before:
        return "no pre-deal price"

    def fits(close: float) -> bool:
        return abs(close - before) <= 0.006 * before  # a premium rounded to half a point moves the price this much

    if number(terms.get("unaffected_price")):
        # The day of a leak isn't recorded, so it only has to be a real close from before the signing.
        found = any(fits(c) for d, c in closes if d <= signed)
        return "" if found else f"pre-deal price {before:.2f} is not a closing price from the year before the deal"
    week = timedelta(days=6)
    near = [(a[1], b[1]) for a, b in zip(closes, closes[1:], strict=False) if signed <= b[0] <= signed + week]
    if not near:
        return "no price history around the announcement"
    last, after = max(near, key=lambda pair: abs(pair[1] / pair[0] - 1))
    if abs(after / last - 1) < 0.03:  # no clear jump, so the day can't be told
        found = any(fits(c) for d, c in closes if signed - week <= d <= signed + week)
        return "" if found else f"pre-deal price {before:.2f} is not a closing price from around the announcement"
    return "" if fits(last) else f"pre-deal price {before:.2f}, but the stock closed at {last:.2f} before it jumped"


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
        raise Odd(f"price {price:.2f} is above the offer {offer:.2f}: a better bid may be expected")
    if price < before - 0.02 * offer:
        raise Odd(f"price {price:.2f} is below the pre-deal price {before:.2f}")
    return min(0.99, max(0.01, (price - before) / (offer - before)))


def fair_odds(
    price: float,
    offer: float,
    before: float,
    years_left: float,
    c: Conditions,
    interest: bool = False,
    moved: bool = True,
) -> float:
    """The same formula with two corrections, each of which can be switched off to measure it.

    `interest`: the offer is paid later, so it is worth a little less today. Off: on past deals it changed nothing.
    `moved`: if the deal breaks, the stock goes back to its old price plus whatever the market has done since.
    """
    worth, floor = offer, before
    if interest:
        worth = offer / (1 + c.bill_rate * min(USUAL_WAIT, max(years_left, 0.0)))
    if moved:
        floor = break_price(offer, before, c)
    return min(0.99, max(0.01, (price - floor) / (worth - floor)))


def break_price(offer: float, before: float, c: Conditions) -> float:
    """What the stock is likely worth if the deal breaks. Unchanged if the result is too close to the offer to use."""
    moved = before * c.index_move
    return moved if offer - moved >= MIN_PREMIUM * offer else before


def market_odds(
    terms: Mapping[str, Any], price: float, buyer_price: float | None = None, allow_odd: bool = False
) -> dict[str, Any]:
    """Offer value and odds for one deal, or Refused.

    With `allow_odd`, a strange-looking deal comes back with the reason under `odd`. The caller must then
    double-check the facts before using it.
    """
    before = before_price(terms)
    if not before:
        raise Refused("no pre-deal price in the filing")
    offer = offer_value(terms, buyer_price)
    spread, odd = offer / price - 1, ""
    try:
        odds = implied_odds(price, offer, before)
        if spread > MAX_SPREAD or odds < MIN_ODDS:
            raise Odd(f"held for review: gap {spread:.0%}, odds {odds:.0%}. Check the offer against the filing")
    except Odd as e:
        if not allow_odd:
            raise
        odds, odd = min(0.99, max(0.01, (price - before) / (offer - before))), str(e)
    return {"offer": round(offer, 4), "price": round(price, 4), "before": before, "spread": round(spread, 4),
            "odds": round(odds, 4), "buyer_price": buyer_price or 0.0, "odd": odd}  # fmt: skip
