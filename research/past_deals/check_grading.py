"""Does the live grading code agree with what really happened? Tried on past deals whose outcome is known with a quote.

python research/past_deals/check_grading.py
"""

from __future__ import annotations

import json
import random
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta
from typing import Any

import outcomes as steps

from stock_market_model import outcomes, sec

EACH = 150


def grade(d: dict[str, Any]) -> tuple[str, str, str]:
    _, rows = steps.history(str(d["cik"]), d["filed"])
    base = f"https://www.sec.gov/Archives/edgar/data/{d['cik']}"
    filings = [
        sec.Filing("", d["cik"], r[0], date.fromisoformat(r[1]), r[2], f"{base}/{r[3].replace('-', '')}/{r[4]}")
        for r in rows
        if r[4]
    ]
    start = date.fromisoformat(d["filed"])
    # "Today" is 500 days later and the deadline is far off, so only a filing can decide, never the calendar.
    today = start + timedelta(days=500)
    filings = sorted((f for f in filings if f.filed <= today), key=lambda f: f.filed)
    got, why = outcomes.outcome(filings, str(d.get("buyer") or ""), start, today, today, sec.text_of)
    return (
        d["outcome"],
        {1: "closed", 0: "broke", None: "left for a person"}[got],
        f"{d['company']} | {d.get('buyer')} | {why}",
    )


def main() -> None:
    folder = steps.OUT / "decided"
    known = [json.loads(p.read_text(encoding="utf-8")) for p in sorted(folder.glob("*.json"))]
    rng, picked = random.Random(1), []
    for kind in ("ended", "completed", "better_deal"):
        group = [d for d in known if d["outcome"] == kind]
        picked += rng.sample(group, min(EACH, len(group)))
    with ThreadPoolExecutor(6) as pool:
        out = list(pool.map(grade, picked))
    for (truth, got), n in sorted(Counter((t, g) for t, g, _ in out).items()):
        print(f"{truth:12} {got:18} {n}")
    for truth, got, why in out:
        if (truth, got) in (("ended", "closed"), ("completed", "broke"), ("better_deal", "closed")):
            print("CHECK", truth, "->", got, "|", why[:300])


if __name__ == "__main__":
    main()
