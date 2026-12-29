"""Step 2: read what happened to every deal that didn't plainly close.

    python research/past_deals/decide.py

A deal plainly closed when the company filed an 8-K for a completed sale or change of control, then stopped filing. An
agreement cancelled in that same 8-K is a repaid loan; one cancelled in any other 8-K has to be read. For everything
else, two models read the opening of the proxy and the relevant parts of the company's later filings. They must agree,
and a quote must be found in those filings. A third model settles disputes. Writes data/raw/past/outcomes.json.
"""

from __future__ import annotations

import json
import re
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from typing import Any

import outcomes

from stock_market_model import llm, reader, sec

ANSWERS = ("completed", "better_deal", "ended", "not_a_sale_of_the_filer", "unknown")
QUESTION = """Below are the opening of a merger proxy filed by {company} on {filed}, then parts of its LATER filings.
Answer with ONE JSON object:
  "is_target": true if the filer itself was being bought or merged into another company in that proxy, else false
  "buyer": name of the buyer
  "outcome": what happened to THAT deal, from the later filings only:
     "completed" (it closed with this buyer, at the same or changed terms),
     "better_deal" (it was dropped because the filer accepted a higher offer from someone else),
     "ended" (terminated, voted down, expired or abandoned, with no better deal replacing it),
     "not_a_sale_of_the_filer" (the filer was the buyer, or it was an asset sale, liquidation or reorganization),
     "unknown" (the later filings don't say)
  "when": date it closed or ended, YYYY-MM-DD, or null
  "quote": ONE continuous passage from the LATER filings, under 250 characters, copied exactly, that shows the outcome.
     null if unknown or not a sale
Use only this text, not your memory of the companies. A cancelled loan or lease is not a cancelled merger.
{untrusted}

--- PROXY OPENING ---
{opening}

--- LATER FILINGS ---
{later}"""
ABOUT = r"merger agreement|the merger|agreement and plan of merger|proposed (?:merger|acquisition|transaction)"


def plainly_closed(c: dict[str, Any]) -> bool:
    completed = {r[3] for r in c["done"]}
    return c["status"] == "closed?" and bool(completed) and all(r[3] in completed for r in c["ended"])


def document(cik: int, row: list[str]) -> str:
    r = sec.get(f"https://www.sec.gov/Archives/edgar/data/{cik}/{row[3].replace('-', '')}/{row[4]}") if row[4] else None
    return sec.to_text(r.content) if r is not None else ""


def windows(text: str, most: int = 4) -> str:
    found: list[tuple[int, int]] = []
    ranked = [m for m in re.finditer(ABOUT, text, re.I)]
    strong = [
        m for m in ranked if re.search(r"terminat|complet|consummat|abandon", text[m.start() : m.end() + 400], re.I)
    ]
    for m in strong or ranked:
        if all(not (a <= m.start() < b) for a, b in found):
            found.append((max(0, m.start() - 300), m.end() + 1200))
        if len(found) == most:
            break
    return "\n[...]\n".join(text[a:b] for a, b in found)


def later_filings(c: dict[str, Any]) -> str:
    _, rows = outcomes.history(str(c["cik"]), c["filed"])
    start = date.fromisoformat(c["filed"])
    rows = sorted((r for r in rows if r[1] > c["filed"]), key=lambda r: r[1])
    days = {id(r): (date.fromisoformat(r[1]) - start).days for r in rows}
    pick = c["ended"][:4] + c["done"][:2]
    for least in (60, 200, 330):  # periodic reports say what became of the deal
        pick += [r for r in rows if r[0] in ("10-K", "10-Q", "10-K405") and least <= days[id(r)] <= 700][:1]
    if not c["ended"]:
        pick += [r for r in rows if r[0].startswith("8-K") and "8.01" in r[2] and days[id(r)] <= 400][:3]
    parts, seen = [], set()
    for r in pick:
        if r[3] in seen:
            continue
        seen.add(r[3])
        if body := windows(document(c["cik"], r)):
            parts.append(f"[{r[0]} filed {r[1]}, items {r[2] or '-'}]\n{body}")
    return "\n\n".join(parts)[:45_000]


def problems(a: Any, b: Any, later: str) -> list[str]:
    if not isinstance(a, dict) or not isinstance(b, dict):
        return ["not an object"]
    out = []
    if a.get("outcome") not in ANSWERS or a.get("outcome") != b.get("outcome"):
        out.append(f"outcome: {a.get('outcome')} vs {b.get('outcome')}")
    elif a["outcome"] in ("completed", "better_deal", "ended"):
        squash = reader._squash
        good = [q for q in (a.get("quote"), b.get("quote")) if isinstance(q, str) and len(squash(q)) > 20]
        if not any(squash(q) in squash(later) for q in good):
            out.append("no quote found in the later filings")
    return out


def decide(c: dict[str, Any]) -> dict[str, Any]:
    folder = outcomes.OUT / "decided"
    folder.mkdir(exist_ok=True)
    saved = folder / f"{c['cik']}-{c['filed']}.json"
    if saved.exists():
        done: dict[str, Any] = json.loads(saved.read_text(encoding="utf-8"))
        return done
    r = sec.get("https://www.sec.gov/Archives/" + c["path"])
    opening = outcomes.draw.main_document(r.content.decode("utf-8", "replace"))[:9_000] if r else ""
    later = later_filings(c)
    result: dict[str, Any] = {
        **c,
        "outcome": "unknown",
        "problems": ["no later filing mentions the deal"],
        "answers": {},
    }
    if later:
        q = QUESTION.format(
            company=c["company"], filed=c["filed"], untrusted=llm.UNTRUSTED, opening=opening, later=later
        )
        got = {t: llm.ask(t, q) for t in ("read", "check")}
        found = problems(got["read"], got["check"], later)
        final = got["read"]
        if found:
            got["settle"] = llm.ask("settle", q)
            if any(not problems(got["settle"], got[t], later) for t in ("read", "check")):
                final, found = got["settle"], []
        result |= {"answers": got, "problems": found, "outcome": "unknown" if found else final["outcome"]}
        result |= {} if found else {"when": final.get("when"), "quote": final.get("quote"), "buyer": final.get("buyer")}
    saved.write_text(json.dumps(result, indent=1), encoding="utf-8")
    return result


def safe(c: dict[str, Any]) -> dict[str, Any]:
    try:
        return decide(c)
    except (llm.LLMError, RuntimeError) as e:  # not saved, so the next run tries again
        return {**c, "outcome": "error", "problems": [repr(e)[:200]]}


def main() -> None:
    deals = json.loads((outcomes.OUT / "candidates.json").read_text(encoding="utf-8"))
    deals = [d for d in deals if d["sic"] != outcomes.draw.BLANK_CHECK]
    closed = [{**d, "outcome": "completed", "how": "filing codes"} for d in deals if plainly_closed(d)]
    with ThreadPoolExecutor(18) as pool:
        read = list(pool.map(safe, [d for d in deals if not plainly_closed(d)]))
    (outcomes.OUT / "outcomes.json").write_text(json.dumps(closed + read), encoding="utf-8")
    print("plainly closed", len(closed), "| read", len(read), Counter(d["outcome"] for d in read))


if __name__ == "__main__":
    main()
