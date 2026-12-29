"""Step 3: read the proxies of every broken deal and of a random sample of the rest.

    python research/past_deals/read_deals.py

The reader is the live one. It sees only the proxy, never the outcome. Readings are saved, so a stopped run carries on.
"""

from __future__ import annotations

import json
import random
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from typing import Any

import outcomes

from stock_market_model import llm, reader, sec

LAST_DAY = "2025-09-30"
SAMPLE, SEED = 600, 20261230


def chosen() -> list[dict[str, Any]]:
    """The deals to read, each with the number of deals it stands for."""
    deals = json.loads((outcomes.OUT / "outcomes.json").read_text(encoding="utf-8"))
    deals = sorted((d for d in deals if d["filed"] <= LAST_DAY), key=lambda d: (d["filed"], d["cik"]))
    broken = [d for d in deals if d["outcome"] == "ended"]
    rest = [d for d in deals if d["outcome"] in ("completed", "better_deal")]
    sample = random.Random(SEED).sample(rest, min(SAMPLE, len(rest)))
    return [{**d, "stands_for": 1.0} for d in broken] + [{**d, "stands_for": len(rest) / len(sample)} for d in sample]


def read(d: dict[str, Any]) -> str:
    folder = outcomes.OUT / reader.VERSION
    folder.mkdir(exist_ok=True)
    saved = folder / f"{d['cik']}-{d['filed']}.json"
    if saved.exists():
        return str(json.loads(saved.read_text(encoding="utf-8"))["status"])
    try:
        r = sec.get("https://www.sec.gov/Archives/" + d["path"])
        if r is None:
            return "missing"
        result = reader.read(d["company"], "DEFM14A", outcomes.draw.main_document(r.content.decode("utf-8", "replace")))
    except (llm.LLMError, RuntimeError) as e:
        print(d["company"], repr(e)[:150], flush=True)
        return "error"
    saved.write_text(json.dumps(result, indent=1), encoding="utf-8")
    return str(result["status"])


def main() -> None:
    deals = chosen()
    print(Counter(d["outcome"] for d in deals), flush=True)
    with ThreadPoolExecutor(18) as pool:
        statuses = list(pool.map(read, deals))
    print(Counter((d["outcome"] == "ended", s) for d, s in zip(deals, statuses, strict=True)))


if __name__ == "__main__":
    main()
