"""One line per AI call (state/traces.jsonl, not uploaded): cost, speed, success."""

from __future__ import annotations

import json
import threading
from datetime import UTC, datetime
from typing import Any

import numpy as np

from . import config

_LOCK = threading.Lock()


def record(**fields: Any) -> None:
    row = {"ts": datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"), **fields}
    path = config.traces_file()
    with _LOCK:
        path.parent.mkdir(parents=True, exist_ok=True)
        with open(path, "a", encoding="utf-8") as f:
            f.write(json.dumps(row, default=str) + "\n")


def load() -> list[dict[str, Any]]:
    path = config.traces_file()
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def summary(rows: list[dict[str, Any]] | None = None) -> dict[str, Any]:
    """Calls, success rate, speed and dollars for each job and model. Demo runs replay saved answers: not counted."""
    rows = [r for r in load() if r["live"]] if rows is None else rows
    out: dict[str, Any] = {}
    for key in sorted({(r["task"], r["model"]) for r in rows}):
        group = [r for r in rows if (r["task"], r["model"]) == key]
        seconds = [float(r.get("seconds") or 0) for r in group]
        out["/".join(key)] = {
            "calls": len(group),
            "ok_rate": round(sum(r["status"] == "ok" for r in group) / len(group), 3),
            "p50_seconds": round(float(np.percentile(seconds, 50)), 1),
            "p95_seconds": round(float(np.percentile(seconds, 95)), 1),
            "cost_usd": round(sum(float(r.get("cost_usd") or 0) for r in group), 4),
        }
    return out
