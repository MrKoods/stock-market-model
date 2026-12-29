"""Step 4: work out the odds and give the verdict.

python research/past_deals/run_test.py            counts only: how many deals are usable, nothing scored
python research/past_deals/run_test.py --open     the one look at the test years
"""

from __future__ import annotations

import json
import sys
from collections import Counter
from datetime import date
from typing import Any

import judge
import outcomes
import read_deals

from stock_market_model import odds, reader
from stock_market_model.pricing import Refused

FIRST_TEST_DAY = "2017-01-01"
RESULT = outcomes.Path(__file__).with_name("result.json")


def usable(d: dict[str, Any]) -> tuple[list[float] | None, str]:
    """The deal's facts, or why it drops out."""
    saved = outcomes.OUT / reader.VERSION / f"{d['cik']}-{d['filed']}.json"
    if not saved.exists():
        return None, "not read"
    r = json.loads(saved.read_text(encoding="utf-8"))
    if r["terms"].get("is_target") is False or r["check"].get("is_target") is False:
        return None, "the filer isn't being bought"
    if r["status"] != "verified":
        return None, "disputed"
    if not r["snapshot"]:
        return None, "no current price in the filing"
    snap = r["snapshot"]
    try:
        on = date.fromisoformat(snap["date"])
        filed = date.fromisoformat(d["filed"])
        if not 0 <= (filed - on).days <= 60:
            return None, "the current price isn't recent"
        return odds.facts(r["terms"], snap["price"], snap["buyer_price"], on), "usable"
    except (Refused, ValueError) as e:
        return None, f"no odds: {str(e).split(':')[0][:60]}"


def main() -> None:
    sides: dict[str, dict[str, list[Any]]] = {s: {"rows": [], "happened": [], "counts": []} for s in ("train", "test")}
    why: Counter[tuple[str, str]] = Counter()
    for d in read_deals.chosen():
        row, reason = usable(d)
        kind = "broken" if d["outcome"] == "ended" else "not broken"
        why[(kind, reason)] += 1
        if row is None:
            continue
        side = sides["test" if d["filed"] >= FIRST_TEST_DAY else "train"]
        side["rows"].append(row)
        side["happened"].append(int(d["outcome"] != "ended"))
        side["counts"].append(d["stands_for"])
    for (kind, reason), n in sorted(why.items()):
        print(f"{kind:11} {n:4}  {reason}")
    for name, s in sides.items():
        print(name, "deals", len(s["happened"]), "broken", s["happened"].count(0))
    if "--open" not in sys.argv:
        return
    if RESULT.exists():
        raise SystemExit("the test years were already scored once: see result.json")
    result = judge.verdict(sides["train"], sides["test"])
    result["dropped"] = {f"{k}: {r}": n for (k, r), n in sorted(why.items())}
    RESULT.write_text(json.dumps(result, indent=1) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps({k: v for k, v in result.items() if k not in ("p_market", "p_ours")}, indent=1))


if __name__ == "__main__":
    main()
