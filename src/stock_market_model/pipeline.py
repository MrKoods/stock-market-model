"""One deal, start to finish: read the filing, check it, work out the market's odds.

Our own odds are added by `daily.py`.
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
    return result | priced(result["terms"], target_ticker, price_of)


def priced(
    terms: dict[str, Any], target_ticker: str, price_of: prices.Prices, allow_odd: bool = False
) -> dict[str, Any]:
    """The market's odds at today's prices, or why there are none."""
    price = price_of(target_ticker)
    if price is None:
        return {"market": None, "refused": "no price for the target"}
    buyer = terms.get("acquirer_ticker")
    try:
        needs_buyer = terms["consideration"] != "cash"
        buyer_price = price_of(str(buyer)) if needs_buyer and buyer else None
        return {"market": pricing.market_odds(terms, price, buyer_price, allow_odd), "refused": ""}
    except pricing.Refused as e:
        return {"market": None, "refused": str(e)}


def assess_ticker(ticker: str) -> dict[str, Any]:
    filing = sec.merger_filing(ticker)
    if filing is None:
        raise LookupError(f"{ticker} has no recent merger filing")
    text = sec.text_of(filing.url)
    if not text:
        raise LookupError(f"the filing is empty: {filing.url}")
    return assess(ticker, filing.form, text, prices.last_close, ticker) | {"source": filing.url}
