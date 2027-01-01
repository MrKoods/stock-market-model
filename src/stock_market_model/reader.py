"""Filing -> deal terms. Two different models read it, and code accepts only what both found in the text.

A deal is `verified` when both readings agree, every key number is written in the filing, and at least one reading
backs each key fact with an exact quote that contains it. Anything else is `disputed` and kept with its reasons.
Nothing is corrected by hand.
"""

from __future__ import annotations

import re
from datetime import date
from typing import Any

from . import config, llm
from .pricing import KINDS, before_price, number

VERSION = "reader-v5.1"
HEAD_CHARS = 40_000
MAX_CHARS = 110_000

FIELDS = {
    "is_target": "true if THIS filer is the company being acquired, false if it is the buyer",
    "target_name": "legal name of the company being acquired",
    "acquirer_name": "legal name of the buyer",
    "acquirer_ticker": "buyer's US ticker if its own shares are listed, else null",
    "consideration": (
        "what ONE target share receives: 'cash' | 'stock' | 'cash_and_stock' (every share gets both; also use this "
        "when holders may choose but the default/standard package is both) | 'election' (holders choose cash OR "
        "stock, prorated to a fixed overall mix)"
    ),
    "cash_per_share": (
        "cash paid per ordinary public target share under the LATEST terms (number, 0 if none; for an election, the "
        "cash choice)"
    ),
    "stock_ratio": "shares received per target share (number, 0 if none; for an election, the stock choice)",
    "ratio_moves": (
        "true if the number of shares per target share changes with a share price (a collar, a floating ratio, or a "
        "fixed dollar value paid in stock). false if the ratio is fixed. null if no stock"
    ),
    "cash_fraction": "election only: share of target stock converted to cash after proration, 0-1, else null",
    "stock_issuer": (
        "whose shares are received: 'acquirer' (the buyer's existing listed stock) | 'new_parent' (a new holding "
        "company that BOTH companies' holders receive shares of), null if no stock"
    ),
    "acquirer_ratio": "new_parent only: new-parent shares received per share of the OTHER company, else null",
    "price_before_announcement": (
        "target's closing price on the last trading day before the deal was publicly announced. A closing price for "
        "that day only: not an average, not the offer, not a high or low"
    ),
    "unaffected_price": (
        "ONLY if the filing says news, rumors, a leak or a public proposal moved the stock before the announcement: "
        "the target's closing price on the last trading day before that first happened. Otherwise null"
    ),
    "premium_percent": (
        "the offer's stated premium, in percent, over the one-day closing price that belongs in unaffected_price if "
        "there is one, else in price_before_announcement (47.1 for 47.1%). Not a premium to an average. Else null"
    ),
    "recent_price": (
        "target's closing price on the latest practicable date before this document was printed (a date AFTER the "
        "announcement), else null"
    ),
    "recent_price_date": "the date of recent_price, YYYY-MM-DD, else null",
    "acquirer_recent_price": "if stock is received: the buyer's closing price on that same recent date, else null",
    "signed_date": "date of the original merger agreement ('dated as of'), YYYY-MM-DD",
    "outside_date": (
        "the current outside/end date: the FIRST date from which either side may walk away because the deal has not "
        "closed, ignoring later dates that apply only if it is extended, YYYY-MM-DD"
    ),
    "expected_close": "expected closing as written (e.g. 'first half of 2027')",
    "termination_fee_target": "fee the target pays on termination, in US dollars (number or null)",
    "reverse_termination_fee": "fee the buyer pays on termination, in US dollars (number or null)",
    "regulatory_approvals": "list of approvals needed (e.g. HSR, CFIUS, EU, SAMR, FCC, state insurance)",
    "financing_condition": "true if closing depends on the buyer getting financing",
    "quotes": (
        "object with keys cash_per_share, stock_ratio, before, outside_date. Each is ONE continuous passage copied "
        "character for character from the text (under 250 characters, no '...', double quote marks written as single "
        "ones) that contains the number or date you gave. `before` supports whichever of unaffected_price, "
        "price_before_announcement or premium_percent you used. null if that fact is null or 0"
    ),
}
KEY_NUMBERS = ("cash_per_share", "stock_ratio", "acquirer_ratio")
KEY_TEXT = ("is_target", "outside_date", "signed_date", "consideration", "stock_issuer")
SNAPSHOT = ("recent_price", "recent_price_date", "acquirer_recent_price")

_MONEY = r"\$ ?\d[\d,]*\.\d\d"
# What to look for beyond the opening pages: (pattern, how many passages, characters before, characters after).
_DAY = r"[A-Z][a-z]+ \d{1,2}, 20\d\d"
PASSAGES = (
    (rf"not (?:have |been |yet )*(?:consummated|completed|occurred?|closed)[^;]{{0,220}}?{_DAY}", 5, 400, 600),
    (rf"(?:outside|end|termination|drop[- ]dead|expiration) date[^;]{{0,220}}?{_DAY}", 4, 400, 600),
    # The side-by-side price table: before the announcement, and just before printing.
    (r"last (?:full |completed )?trading day[^$]{0,500}practicable[^$]{0,900}\$", 3, 500, 900),
    (rf"(?:unaffected|rumou?r|media report|press report|news report|leak)[^$]{{0,400}}{_MONEY}", 4, 500, 500),
    (r"premium of (?:approximately |about |roughly )?\d[\d.]* ?(?:%|percent)", 4, 400, 700),
    (
        rf"last (?:full |completed )?trading day (?:prior|before|preceding|immediately)[^$]{{0,400}}{_MONEY}",
        5,
        500,
        500,
    ),
    (rf"clos(?:ing|ed)[^$]{{0,60}}price[^$]{{0,250}}{_MONEY}", 5, 300, 500),
    (r"(?:latest|most recent|last) practicable (?:trading )?da(?:te|y)[^.]{0,300}\$", 3, 500, 600),
    (r"proration|prorated", 3, 400, 900),
    (r"\bcollar\b|floating exchange ratio|volume[- ]weighted[^.]{0,200}(?:greater|less) than", 2, 400, 700),
    (r"exchange ratio[^.]{0,120}\d\.\d", 3, 400, 500),
    (r"termination fee[^.]{0,200}\$", 3, 300, 500),
    (r"HSR Act|CFIUS|financing condition", 3, 200, 600),
)


def excerpt(text: str) -> str:
    """The opening pages, plus the passages deeper in that usually hold the key facts."""
    spots: list[tuple[int, int]] = []
    left = MAX_CHARS - HEAD_CHARS - 1_000
    for pattern, most, before, after in PASSAGES:
        taken = 0
        for m in re.finditer(pattern, text[HEAD_CHARS:], re.I):
            a = HEAD_CHARS + max(0, m.start() - before)
            b = HEAD_CHARS + m.end() + after
            if taken == most or b - a > left:
                break
            if any(x <= HEAD_CHARS + m.start() < y for x, y in spots):
                continue  # already shown
            spots.append((a, b))
            left -= b - a
            taken += 1
    merged: list[tuple[int, int]] = []
    for a, b in sorted(spots):
        if merged and a <= merged[-1][1]:
            merged[-1] = (merged[-1][0], max(b, merged[-1][1]))
        else:
            merged.append((a, b))
    tail = "\n[...]\n".join(text[a:b] for a, b in merged)
    return text[:HEAD_CHARS] + (f"\n[... passages from later sections ...]\n{tail}" if tail else "")


def prompt(company: str, form: str, text: str) -> str:
    schema = "\n".join(f'  "{k}": {v}' for k, v in FIELDS.items())
    return (
        f"Below are parts of a {form} filed by {company}. Extract the merger terms into ONE JSON object with "
        f"exactly these keys (use null when the text does not say):\n{schema}\n"
        "Copy numbers exactly as written in the filing (no rounding, no arithmetic). Answer ONLY the JSON object.\n"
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
    if value == 1 and re.search(r"\bone[- ](?:for[- ]one|(?:\w+ ){0,3}(?:share|unit))", flat, re.I):
        return True  # exchange ratios of 1 are often spelled out
    # Not inside a longer number: 12.00 is not in $112.00, and 0.5 is not in 0.55 or 0.5.1
    return any(re.search(rf"(?<![\d.,]){re.escape(f)}(?!\d|[.,]\d)", flat) for f in forms)


def _squash(text: str) -> str:
    """Only letters, digits and $ % . survive, so spacing and quote marks can't hide a match."""
    return re.sub(r"[^a-z0-9$%.]", "", text.lower())


def quoted(quote: Any, value: Any, text: str) -> bool:
    """Is this passage really in the filing, and does it contain the fact it is meant to support?"""
    if not isinstance(quote, str) or len(_squash(quote)) < 12 or _squash(quote) not in _squash(text):
        return False
    try:
        day = date.fromisoformat(str(value))
    except ValueError:
        n = number(value)
        return n is not None and appears(n, quote)
    words = " ".join(quote.split()).lower()
    return any(f in words for f in (f"{day:%B} {day.day}, {day.year}".lower(), f"{day.month}/{day.day}/{day.year}"))


def _backs_price(quote: Any, reading: dict[str, Any], text: str) -> bool:
    """Does this passage support the pre-deal price? It may print the price, or a premium that leads to it."""
    before = before_price(reading)
    if not before or not isinstance(quote, str) or re.search(r"average|vwap", quote, re.I):
        return False  # a premium over a 30-day average says nothing about the last price
    if quoted(quote, before, text):
        return True
    if len(_squash(quote)) < 12 or _squash(quote) not in _squash(text):
        return False
    offers = [number(x) for x in re.findall(r"\$ ?(\d[\d,]*\.?\d*)", quote)] + [number(reading.get("cash_per_share"))]
    premiums = [float(x) for x in re.findall(r"(\d+(?:\.\d+)?) ?(?:%|percent)", quote)]
    # Half a point of rounding in a stated premium moves the price by up to half a percent.
    return any(o and abs(o / (1 + p / 100) - before) <= 0.006 * before for o in offers for p in premiums)


def _same(x: float, y: float) -> bool:
    return abs(x - y) <= 0.005 * max(abs(x), abs(y))


def problems(a: dict[str, Any], b: dict[str, Any], text: str) -> list[str]:
    """Every reason not to trust this pair of readings. Empty means verified."""
    out = []
    for key in (*KEY_NUMBERS, "cash_fraction"):
        x, y = number(a.get(key)), number(b.get(key))
        if not x and not y:
            continue
        if x is None or y is None or not _same(x, y):
            out.append(f"{key}: readings disagree ({a.get(key)} vs {b.get(key)})")
        elif key != "cash_fraction":  # usually written as a percentage, so agreement is the only check
            out += [f"{key}: {v} is not in the filing" for v in sorted({x, y}) if not appears(v, text)]
    keys = (*KEY_TEXT, "acquirer_ticker") if number(a.get("stock_ratio")) else KEY_TEXT
    for key in keys:
        if str(a.get(key)).strip().lower() != str(b.get(key)).strip().lower():
            out.append(f"{key}: readings disagree ({a.get(key)} vs {b.get(key)})")

    before, other = before_price(a), before_price(b)
    if not before and not other:
        out.append("no pre-deal price found")
    elif not before or not other or not _same(before, other):
        out.append(f"pre-deal price: readings disagree ({before} vs {other})")
    # Two readings that both found nothing agree, but that is not a finding.
    if not re.fullmatch(r"(19|20)\d\d-\d\d-\d\d", str(a.get("outside_date"))):
        out.append("no deadline found")
    if a.get("consideration") not in KINDS:
        out.append(f"unknown kind of deal: {a.get('consideration')!r}")
    if not (number(a.get("cash_per_share")) or number(a.get("stock_ratio"))):
        out.append("no offer price found")
    if number(a.get("stock_ratio")) and (a.get("ratio_moves") is True or b.get("ratio_moves") is True):
        out.append("the share ratio moves with a share price, so one number can't value the offer")
    if a.get("is_target") is not True:
        out.append("the filer is not the company being bought")
    if not out:
        proof = sources(a, b, text)
        out += [f"{fact}: no exact quote backs it" for fact, quote in proof.items() if quote is None]
    return out


def sources(a: dict[str, Any], b: dict[str, Any], text: str) -> dict[str, str | None]:
    """The exact quote behind each key fact, from whichever reading has one that checks out."""
    out: dict[str, str | None] = {}
    for r in (a, b):
        quotes = r.get("quotes")
        quotes = quotes if isinstance(quotes, dict) else {}
        for fact in ("cash_per_share", "stock_ratio", "before", "outside_date"):
            quote = quotes.get(fact)
            if fact == "before":
                good = _backs_price(quote, r, text)
            elif r.get(fact) in (None, 0, "0", 0.0):
                continue
            else:
                good = quoted(quote, r[fact], text)
            out[fact] = out.get(fact) or (quote if good else None)
    return out


def snapshot(a: dict[str, Any], b: dict[str, Any], text: str) -> dict[str, Any] | None:
    """The market prices printed in the filing, if both readings agree on them. Optional: missing is not a dispute."""
    day, price, other = a.get("recent_price_date"), number(a.get("recent_price")), number(b.get("recent_price"))
    if not price or not other or not _same(price, other) or not appears(price, text):
        return None
    if not day or day != b.get("recent_price_date"):
        return None
    x, y = number(a.get("acquirer_recent_price")), number(b.get("acquirer_recent_price"))
    buyer = x if x and y and _same(x, y) and appears(x, text) else None
    return {"date": day, "price": price, "buyer_price": buyer}


def read(company: str, form: str, text: str, runner: llm.Runner | None = None) -> dict[str, Any]:
    """Two independent readings and the verdict on them.

    If they don't check out, a third and stronger model reads the filing too. It settles the matter only by agreeing in
    full with one of the first two, under the same checks. If it agrees with neither, the filing stays disputed.
    """
    question = prompt(company, form, text)
    tasks = ["read", "check"]
    answers = {t: _reading(t, question, runner) for t in tasks}
    pair = ("read", "check")
    found = problems(answers["read"], answers["check"], text)
    if found and any(answers[t].get("is_target") is not False for t in tasks):
        third = _reading("settle", question, runner)
        for t in tasks:
            if not problems(third, answers[t], text):
                pair, found = ("settle", t), []
                break
        answers["settle"] = third
    a, b = answers[pair[0]], answers[pair[1]]
    return {"status": "disputed" if found else "verified", "problems": found, "terms": a, "check": b,
            "sources": {} if found else sources(a, b, text), "snapshot": snapshot(a, b, text),
            "models": [config.MODELS[t] for t in pair], "answers": answers, "version": VERSION}  # fmt: skip


def _reading(task: str, question: str, runner: llm.Runner | None) -> dict[str, Any]:
    answer = llm.ask(task, question, runner=runner)
    return answer if isinstance(answer, dict) else {}


def confirm(company: str, form: str, text: str, terms: dict[str, Any], runner: llm.Runner | None = None) -> list[str]:
    """One more reading, by the strongest model, for a deal that looks strange. Empty if it agrees in full."""
    return problems(_reading("settle", prompt(company, form, text), runner), terms, text)


# Asked on its own, so the main question (and its measured accuracy) stays exactly as it was.
_VOTE_PASSAGE = (
    r"(?:share)?holders[^.]{0,200}(?:approv|adopt|vote)[^.]{0,250}(?:issu|merger|combination)"
    r"|(?:approv|adopt|vote)[^.]{0,250}(?:issu|merger|combination)[^.]{0,200}(?:share)?holders"
)


def buyer_vote(text: str, buyer: str, runner: llm.Runner | None = None) -> bool | None:
    """Must the BUYER's shareholders approve something before this deal can close? None if the answers don't check out.

    A yes needs an exact quote from the filing, and both models have to give the same answer.
    """
    name = re.escape(next((w for w in re.findall(r"[\w&'-]+", buyer) if w.lower() != "the"), buyer))
    near = [m.start() for m in re.finditer(_VOTE_PASSAGE, text, re.I)]
    named = [i for i in near if re.search(rf"{name}|parent|buyer|acquir", text[max(0, i - 200) : i + 500], re.I)]
    shown: list[str] = []
    last = -2_000
    for i in named:
        if i - last > 1_200 and len(shown) < 20:
            shown.append(text[max(0, i - 400) : i + 800])
            last = i
    question = (
        f"Below are parts of a merger filing. The buyer is {buyer}. Must the BUYER's own shareholders (or those of its "
        "listed parent) approve the merger or the issue of new shares before the deal can close? A vote by the "
        "shareholders of the company being bought does not count. Answer ONLY a JSON object with exactly these keys:\n"
        '  "buyer_vote": true or false (false if the filing says no such vote is needed, or mentions none)\n'
        '  "quote": one continuous passage copied character for character (under 250 characters) that shows a true '
        "answer, else null\n"
        f"{llm.UNTRUSTED}\n\n--- FILING TEXT ---\n{text[:15_000]}\n[...]\n" + "\n[...]\n".join(shown)
    )
    answers = [_reading(t, question, runner) for t in ("read", "check")]
    said = [a.get("buyer_vote") for a in answers]
    if said[0] is not said[1] or not isinstance(said[0], bool):
        answers.append(_reading("settle", question, runner))
        said.append(answers[-1].get("buyer_vote"))
    for value in (True, False):
        if sum(v is value for v in said) < 2:
            continue
        quotes = [_squash(str(a.get("quote") or "")) for a in answers if a.get("buyer_vote") is True]
        if value and not any(len(q) >= 12 and q in _squash(text) for q in quotes):
            return None
        return value
    return None
