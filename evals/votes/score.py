"""Ask the reader the vote question on each filing once, and score it against the key.

python evals/votes/score.py
"""

from __future__ import annotations

import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

from stock_market_model import config, llm, reader

HERE = Path(__file__).parent
FOLDER = config.root() / "data" / "raw" / "votes"


def ask(a: dict[str, Any]) -> dict[str, Any] | None:
    saved = FOLDER / f"{a['id']}.reader.json"  # an answer is never asked for twice
    if not saved.exists():
        text = (FOLDER / f"{a['id']}.txt").read_text(encoding="utf-8")
        try:
            saved.write_text(json.dumps(reader.buyer_vote(text, a["buyer"])), encoding="utf-8")
        except llm.LLMError as e:
            print(a["company"], str(e)[-90:], flush=True)
            return None
    return {"id": a["id"], "company": a["company"], "key": a["buyer_vote"], "reader": json.loads(saved.read_text())}


def main() -> None:
    key = json.loads((HERE / "answers.json").read_text(encoding="utf-8"))
    counted = [a for a in key if a["is_target"] and a["pays_stock"]]
    with ThreadPoolExecutor(2) as pool:
        rows = [r for r in pool.map(ask, counted) if r]
    if len(rows) < len(counted):
        raise SystemExit("some filings got no answer because of an outage: run this again")
    answered = [r for r in rows if r["reader"] is not None]
    right = [r for r in answered if r["reader"] is r["key"]]
    out = {"filings": len(rows), "answered": len(answered), "right": len(right),
           "yes_right": f"{sum(r['key'] for r in right)} of {sum(r['key'] for r in answered)}",
           "no_right": f"{sum(not r['key'] for r in right)} of {sum(not r['key'] for r in answered)}",
           "not_right": [r for r in rows if r not in right], "rows": rows}  # fmt: skip
    (HERE / "results.json").write_text(json.dumps(out, indent=1) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps({k: v for k, v in out.items() if k != "rows"}, indent=1))


if __name__ == "__main__":
    main()
