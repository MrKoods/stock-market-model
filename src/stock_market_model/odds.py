"""Our own odds that a deal closes: a small statistical model on top of the market's odds.

It starts from what the market says and may only adjust it with a few facts known on the filing date. A penalty pulls
every adjustment toward zero, so with little evidence the answer stays close to the market's.
"""

from __future__ import annotations

import json
import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import date
from typing import Any

import numpy as np
import numpy.typing as npt

from . import config
from .pricing import Refused, before_price, offer_value

Array = npt.NDArray[np.float64]
FACTS = ("market", "years_to_deadline", "all_cash", "financing_condition", "foreign_review", "buyer_vote", "premium")
PENALTIES = (0.3, 1.0, 3.0, 10.0, 30.0, 100.0)
_REVIEW = re.compile(r"cfius|committee on foreign|samr|mofcom|china|national security|foreign investment|dcsa", re.I)
_BUYER_VOTE = re.compile(r"buyer|acquir|parent|purchaser", re.I)


def logit(p: Any) -> Array:
    x = np.clip(np.asarray(p, float), 0.01, 0.99)
    return np.log(x / (1 - x))


def raw_odds(terms: Mapping[str, Any], price: float, buyer_price: float | None) -> float:
    """The market's odds held between 1% and 99%. Unlike the live check, odd-looking odds are kept."""
    before = before_price(terms)
    if not before:
        raise Refused("no pre-deal price")
    offer = offer_value(terms, buyer_price)
    if offer - before < 0.05 * offer:
        raise Refused("the offer is too close to the pre-deal price")
    return float(np.clip((price - before) / (offer - before), 0.01, 0.99))


def facts(terms: Mapping[str, Any], price: float, buyer_price: float | None, on: date) -> list[float]:
    """One row of numbers for a deal, in the order of FACTS."""
    before, offer = before_price(terms) or 0.0, offer_value(terms, buyer_price)
    votes, reviews = terms.get("shareholder_votes") or [], terms.get("regulatory_approvals") or []
    days = (date.fromisoformat(str(terms["outside_date"])) - on).days
    return [
        float(logit(raw_odds(terms, price, buyer_price))),
        min(max(days / 365, 0.0), 2.0),
        float(terms.get("consideration") == "cash"),
        float(terms.get("financing_condition") is True),
        float(bool(_REVIEW.search(str(reviews)))),
        float(any(_BUYER_VOTE.search(str(v)) for v in (votes if isinstance(votes, list) else [votes]))),
        float(np.clip(offer / before - 1, 0, 2)),
    ]


@dataclass(frozen=True)
class Model:
    mean: Array
    scale: Array
    weights: Array  # the first is the constant
    penalty: float

    def predict(self, rows: Any) -> Array:
        x = (np.atleast_2d(np.asarray(rows, float)) - self.mean) / self.scale
        z = self.weights[0] + x @ self.weights[1:]
        return np.asarray(1 / (1 + np.exp(-np.clip(z, -30, 30))))


def fit(rows: Any, happened: Any, counts: Any, penalty: float, free: Sequence[int] = (0,)) -> Model:
    """Weighted logistic regression. `counts` = how many deals each row stands for. `free` columns aren't penalised."""
    x, y, w = np.atleast_2d(np.asarray(rows, float)), np.asarray(happened, float), np.asarray(counts, float)
    w = w * len(w) / w.sum()
    mean, scale = np.average(x, axis=0, weights=w), x.std(axis=0)
    scale = np.where(scale > 1e-9, scale, 1.0)
    design = np.column_stack([np.ones(len(x)), (x - mean) / scale])
    pull = np.full(design.shape[1], penalty)
    pull[[0, *(i + 1 for i in free)]] = 0.05  # just enough to keep a perfectly separated fit finite
    beta = np.zeros(design.shape[1])
    for _ in range(100):
        p = 1 / (1 + np.exp(-np.clip(design @ beta, -30, 30)))
        slope = design.T @ (w * (y - p)) - pull * beta
        curve = (design * (w * np.maximum(p * (1 - p), 1e-6))[:, None]).T @ design + np.diag(pull)
        step = np.linalg.solve(curve, slope)
        beta = beta + np.clip(step, -2, 2)
        if np.abs(step).max() < 1e-8:
            break
    return Model(mean, scale, beta, penalty)


def corrected_market(rows: Any, happened: Any, counts: Any) -> Model:
    """The market's odds corrected for simple bias: the first column only."""
    return fit(np.asarray(rows, float)[:, :1], happened, counts, penalty=0.0)


def choose_and_fit(rows: Any, happened: Any, counts: Any, folds: int = 5, seed: int = 0) -> Model:
    """Pick the penalty by cross-validation inside the training deals, then fit on all of them."""
    x, y, w = np.asarray(rows, float), np.asarray(happened, float), np.asarray(counts, float)
    # Spread the rare broken deals evenly over the folds.
    fold, rng = np.zeros(len(y), int), np.random.default_rng(seed)
    for value in (0, 1):
        where = rng.permutation(np.flatnonzero(y == value))
        fold[where] = np.arange(len(where)) % folds
    errors = []
    for penalty in PENALTIES:
        p = np.zeros(len(y))
        for k in range(folds):
            inside = fold != k
            p[~inside] = fit(x[inside], y[inside], w[inside], penalty).predict(x[~inside])
        errors.append(np.average((p - y) ** 2, weights=w))
    return fit(x, y, w, PENALTIES[int(np.argmin(errors))])


def _model_file() -> Any:
    return config.root() / "data" / "odds_model.json"


def store(name: str, market: Model, ours: Model) -> None:
    def plain(m: Model) -> dict[str, Any]:
        return {"mean": m.mean.tolist(), "scale": m.scale.tolist(), "weights": m.weights.tolist(), "penalty": m.penalty}

    body = {"name": name, "facts": FACTS, "market": plain(market), "ours": plain(ours)}
    _model_file().write_text(json.dumps(body, indent=1) + "\n", encoding="utf-8", newline="\n")


def load() -> dict[str, Any] | None:
    """The fitted odds, or None while there are none. Without them no forecast is made."""
    path = _model_file()
    if not path.exists():
        return None
    d = json.loads(path.read_text(encoding="utf-8"))
    if tuple(d["facts"]) != FACTS:
        raise RuntimeError("the saved odds model was fitted on different facts")

    def model(m: dict[str, Any]) -> Model:
        return Model(np.array(m["mean"]), np.array(m["scale"]), np.array(m["weights"]), m["penalty"])

    return {"name": d["name"], "market": model(d["market"]), "ours": model(d["ours"])}
