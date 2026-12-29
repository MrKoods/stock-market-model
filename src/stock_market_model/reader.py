"""Filing -> deal terms. Two different models read it, and code accepts only what both found in the text.

A deal is `verified` when both readings agree and every key number appears word for word in the filing.
Anything else is `disputed` and kept with its reasons. Nothing is corrected by hand.
"""

from __future__ import annotations

import re
from typing import Any

from . import config, llm
from .pricing import KINDS, number

VERSION = "reader-v4"
MAX_CHARS = 60_000
HEAD_CHARS = 40_000
WINDOW = 1_500

FIELDS = {
    "is_target": "true if THIS filer is the company being acquired, false if it is the buyer",
    "target_name": "legal name of the company being acquired",
    "acquirer_name": "legal name of the buyer",
    "acquirer_ticker": "buyer's US ticker if listed, else null",
    "consideration": (
        "what ONE target share receives: 'cash' | 'stock' | 'cash_and_stock' (every share gets both; also use this "
        "when holders may choose but the default/standard package is both) | 'election' (holders choose cash OR "
        "stock, prorated to a fixed overall mix)"
    ),
    "cash_per_share": "cash paid per target share (number, 0 if none; for an election, the cash choice)",
    "stock_ratio": "shares received per target share (number, 0 if none; for an election, the stock choice)",
    "cash_fraction": "election only: share of target stock converted to cash after proration, 0-1, else null",
    "stock_issuer": (
        "whose shares are received: 'acquirer' (the buyer's existing listed stock) | 'new_parent' (a new holding "
        "company that BOTH companies' holders receive shares of), null if no stock"
    ),
    "acquirer_ratio": "new_parent only: new-parent shares received per share of the OTHER company, else null",
    "unaffected_price": (
        "target's closing price on the last trading day before the market knew: before a press leak or public "
        "proposal if the filing names such a date, else before the announcement"
    ),
    "cvr": "true if a contingent value right is part of the price",
    "announce_date": "date the merger agreement was announced/signed, YYYY-MM-DD",
    "outside_date": "the agreement's outside/end date before extensions, YYYY-MM-DD",
    "expected_close": "expected closing as written (e.g. 'first half of 2027')",
    "termination_fee_target": "fee the target pays on termination, in US dollars (number or null)",
    "reverse_termination_fee": "fee the buyer pays on termination, in US dollars (number or null)",
    "regulatory_approvals": "list of approvals needed (e.g. HSR, CFIUS, EU, SAMR, FCC, state insurance)",
    "financing_condition": "true if closing depends on the buyer getting financing",
    "shareholder_votes": "list of votes required (target, buyer)",
    "go_shop": "true if there is a go-shop period",
}
KEY_NUMBERS = ("cash_per_share", "stock_ratio", "acquirer_ratio", "unaffected_price")
KEY_TEXT = ("is_target", "outside_date", "announce_date", "consideration", "stock_issuer", "acquirer_ticker")
KEY_PHRASES = (
    r"Outside Date", r"End Date", r"Termination Date", r"Termination Fee", r"Regulatory Approval", r"HSR Act",
    r"CFIUS", r"Financing", r"Go-Shop", r"Expected Timing", r"unaffected", r"proration", r"initial end date",
    r"last (?:full )?trading day (?:prior to|before)",
    r"(?:on or before|on or prior to|by) [A-Z][a-z]+ \d{1,2}, 20\d\d",
)  # fmt: skip


def excerpt(text: str) -> str:
    """The opening summary, plus short windows around phrases that usually sit deeper in the document."""
    spots = []
    for phrase in KEY_PHRASES:
        for m in list(re.finditer(phrase, text[HEAD_CHARS:], re.I))[:2]:
            at = HEAD_CHARS + m.start()
            spots.append((max(HEAD_CHARS, at - WINDOW // 3), at + WINDOW))
    merged: list[tuple[int, int]] = []
    for a, b in sorted(spots):
        if merged and a <= merged[-1][1]:
            merged[-1] = (merged[-1][0], max(b, merged[-1][1]))
        else:
            merged.append((a, b))
    tail = "\n[...]\n".join(text[a:b] for a, b in merged)
    return (text[:HEAD_CHARS] + (f"\n[... later sections ...]\n{tail}" if tail else ""))[:MAX_CHARS]


def prompt(company: str, form: str, text: str) -> str:
    schema = "\n".join(f'  "{k}": {v}' for k, v in FIELDS.items())
    return (
        f"Below is the start of a {form} filed by {company}. Extract the merger terms into ONE JSON object with "
        f"exactly these keys (use null when the text does not say):\n{schema}\n"
        "Copy numbers exactly as written in the filing (no rounding). Answer ONLY the JSON object.\n"
        f"{llm.UNTRUSTED}\n\n--- FILING TEXT ---\n{excerpt(text)}"
    )


def appears(value: float, text: str) -> bool:
    """Is this number written in the filing, in any usual form ($36.00, 0.2575, 1,250,000, $227 million)?"""
    if value == 0:
        return True
    # Trailing zeros count (0.95 may be written 0.9500), but a rounded form is a different number.
    plain = {f"{value:g}"} | {f"{value:,.{d}f}" for d in range(5)} | {f"{value:.{d}f}" for d in range(5)}
    forms = {f for f in plain if abs(float(f.replace(",", "")) - value) < 1e-9}
    if value >= 1e6:
        forms |= {f"{value / 1e6:,.1f} million", f"{value / 1e6:g} million", f"{value / 1e9:g} billion"}
    flat = " ".join(text.split())
    # Not inside a longer number: 12.00 is not in $112.00, and 0.5 is not in 0.55 or 0.5.1
    return any(re.search(rf"(?<![\d.,]){re.escape(f)}(?!\d|[.,]\d)", flat) for f in forms)


def problems(a: dict[str, Any], b: dict[str, Any], text: str) -> list[str]:
    """Every reason not to trust this pair of readings. Empty means verified."""
    out = []
    for key in (*KEY_NUMBERS, "cash_fraction"):
        x, y = number(a.get(key)), number(b.get(key))
        if not x and not y:
            continue
        if x is None or y is None or abs(x - y) > 0.005 * max(abs(x), abs(y)):
            out.append(f"{key}: readings disagree ({a.get(key)} vs {b.get(key)})")
        elif key != "cash_fraction":  # usually written as a percentage, so agreement is the only check
            out += [f"{key}: {v} is not in the filing" for v in {x, y} if not appears(v, text)]
    for key in KEY_TEXT:
        if str(a.get(key)).strip().lower() != str(b.get(key)).strip().lower():
            out.append(f"{key}: readings disagree ({a.get(key)} vs {b.get(key)})")
    # Two readings that both found nothing agree, but that is not a finding.
    if not re.fullmatch(r"20\d\d-\d\d-\d\d", str(a.get("outside_date"))):
        out.append("no deadline found")
    if a.get("consideration") not in KINDS:
        out.append(f"unknown kind of deal: {a.get('consideration')!r}")
    if not number(a.get("unaffected_price")):
        out.append("no pre-deal price found")
    if not (number(a.get("cash_per_share")) or number(a.get("stock_ratio"))):
        out.append("no offer price found")
    if a.get("is_target") is not True:
        out.append("the filer is not the company being bought")
    return out


def read(company: str, form: str, text: str, runner: llm.Runner | None = None) -> dict[str, Any]:
    """Two independent readings and the verdict on them."""
    question = prompt(company, form, text)
    a = llm.ask("read", question, runner=runner)
    b = llm.ask("check", question, runner=runner)
    if not isinstance(a, dict) or not isinstance(b, dict):
        found, a, b = ["a reading was not a JSON object"], {}, {}
    else:
        found = problems(a, b, text)
    return {"status": "disputed" if found else "verified", "problems": found, "terms": a, "check": b,
            "models": [config.MODELS["read"], config.MODELS["check"]], "version": VERSION}  # fmt: skip
