"""Step 1: which past mergers closed and which broke? Uses only the companies' own later SEC filings.

    python research/past_deals/outcomes.py

Writes data/raw/past/candidates.json: every merger proxy 2005-2026 with a first sorting by filing codes. The codes are
only a filter (item 1.02 is also used for repaid loans), so every possible break is read in step 2.
"""

from __future__ import annotations

import json
import sys
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta
from pathlib import Path
from typing import Any

from stock_market_model import config, sec

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "evals" / "real"))
import draw  # noqa: E402

OUT = config.root() / "data" / "raw" / "past"
WINDOW = timedelta(days=600)
GONE = ("15-12B", "15-12G", "15-15D", "25", "25-NSE")


def history(cik: str, since: str) -> tuple[str, list[list[str]]]:
    """[form, day, items, accession, document] for everything filed from `since` on."""
    r = sec.get(f"https://data.sec.gov/submissions/CIK{int(cik):010d}.json")
    if r is None:
        return "", []
    j = r.json()
    parts = [j["filings"]["recent"]]
    for old in j["filings"]["files"]:
        if old["filingTo"] >= since:
            more = sec.get("https://data.sec.gov/submissions/" + old["name"])
            if more is not None:
                parts.append(more.json())
    names = ("form", "filingDate", "items", "accessionNumber", "primaryDocument")
    rows = [list(row) for p in parts for row in zip(*(p[n] for n in names), strict=True)]
    return str(j.get("sic") or ""), rows


def sort_one(row: list[str]) -> dict[str, Any]:
    name, cik, day, path = row
    sic, rows = history(cik, day)
    start = date.fromisoformat(day)
    after = sorted((r for r in rows if r[1] >= day), key=lambda r: r[1])
    window = [r for r in after if date.fromisoformat(r[1]) - start <= WINDOW]
    ended = [r for r in window if r[0].startswith("8-K") and "1.02" in r[2]]
    done = [r for r in window if r[0].startswith("8-K") and ("2.01" in r[2] or "5.01" in r[2])]
    gone = [r for r in window if r[0] in GONE]
    reports = [r for r in after if r[0] in ("10-K", "10-Q") and (date.fromisoformat(r[1]) - start).days > 400]
    if gone and not reports:
        status = "closed?"
    elif reports and ended:
        status = "broken?"
    elif reports:
        status = "still filing"
    else:
        status = "unclear"
    return {"company": name, "cik": int(cik), "filed": day, "path": path, "sic": sic, "status": status,
            "ended": ended[:6], "done": done[:4], "gone": gone[:2]}  # fmt: skip


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    first: dict[tuple[str, str], list[str]] = {}
    for r in sorted(draw.index(), key=lambda r: r[2]):
        first.setdefault((r[1], r[2][:4]), r)  # a company's first merger proxy of the year
    with ThreadPoolExecutor(6) as pool:
        out = list(pool.map(sort_one, first.values()))
    (OUT / "candidates.json").write_text(json.dumps(out), encoding="utf-8")
    print(len(out), Counter((o["sic"] == draw.BLANK_CHECK, o["status"]) for o in out))


if __name__ == "__main__":
    main()
