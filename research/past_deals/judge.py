"""The verdict, exactly as RULES.md says. No files, no network: just the arithmetic, so it can be tested."""

from __future__ import annotations

from typing import Any

import numpy as np

from stock_market_model import odds

MIN_BROKEN = 30
SMALLEST_USEFUL = 0.05  # of the corrected market's error
DRAWS = 10_000


def verdict(train: dict[str, Any], test: dict[str, Any], seed: int = 0) -> dict[str, Any]:
    """Each side has `rows`, `happened` and `counts`. The test side is not scored if it holds too few broken deals."""
    broken = int(np.sum(np.asarray(test["happened"]) == 0))
    base = {"train_deals": len(train["happened"]), "test_deals": len(test["happened"]), "test_broken": broken}
    if broken < MIN_BROKEN:
        return {**base, "verdict": "not enough data", "opened": False}
    market = odds.corrected_market(train["rows"], train["happened"], train["counts"])
    ours = odds.choose_and_fit(train["rows"], train["happened"], train["counts"])
    x, y, w = (np.asarray(test[k], float) for k in ("rows", "happened", "counts"))
    p_market, p_ours = market.predict(x[:, :1]), ours.predict(x)
    e_market, e_ours = (p_market - y) ** 2, (p_ours - y) ** 2
    gain, brier = e_market - e_ours, float(np.average(e_market, weights=w))
    # Broken and other deals were sampled separately, so they are resampled separately.
    rng, groups = np.random.default_rng(seed), [np.flatnonzero(y == v) for v in (0, 1)]
    draws = np.empty(DRAWS)
    for i in range(DRAWS):
        pick = np.concatenate([rng.choice(g, len(g)) for g in groups])
        draws[i] = np.average(gain[pick], weights=w[pick])
    low, high = (float(q) for q in np.quantile(draws, [0.025, 0.975]))
    if low > 0:
        word = "pass"
    elif high < SMALLEST_USEFUL * brier:
        word = "fail"
    else:
        word = "not enough data"
    return {**base, "verdict": word, "opened": True, "brier_market": brier,
            "brier_ours": float(np.average(e_ours, weights=w)), "gain": float(np.average(gain, weights=w)),
            "range": [low, high], "gain_share": float(np.average(gain, weights=w)) / brier,
            "penalty": ours.penalty,
            "weights": dict(zip(("constant", *odds.FACTS), ours.weights.tolist(), strict=True)),
            "p_market": p_market.tolist(), "p_ours": p_ours.tolist()}  # fmt: skip
