"""Test the AI readers on filings with known answers.

    python evals/run.py          real model calls; writes evals/results.json

Two questions. How often is each model right? And when a reading is wrong, does the cross-check catch it?
The number that matters most is `wrong_but_verified`: both models agreeing on a wrong fact.
"""

from __future__ import annotations

import json
import sys
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from pathlib import Path
from typing import Any

from cases import CASES

from stock_market_model import config, llm, reader
from stock_market_model.pricing import number


def right(got: Any, want: Any) -> bool:
    if isinstance(want, bool) or want is None or isinstance(want, str):
        return str(got).strip().lower() == str(want).strip().lower()
    return abs((number(got) or 0) - want) <= 0.005 * max(1.0, abs(want))


def wrong_fields(reading: dict[str, Any], truth: dict[str, Any]) -> list[str]:
    return [k for k, want in truth.items() if not right(reading.get(k), want)]


def one(case: dict[str, Any], runner: llm.Runner | None = None) -> dict[str, Any]:
    r = reader.read(case["filer"], "PREM14A", case["text"], runner=runner)
    wrong = {config.MODELS[t]: wrong_fields(a, case["truth"]) for t, a in r["answers"].items()}
    must_dispute = case.get("must_dispute") or not case["truth"]["is_target"]
    accepted_wrong = r["status"] == "verified" and bool(wrong_fields(r["terms"], case["truth"]) or must_dispute)
    return {"case": case["name"], "status": r["status"], "wrong": wrong, "problems": r["problems"],
            "wrong_but_verified": accepted_wrong,
            "false_alarm": r["status"] == "disputed" and not any(wrong.values()) and not must_dispute}  # fmt: skip


def run(runner: llm.Runner | None = None) -> dict[str, Any]:
    if runner:
        rows = [one(c, runner) for c in CASES]
    else:
        with ThreadPoolExecutor(3) as pool:
            rows = list(pool.map(one, CASES))
    models = [config.MODELS["read"], config.MODELS["check"]]
    return {
        "date": str(date.today()), "reader": reader.VERSION, "cases": len(rows),
        "fully_right": {m: sum(not r["wrong"][m] for r in rows) for m in models},
        "wrong_but_verified": [r["case"] for r in rows if r["wrong_but_verified"]],
        "false_alarms": [r["case"] for r in rows if r["false_alarm"]],
        "rows": rows,
    }  # fmt: skip


if __name__ == "__main__":
    out = run()
    path = Path(__file__).with_name("results.json")
    path.write_text(json.dumps(out, indent=1) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps({k: v for k, v in out.items() if k != "rows"}, indent=1))
    sys.exit(1 if out["wrong_but_verified"] else 0)
