"""Build the public demo page from the saved example, the test result and the record.

python site/build.py          writes site/out/index.html
"""

from __future__ import annotations

import json
from collections import Counter
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from stock_market_model import cli, ledger, scoring

HERE = Path(__file__).parent
ROOT = HERE.parent


def straight(text: str) -> str:
    return text.replace("\u2019", "'").replace("\u2018", "'").replace("\u201c", '"').replace("\u201d", '"')


def data() -> dict[str, Any]:
    sample = json.loads((ROOT / "data" / "sample" / "atleos.json").read_text(encoding="utf-8"))
    market = cli.demo()["market"]
    text, terms, quotes = straight(sample["text"]), sample["reading_b"], sample["reading_b"]["quotes"]
    facts = [
        {"name": "Cash for each share", "value": f"${terms['cash_per_share']:.2f}", "quote": quotes["cash_per_share"]},
        {"name": "Brink's shares for each share", "value": str(terms["stock_ratio"]), "quote": quotes["stock_ratio"]},
        {"name": "Price before the deal", "value": f"${market['before']:.2f}", "quote": quotes["before"]},
        {"name": "Deadline", "value": "Feb 26, 2027", "quote": quotes["outside_date"]},
    ]
    for f in facts:
        if straight(f["quote"]) not in text:
            raise SystemExit(f"quote not in the text: {f['quote']}")
    record = ledger.forecasts()
    if not record or ledger.verify():
        raise SystemExit("the record is missing or damaged")
    states, rows = Counter(f["status"] for f in record), []
    for f in sorted(record, key=lambda f: f["made_utc"], reverse=True):
        state = f["status"]
        if state == "graded":
            state = "holders got the deal or better" if f["outcome"] else "it broke"
        elif state == "void":
            state = "voided"
        rows.append(
            [f["ticker"], f"{float(f['p_model']):.0%}", f"{float(f['p_market']):.0%}", f["made_utc"][:10], state]
        )
    return {
        "market": market, "source": sample["source"], "text": text, "facts": facts, "rows": rows,
        "counts": {"total": len(record), "deals": len({scoring.deal_of(f) for f in record}), "open": states["open"],
                   "graded": states["graded"], "void": states["void"]},
        "built": datetime.now(UTC).strftime("%Y-%m-%d"),
    }  # fmt: skip


def main() -> None:
    page = (HERE / "template.html").read_text(encoding="utf-8")
    # "<" is escaped so nothing in a filing can end the script block.
    page = page.replace("<!--DATA-->", json.dumps(data()).replace("<", "\\u003c"))
    page = page.replace("<!--RESULTS-->", (HERE / "results.html").read_text(encoding="utf-8"))
    (HERE / "out").mkdir(exist_ok=True)
    (HERE / "out" / "index.html").write_text(page, encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()
