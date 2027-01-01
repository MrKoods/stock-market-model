"""Were our odds better than the market's?

Brier score = the average squared distance between the odds and what happened. Lower is better. The comparison is
paired: both forecasts are scored on the same deals. A deal counts once however many times it was forecast.
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any

import numpy as np
import pandas as pd


def brier(p: Sequence[float], happened: Sequence[int]) -> float:
    return float(np.mean((np.asarray(p, float) - np.asarray(happened, float)) ** 2))


@dataclass(frozen=True)
class Comparison:
    deals: int
    brier_model: float
    brier_market: float
    edge: float  # market's error minus ours, averaged per deal. Above 0 = we were better
    t: float  # how many standard errors above 0 that is (nan = can't be judged)


def compare(
    p_model: Sequence[float], p_market: Sequence[float], happened: Sequence[int], deal: Sequence[str]
) -> Comparison:
    y = np.asarray(happened, float)
    gain = (np.asarray(p_market, float) - y) ** 2 - (np.asarray(p_model, float) - y) ** 2
    per_deal = pd.Series(gain).groupby(np.asarray(deal)).mean()
    n, edge = len(per_deal), float(per_deal.mean())
    sd = float(per_deal.std(ddof=1)) if n > 1 else 0.0
    # A spread this small is rounding noise, not evidence.
    t = edge / (sd / math.sqrt(n)) if sd > 1e-12 else math.nan
    return Comparison(n, brier(p_model, happened), brier(p_market, happened), edge, t)


def deal_of(forecast: dict[str, Any]) -> str:
    """The company being bought. Forecast ids can't be used: one deal can have several forecasts, some of them carried
    over from the old project."""
    return str(forecast["ticker"]).upper()


def live(forecasts: Sequence[dict[str, Any]]) -> Comparison | None:
    """The score of finished months only, each deal counted once. None until there is one.

    Deals that close are graded within days, while a broken one waits months for a possible better offer. Scoring deals
    as they finish would therefore look too good at first. So a deal counts only once every deal forecast
    in the same month is finished.

    Only the first forecast of a deal counts: the odds were fitted on deals at that moment. Later updates are in the
    record but stay out of this score.
    """
    forecasts = [f for f in forecasts if not f.get("update")]
    unfinished = {month_of(f) for f in forecasts if f["status"] == "open"}
    done = [f for f in forecasts if f["status"] == "graded" and month_of(f) not in unfinished]
    if not done:
        return None
    return compare(
        [float(f["p_model"]) for f in done], [float(f["p_market"]) for f in done],
        [int(f["outcome"]) for f in done], [deal_of(f) for f in done],
    )  # fmt: skip


def month_of(forecast: dict[str, Any]) -> str:
    return str(forecast["made_utc"])[:7]


def progress(forecasts: Sequence[dict[str, Any]]) -> list[dict[str, Any]]:
    """How far each month's forecasts are, so nobody mistakes early grades for a result."""
    out = []
    forecasts = [f for f in forecasts if not f.get("update")]
    for month in sorted({month_of(f) for f in forecasts}):
        states = [f["status"] for f in forecasts if month_of(f) == month]
        out.append({"month": month, **{s: states.count(s) for s in ("open", "graded", "void")}})
    return out


def calibration(p: Sequence[float], happened: Sequence[int], bins: int = 10) -> list[dict[str, float]]:
    """When we said 90%, did it happen about 90% of the time?"""
    said, was = np.asarray(p, float), np.asarray(happened, float)
    which = np.minimum((said * bins).astype(int), bins - 1)
    return [
        {"from": b / bins, "n": int((which == b).sum()), "said": round(float(said[which == b].mean()), 4),
         "happened": round(float(was[which == b].mean()), 4)}
        for b in range(bins) if (which == b).any()
    ]  # fmt: skip
