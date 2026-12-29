"""One deal, start to finish: read the filing, check it, work out the market's odds.

Our own odds are not here yet. They come from a statistical model that has to earn its place on past deals first.
"""

from __future__ import annotations

from typing import Any

from . import llm, prices, pricing, reader, sec


def assess(
    company: str,
    form: str,
    text: str,
    price_of: prices.Prices,
    target_ticker: str,
    runner: llm.Runner | None = None,
) -> dict[str, Any]:
    """Terms and market odds, or the reasons there are none."""
    result = reader.read(company, form, text, runner=runner)
    result |= {"ticker": target_ticker, "market": None, "refused": ""}
    if result["status"] != "verified":
        return result | {"refused": "the two readings did not both check out"}
    price = price_of(target_ticker)
    if price is None:
        return result | {"refused": "no price for the target"}
    buyer = result["terms"].get("acquirer_ticker")
    try:
        needs_buyer = result["terms"]["consideration"] != "cash"
        buyer_price = price_of(str(buyer)) if needs_buyer and buyer else None
        result["market"] = pricing.market_odds(result["terms"], price, buyer_price)
    except pricing.Refused as e:
        result["refused"] = str(e)
    return result


def assess_ticker(ticker: str) -> dict[str, Any]:
    filing = sec.merger_filing(ticker)
    if filing is None:
        raise LookupError(f"{ticker} has no recent merger filing")
    text = sec.text_of(filing.url)
    if not text:
        raise LookupError(f"the filing is empty: {filing.url}")
    return assess(ticker, filing.form, text, prices.last_close, ticker) | {"source": filing.url}
