"""Step 3b: for every usable deal paid in stock, did the buyer's own shareholders have to vote?

    python research/past_deals/read_votes.py

The first reader never asked. Only the filing is read, never the outcome.
Answers are saved, so a stopped run carries on.
"""

from __future__ import annotations

import json
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from typing import Any

import outcomes
import read_deals

from stock_market_model import llm, reader, sec

FILE = outcomes.OUT / "buyer_votes.json"


def saved() -> dict[str, bool | None]:
    return json.loads(FILE.read_text(encoding="utf-8")) if FILE.exists() else {}


def key(d: dict[str, Any]) -> str:
    return f"{d['cik']}-{d['filed']}"


def ask(d: dict[str, Any]) -> tuple[str, Any]:
    file = outcomes.OUT / reader.VERSION / f"{key(d)}.json"
    r = json.loads(file.read_text(encoding="utf-8")) if file.exists() else {}
    if r.get("status") != "verified" or not r["snapshot"] or r["terms"].get("consideration") == "cash":
        return key(d), "skip"
    try:
        page = sec.get("https://www.sec.gov/Archives/" + d["path"])
        if page is None:
            return key(d), "error"
        text = outcomes.draw.main_document(page.content.decode("utf-8", "replace"))
        return key(d), reader.buyer_vote(text, str(r["terms"].get("acquirer_name")))
    except (llm.LLMError, RuntimeError) as e:
        print(d["company"], repr(e)[:150], flush=True)
        return key(d), "error"


def main() -> None:
    have = saved()
    with ThreadPoolExecutor(6) as pool:
        for k, answer in pool.map(ask, [d for d in read_deals.chosen() if key(d) not in have]):
            if answer not in ("skip", "error"):
                have[k] = answer
                FILE.write_text(json.dumps(have, indent=1), encoding="utf-8")
    print(len(have), Counter(str(v) for v in have.values()))


if __name__ == "__main__":
    main()
