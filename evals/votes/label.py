# ruff: noqa: E501 (the question is kept exactly as it was asked)
"""Make the answer key for the vote test. The labeler never sees the reader's answers.

python evals/votes/label.py
"""

from __future__ import annotations

import csv
import json
import re
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

from stock_market_model import config, llm

HERE = Path(__file__).parent
FOLDER = config.root() / "data" / "raw" / "votes"
DEEPER = re.compile(
    r"conditions to (?:the )?(?:completion|closing|consummation|merger|obligations|each party)|(?:required|requisite) vote"
    r"|no (?:vote|approval) (?:of|by)|(?:share|stock|unit)holder approval|vote required|special meeting of (?:the )?[A-Z]",
    re.I,
)
QUESTION = """Below are parts of a merger filing by {company}. Answer ONLY a JSON object with exactly these keys:
  "is_target": true if the filer is being bought by another company, else false
  "pays_stock": true if the filer's ordinary shareholders receive shares of the buyer (or of a new parent company) for at least some of their shares
  "buyer": legal name of the company that is buying (the listed parent, not a merger subsidiary), or null
  "buyer_vote": true if the BUYER's own shareholders, or those of its listed parent, must approve the merger or the issue of new shares before the deal can close (also true if they already approved it in writing), else false
  "quote": one continuous passage copied character for character (under 300 characters) that best shows your answer to buyer_vote
  "note": anything unusual, or an empty string
Work out first which company's holders each vote belongs to. A vote by the filer's own holders is not the buyer's.
"""


def squash(text: str) -> str:
    return re.sub(r"[^a-z0-9$%.]", "", text.lower())


def label(row: dict[str, str]) -> dict[str, Any] | None:
    """One answer, saved at once so a stopped run carries on. None if the AI didn't answer."""
    saved = FOLDER / f"{row['id']}.label.json"
    if not saved.exists():
        try:
            saved.write_text(json.dumps(ask(row), indent=1), encoding="utf-8")
        except llm.LLMError as e:
            print(row["company"], str(e)[-90:], flush=True)
            time.sleep(20)
            return None
    found: dict[str, Any] = json.loads(saved.read_text(encoding="utf-8"))
    return found


def ask(row: dict[str, str]) -> dict[str, Any]:
    text = (FOLDER / f"{row['id']}.txt").read_text(encoding="utf-8")
    parts, last = [text[:80_000]], 80_000
    for m in DEEPER.finditer(text, 80_000):
        if m.start() > last and len(parts) < 90:
            parts.append(text[max(last, m.start() - 500) : m.start() + 1_500])
            last = m.start() + 1_500
    prompt = (
        QUESTION.format(company=row["company"]) + llm.UNTRUSTED + "\n\n--- FILING TEXT ---\n" + "\n[...]\n".join(parts)
    )
    got = llm.ask("label", prompt, model="opus")
    quote = squash(str(got.get("quote") or ""))
    return {"id": row["id"], "company": row["company"], **got,
            "quote_found": len(quote) >= 12 and quote in squash(text),
            "says_joint_proxy": bool(re.search(r"joint\s+proxy\s+statement", text, re.I))}  # fmt: skip


def main() -> None:
    with open(HERE / "filings.csv", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    with ThreadPoolExecutor(3) as pool:
        out = [a for a in pool.map(label, rows) if a is not None]
    if len(out) < len(rows):
        raise SystemExit(f"{len(rows) - len(out)} filings are still unlabeled: run this again")
    (HERE / "answers.json").write_text(json.dumps(out, indent=1) + "\n", encoding="utf-8", newline="\n")
    for a in out:
        odd = not a["quote_found"] or a["buyer_vote"] is not a["says_joint_proxy"]
        print("CHECK" if odd else "     ", a["id"], a["company"][:30], "|", a["buyer"], "| target", a["is_target"], "stock",
              a["pays_stock"], "vote", a["buyer_vote"], "joint", a["says_joint_proxy"], "quote", a["quote_found"])  # fmt: skip


if __name__ == "__main__":
    main()
