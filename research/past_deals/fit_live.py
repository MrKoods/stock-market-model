"""Step 5: fit the odds used for live paper forecasts, on the training years only. The test years are never touched.

    python research/past_deals/fit_live.py

It also reports how our odds did inside the training years, on deals held out of each fit. That is a hint, not a result.
"""

from __future__ import annotations

import json
from typing import Any

import numpy as np
import read_deals
from run_test import FIRST_TEST_DAY, usable

from stock_market_model import odds

ROUNDS, FOLDS = 20, 5


def training() -> tuple[Any, Any, Any]:
    rows, happened, counts = [], [], []
    for d in read_deals.chosen():
        if d["filed"] < FIRST_TEST_DAY and (row := usable(d)[0]) is not None:
            rows.append(row)
            happened.append(int(d["outcome"] != "ended"))
            counts.append(d["stands_for"])
    return np.array(rows), np.array(happened), np.array(counts)


def held_out(x: Any, y: Any, w: Any) -> list[tuple[float, float]]:
    """Average squared error of the market's odds and of ours, once per way of splitting the deals."""
    out = []
    for seed in range(ROUNDS):
        rng, fold = np.random.default_rng(seed), np.zeros(len(y), int)
        for value in (0, 1):
            where = rng.permutation(np.flatnonzero(y == value))
            fold[where] = np.arange(len(where)) % FOLDS
        p_market, p_ours = np.zeros(len(y)), np.zeros(len(y))
        for k in range(FOLDS):
            a, b = fold != k, fold == k
            p_market[b] = odds.corrected_market(x[a], y[a], w[a]).predict(x[b][:, :1])
            p_ours[b] = odds.choose_and_fit(x[a], y[a], w[a]).predict(x[b])
        out.append((float(np.average((p_market - y) ** 2, weights=w)), float(np.average((p_ours - y) ** 2, weights=w))))
    return out


def main() -> None:
    x, y, w = training()
    market, ours = odds.corrected_market(x, y, w), odds.choose_and_fit(x, y, w)
    odds.store("past-deals-2005-2016", market, ours)
    errors = np.array(held_out(x, y, w))
    print(json.dumps({
        "deals": len(y), "broken": int((y == 0).sum()), "penalty": ours.penalty,
        "weights": dict(zip(("constant", *odds.FACTS), ours.weights.round(3).tolist(), strict=True)),
        "market_when_raw_is": {str(p): round(float(market.predict([[float(odds.logit(p))]])[0]), 3)
                               for p in (0.5, 0.7, 0.9, 0.99)},
        "error_market": errors[:, 0].mean(), "error_ours": errors[:, 1].mean(),
        "ours_better_in": f"{int((errors[:, 1] < errors[:, 0]).sum())} of {ROUNDS} splits",
    }, indent=1))  # fmt: skip


if __name__ == "__main__":
    main()
