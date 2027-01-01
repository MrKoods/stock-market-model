"""What the whole market was doing on a given day: interest rates, the S&P 500 and credit stress. Free sources, no key.

The same numbers are used for past deals and live ones, so the odds are always worked out the same way.
"""

from __future__ import annotations

import csv
import io
from bisect import bisect_right
from dataclasses import dataclass
from datetime import date, timedelta
from functools import lru_cache

import requests

Series = list[tuple[date, float]]
STALE_DAYS = 10  # longer than any holiday: an older number means the source has stopped


@dataclass(frozen=True)
class Conditions:
    bill_rate: float  # 13-week Treasury bills, as a share (0.04 = 4% a year)
    index_move: float  # S&P 500 now / on the day the deal was signed
    credit_gap: float  # Baa corporate yield minus the 10-year Treasury's, in points


@lru_cache(maxsize=8)
def _fred(name: str, until: date) -> Series:
    """One series from the St. Louis Fed. `until` is part of the key so a long-lived process doesn't keep old data."""
    url = "https://fred.stlouisfed.org/graph/fredgraph.csv"
    r = requests.get(url, params={"id": name, "cosd": "2004-01-01"}, timeout=30)
    r.raise_for_status()
    rows = list(csv.reader(io.StringIO(r.text)))[1:]
    return [(date.fromisoformat(d), float(v)) for d, v in rows if v not in ("", ".")]


@lru_cache(maxsize=2)
def _index(until: date) -> Series:
    import yfinance as yf

    bars = yf.Ticker("^GSPC").history(start="2004-01-01", auto_adjust=False)["Close"].dropna()
    return [(t.date(), float(v)) for t, v in bars.items()]


def on_or_before(series: Series, day: date, what: str) -> float:
    """The last value known on that day. Never a later one."""
    i = bisect_right(series, day, key=lambda row: row[0]) - 1
    if i < 0 or day - series[i][0] > timedelta(days=STALE_DAYS):
        raise RuntimeError(f"no {what} for {day}")
    return series[i][1]


def conditions(signed: date, on: date) -> Conditions:
    today = date.today()
    index = _index(today)
    return Conditions(
        bill_rate=on_or_before(_fred("DTB3", today), on, "Treasury bill rate") / 100,
        index_move=on_or_before(index, on, "S&P 500") / on_or_before(index, signed, "S&P 500"),
        credit_gap=on_or_before(_fred("BAA10Y", today), on, "credit gap"),
    )
