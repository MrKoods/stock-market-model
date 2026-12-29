"""Is a deal worth a paper trade? A suggestion only: the owner says yes or no, and no order is ever sent.

A trade is suggested when the expected profit after costs beats leaving the money in Treasury bills until the deadline,
and our odds are clearly better than the market's. Cash deals only: a stock deal also needs a bet
against the buyer's shares.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

COST = 0.0015  # buying near the close, plus selling if the deal breaks
MIN_EDGE = 0.02  # a smaller gap between our odds and the market's is noise
SIZE = 0.02  # of the paper account, for every trade


@dataclass(frozen=True)
class Idea:
    expected: float  # profit after costs, as a share of the price
    hurdle: float  # Treasury bills over the same time
    if_it_closes: float
    if_it_breaks: float
    suggested: bool
    why: str


def weigh(
    kind: str, price: float, offer: float, before: float, p_ours: float, p_market: float, today: date, deadline: date,
    bill_rate: float,
) -> Idea:  # fmt: skip
    years = max((deadline - today).days, 1) / 365
    up, down = offer / price - 1 - COST, before / price - 1 - COST
    expected, hurdle = p_ours * up + (1 - p_ours) * down, bill_rate * years
    if kind != "cash":
        why = "not a cash deal"
    elif p_ours < p_market + MIN_EDGE:
        why = "our odds are not clearly better than the market's"
    elif expected <= hurdle:
        why = "expected profit doesn't beat Treasury bills"
    else:
        why = ""
    return Idea(round(expected, 4), round(hurdle, 4), round(up, 4), round(down, 4), not why, why)
