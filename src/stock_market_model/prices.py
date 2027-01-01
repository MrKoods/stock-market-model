"""Closing prices from Yahoo, as traded.

Not adjusted for dividends: an offer is in dollars of the day, and adjusting shrinks the old price of every
dividend payer.
"""

from __future__ import annotations

from collections.abc import Callable
from datetime import date

Prices = Callable[[str], float | None]


def last_close(ticker: str) -> float | None:
    import yfinance as yf

    bars = yf.Ticker(ticker.replace(".", "-")).history(period="7d", auto_adjust=False)
    if not len(bars):
        return None
    closes = bars["Close"].dropna()
    return float(closes.iloc[-1]) if len(closes) else None


def closes(ticker: str, start: date, end: date) -> list[tuple[date, float]]:
    """Daily closes from `start` up to, but not including, `end`."""
    import yfinance as yf

    bars = yf.Ticker(ticker.replace(".", "-")).history(start=str(start), end=str(end), auto_adjust=False)
    return [(t.date(), float(v)) for t, v in bars["Close"].dropna().items()] if len(bars) else []


def bill_rate() -> float:
    """The 13-week Treasury bill rate, as a share (0.04 = 4% a year)."""
    rate = last_close("^IRX")
    if rate is None or not 0 <= rate < 25:
        raise RuntimeError("no Treasury bill rate")
    return rate / 100
