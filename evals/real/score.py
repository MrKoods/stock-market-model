"""Read the 70 real filings and score the reader against the answer key.

    python evals/real/score.py [reader-v5]     real model calls the first time; saved answers after that

The scoring rules were committed before the reader saw any of these filings:
  - Offer (cash and stock ratio), deadline and the printed current price must match within 0.5% or exactly.
  - The pre-deal price must match within 1%, because it may be worked out from a rounded premium.
  - A filing whose filer isn't being bought must not be verified.
  - A fact the key leaves empty isn't scored, but giving one anyway is counted as "unsupported".
  - The number that matters most: of the filings marked verified, how many have a wrong fact?
"""

from __future__ import annotations

import csv
import json
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

from stock_market_model import config, reader
from stock_market_model.pricing import before_price, number

HERE = Path(__file__).parent
FACTS = ("kind", "cash", "ratio", "deadline", "before", "recent")


def key_facts(answer: dict[str, Any]) -> dict[str, Any]:
    """The answer key's facts in the shape they are compared in."""
    plain = {k: v["value"] for k, v in answer.items() if isinstance(v, dict)}
    return facts(plain, number(plain.get("recent_price")))


def facts(terms: dict[str, Any], recent: float | None) -> dict[str, Any]:
    return {"kind": terms.get("consideration"), "cash": number(terms.get("cash_per_share")),
            "ratio": number(terms.get("stock_ratio")), "deadline": terms.get("outside_date"),
            "before": before_price(terms), "recent": recent}  # fmt: skip


def judge(fact: str, got: Any, want: Any) -> str:
    """right | wrong | missing (the key has it, the reader doesn't) | unsupported | - (neither has it)"""
    if want is None:
        return "-" if got is None else "unsupported"
    if got is None:
        return "missing"
    if fact in ("kind", "deadline"):
        return "right" if str(got) == str(want) else "wrong"
    slack = 0.01 if fact == "before" else 0.005
    return "right" if abs(got - want) <= slack * max(abs(want), abs(got)) else "wrong"


def read_all(rows: list[dict[str, str]], version: str) -> dict[str, dict[str, Any]]:
    folder = config.root() / "data" / "raw" / "real"
    out = folder / version
    out.mkdir(exist_ok=True)

    def one(row: dict[str, str]) -> tuple[str, dict[str, Any]]:
        saved = out / f"{row['id']}.json"
        if not saved.exists():
            if version != reader.VERSION:
                raise SystemExit(f"no saved {version} reading for {row['id']}, and that version is gone")
            text = (folder / f"{row['id']}.txt").read_text(encoding="utf-8")
            result = reader.read(row["company"], "DEFM14A", text)
            saved.write_text(json.dumps(result, indent=1), encoding="utf-8")
        reading: dict[str, Any] = json.loads(saved.read_text(encoding="utf-8"))
        return row["id"], reading

    with ThreadPoolExecutor(8) as pool:
        return dict(pool.map(one, rows))


def score(readings: dict[str, dict[str, Any]], key: dict[str, dict[str, Any]], version: str) -> dict[str, Any]:
    rows = []
    for fid, answer in key.items():
        r = readings[fid]
        target = answer["is_target"]["value"] is True
        got = facts(r["terms"], (r["snapshot"] or {}).get("price"))
        want = key_facts(answer)
        marks = {f: judge(f, got[f], want[f]) for f in FACTS} if target else {}
        verified = r["status"] == "verified"
        rows.append({"id": fid, "company": answer["company"], "target": target, "status": r["status"], "marks": marks,
                     "wrong_but_verified": verified and (not target or "wrong" in marks.values()),
                     "got": got, "want": want, "problems": r["problems"]})  # fmt: skip
    checked = [r for r in rows if r["target"] and r["status"] == "verified"]
    per_fact = {}
    for f in FACTS:
        marks_ = [r["marks"][f] for r in checked]
        per_fact[f] = {m: marks_.count(m) for m in ("right", "wrong", "missing", "unsupported")}
    return {
        "reader": version, "filings": len(rows), "targets": sum(r["target"] for r in rows),
        "verified": sum(r["status"] == "verified" for r in rows), "verified_targets": len(checked),
        "wrong_but_verified": [r["company"] for r in rows if r["wrong_but_verified"]],
        "verified_with_an_unsupported_fact": [
            r["company"] for r in rows if r["status"] == "verified" and "unsupported" in r["marks"].values()
        ],
        "facts_in_verified_targets": per_fact, "rows": rows,
    }  # fmt: skip


def main() -> int:
    rows = list(csv.DictReader(open(HERE / "filings.csv", encoding="utf-8")))
    key = json.loads((HERE / "answers.json").read_text(encoding="utf-8"))
    version = sys.argv[1] if len(sys.argv) > 1 else reader.VERSION
    result = score(read_all(rows, version), key, version)
    (HERE / f"results-{version}.json").write_text(json.dumps(result, indent=1) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps({k: v for k, v in result.items() if k != "rows"}, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
