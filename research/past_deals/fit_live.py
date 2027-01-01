"""Step 5: fit the odds used for live paper forecasts, on the training years only. The test years are never touched.

    python research/past_deals/fit_live.py

How they do year by year inside the training years is in compare.py. That is a hint, not a result.
"""

from __future__ import annotations

import json
from typing import Any

import numpy as np
import read_deals
from run_test import FIRST_TEST_DAY, usable

from stock_market_model import odds


def training() -> tuple[Any, Any, Any]:
    rows, happened, counts = [], [], []
    for d in read_deals.chosen():
        if d["filed"] < FIRST_TEST_DAY and (row := usable(d)[0]) is not None:
            rows.append(row)
            happened.append(int(d["outcome"] != "ended"))
            counts.append(d["stands_for"])
    return np.array(rows), np.array(happened), np.array(counts)


def main() -> None:
    x, y, w = training()
    market, ours = odds.corrected_market(x, y, w), odds.choose_and_fit(x, y, w)
    odds.store("past-deals-2005-2016", market, ours)
    print(json.dumps({
        "deals": len(y), "broken": int((y == 0).sum()), "penalty": ours.penalty,
        "weights": dict(zip(("constant", *odds.FACTS), ours.weights.round(3).tolist(), strict=True)),
        "market_when_raw_is": {str(p): round(float(market.predict([[float(odds.logit(p))]])[0]), 3)
                               for p in (0.5, 0.7, 0.9, 0.99)},
    }, indent=1))  # fmt: skip


if __name__ == "__main__":
    main()
