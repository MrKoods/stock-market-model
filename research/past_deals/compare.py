"""Step 5a: do the 2027 changes help? Training years only, year by year, as RULES.md (2027-01-01) says.

    python research/past_deals/compare.py

Each year from 2009 to 2016 is predicted by a fit on the years before it, so nothing later leaks in.
"""

from __future__ import annotations

import json
from typing import Any

import numpy as np
import read_deals
from run_test import FIRST_TEST_DAY, parts

from stock_market_model import odds

OLD = ("market", "years_to_deadline", "all_cash", "financing_condition", "foreign_review", "buyer_vote", "premium")
NEW = (
    "market",
    "years_to_deadline",
    "financing_condition",
    "foreign_review",
    "buyer_vote",
    "above_offer",
    "credit_gap",
)
FORMULAS = {
    "old formula": (False, False), "interest": (True, False), "break price": (False, True), "both": (True, True),
}  # fmt: skip
FIRST_YEAR = 2009


def load() -> tuple[list[Any], Any, Any, Any]:
    got, y, w, year = [], [], [], []
    for d in read_deals.chosen():
        if d["filed"] < FIRST_TEST_DAY and (p := parts(d)[0]) is not None:
            got.append(p)
            y.append(int(d["outcome"] != "ended"))
            w.append(d["stands_for"])
            year.append(int(d["filed"][:4]))
    return got, np.array(y), np.array(w), np.array(year)


def by_year(x: Any, y: Any, w: Any, year: Any, fit: Any) -> Any:
    """Odds for each deal from a fit on earlier years only. Years before FIRST_YEAR stay empty."""
    p = np.full(len(y), np.nan)
    for t in range(FIRST_YEAR, int(year.max()) + 1):
        before, now = year < t, year == t
        if now.any():
            p[now] = fit(x[before], y[before], w[before])(x[now])
    return p


def flat(x: Any, y: Any, w: Any) -> Any:
    return lambda new: np.full(len(new), np.average(y, weights=w))


def market_only(x: Any, y: Any, w: Any) -> Any:
    m = odds.corrected_market(x, y, w)
    return lambda new: m.predict(new[:, :1])


def ours(x: Any, y: Any, w: Any) -> Any:
    return odds.choose_and_fit(x, y, w).predict


def main() -> None:
    got, y, w, year = load()
    scored = year >= FIRST_YEAR
    rng = np.random.default_rng(0)
    groups = [np.flatnonzero(scored & (y == v)) for v in (0, 1)]
    draws = [np.concatenate([rng.choice(g, len(g)) for g in groups]) for _ in range(5_000)]

    def error(p: Any) -> Any:
        return np.where(scored, (np.where(scored, p, 0.5) - y) ** 2, 0.0)

    def report(p: Any, against: Any) -> dict[str, Any]:
        gain = against - error(p)
        low, high = np.quantile([np.average(gain[i], weights=w[i]) for i in draws], [0.025, 0.975])
        return {"error": round(float(np.average(error(p)[scored], weights=w[scored])), 5),
                "gain": round(float(np.average(gain[scored], weights=w[scored])), 5),
                "range": [round(float(low), 5), round(float(high), 5)]}  # fmt: skip

    facts = [odds.every_fact(*p) for p in got]
    first = {
        n: np.array([[float(odds.logit(odds.raw_odds(*p, *switch)))] for p in got]) for n, switch in FORMULAS.items()
    }
    market = {n: by_year(x, y, w, year, market_only) for n, x in first.items()}
    base = error(market["old formula"])
    out: dict[str, Any] = {"deals": int(scored.sum()), "broken": int((scored & (y == 0)).sum())}
    out["flat guess"] = report(by_year(first["old formula"], y, w, year, flat), base)
    out["market"] = {n: report(p, base) for n, p in market.items()}
    best = min(market, key=lambda n: (out["market"][n]["error"], n != "old formula"))
    out["formula kept"] = best
    lists = {}
    for name, names in (("old facts", OLD), ("new facts", NEW)):
        x = np.column_stack([first[best][:, 0], *(np.array([f[n] for f in facts]) for n in names[1:])])
        lists[name] = report(by_year(x, y, w, year, ours), error(market[best]))
    out["ours"] = lists
    out["facts kept"] = min(lists, key=lambda n: (lists[n]["error"], n != "old facts"))
    # The second change of 2027-01-01: two more facts on top of the list kept above.
    extra = {"listed_buyer": [float(bool(p[0].get("acquirer_ticker"))) for p in got],
             "fee_ratio": [p[0]["fee_ratio"] for p in got]}  # fmt: skip
    base_x = np.column_stack([first[best][:, 0], *(np.array([f[n] for f in facts]) for n in NEW[1:])])
    base_p = error(by_year(base_x, y, w, year, ours))
    tried = {}
    for name, names in (("as kept", ()), ("+ listed buyer", ("listed_buyer",)), ("+ buyer's fee", ("fee_ratio",)),
                        ("+ both", ("listed_buyer", "fee_ratio"))):  # fmt: skip
        x = np.column_stack([base_x, *(np.array(extra[n]) for n in names)])
        tried[name] = report(by_year(x, y, w, year, ours), base_p)
    out["more facts"] = tried
    out["more facts kept"] = min(tried, key=lambda n: (tried[n]["error"], list(tried).index(n)))
    out["deals with"] = {n: int(np.count_nonzero(v)) for n, v in extra.items()}
    moves = np.array([p[4].index_move for p in got])
    out["index moved over 5%"] = int((np.abs(moves - 1) > 0.05).sum())
    out["buyer's vote"] = int(sum(f["buyer_vote"] for f in facts))
    out["above the offer"] = int(sum(f["above_offer"] for f in facts))
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
