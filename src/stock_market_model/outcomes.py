"""Did the deal close or break? Decided only by a filing about THIS deal.

Companies file the same codes for unrelated events: item 1.02 is used for a repaid loan as well as a cancelled
merger. In a sample of 64 filings that looked like broken deals, most were not. So the filing must name the buyer and
say what happened to the merger. Anything unclear is left for a person.
"""

from __future__ import annotations

import re
from collections.abc import Callable, Iterable
from datetime import date, timedelta

from .sec import Filing

GRACE_DAYS = 60
_SKIP = {
    "the", "inc", "corp", "corporation", "company", "co", "llc", "ltd", "plc", "holdings", "holding", "group",
    "parent", "new", "u.s.a", "usa",
}  # fmt: skip
_CLOSED = re.compile(
    r"(complet|consummat)\w* (of )?(the |its )?(previously announced )?(\w+ ){0,4}(merger|acquisition)"
    r"|(merger|acquisition) (was|were|has been|became) (completed|consummated|effective)"
)
_ENDED = re.compile(r"terminat\w*[^.]{0,120}merger agreement|merger agreement[^.]{0,120}terminat")


def _plain(text: str) -> str:
    return " ".join(text.lower().replace("\u2019", "'").split())


def core_name(name: str) -> str:
    """ "The Brink's Company" -> "brink's": the word that identifies a company."""
    words = [w.strip(".,") for w in _plain(name).split()]
    return next((w for w in words if w and w not in _SKIP), "")


def about_this_deal(text: str, buyer: str, happened: str) -> bool:
    body, name = _plain(text), core_name(buyer)
    if not name or not re.search(rf"(?<!\w){re.escape(name)}(?!\w)", body):
        return False
    return bool((_CLOSED if happened == "closed" else _ENDED).search(body))


def outcome(
    filings: Iterable[Filing],
    buyer: str,
    since: date,
    deadline: date,
    today: date,
    text_of: Callable[[str], str],
) -> tuple[int | None, str]:
    """(1, why) closed, (0, why) broke or ran far past its deadline, (None, why) not known."""
    unclear = []
    after = [f for f in filings if f.filed >= since]
    for code, happened, result in (("2.01", "closed", 1), ("1.02", "ended", 0)):
        for f in after:
            if f.form.startswith("8-K") and code in f.items.split(","):
                if about_this_deal(text_of(f.url), buyer, happened):
                    return result, f"{happened}: 8-K of {f.filed} names the buyer ({f.url})"
                unclear.append(f"8-K item {code} of {f.filed}")
    unclear += [f"Form 25 of {f.filed}" for f in after if f.form in ("25", "25-NSE")]
    if unclear:
        return None, "a person should check: " + "; ".join(unclear)
    if today > deadline + timedelta(days=GRACE_DAYS):
        return 0, f"still open {GRACE_DAYS} days after its deadline"
    return None, "still open"
