"""Did the deal close or break? Decided only by a filing about THIS deal.

Companies file the same codes for unrelated events: item 1.02 is used for a repaid loan as well as a cancelled
merger. So the filing must say what happened to the merger and name the buyer close by. Anything unclear, and any deal
dropped for a possible better one, is left for a person. research/past_deals/check_grading.py tries this on past deals.
"""

from __future__ import annotations

import re
from collections.abc import Callable, Iterable
from datetime import date, timedelta

from .sec import Filing

GRACE_DAYS = 60
WAIT_DAYS = 120  # after a deal ends, for a better one to appear
_SKIP = {
    "the", "inc", "corp", "corporation", "company", "co", "llc", "ltd", "plc", "holdings", "holding", "group",
    "parent", "new", "u.s.a", "usa",
}  # fmt: skip
CLOSING_ITEMS = {"2.01", "3.01", "3.03", "5.01", "8.01"}
NEAR = 1_500  # characters
# The form's own headings say "completion of acquisition", whatever the filing is about.
_HEADINGS = re.compile(
    r"completion of (the )?acquisition or disposition of assets|termination of a material definitive agreement"
    r"|entry into a material definitive agreement"
)
_MERGER = r"(merger|mergers|acquisition of (the )?company|acquisition by)"
# Past tense only: "until completion of the merger" is about the future.
_CLOSED = re.compile(
    rf"(?<!be )(?<!not )(?<!been )(completed|consummated|closed) (the |its )?(previously announced )?"
    rf"([\w-]+ ){{0,4}}{_MERGER}"
    rf"|(as a result of|announcing|announced|following) the (completion|consummation|closing) of the "
    rf"([\w-]+ ){{0,3}}{_MERGER}"
    rf"|(merger|mergers) (was|were|has been|have been|became) (completed|consummated|effective)"
    rf"|(completed|consummated) its merger with"
)  # fmt: skip
_ENDED = re.compile(r"terminat\w*[^.]{0,120}merger agreement|merger agreement[^.]{0,120}terminat")
_SIGNED = re.compile(r"entered into an? (\w+ ){0,4}(agreement and plan of|merger agreement)")
_RIVAL = re.compile(r"superior (proposal|offer)|unsolicited|new merger agreement|higher (offer|price)")


def _plain(text: str) -> str:
    return " ".join(text.lower().replace("\u2019", "'").split())


def core_name(name: str) -> str:
    """ "The Brink's Company" -> "brink's": the word that identifies a company."""
    words = [w.strip(".,") for w in _plain(name).split()]
    return next((w for w in words if w and w not in _SKIP), "")


def about_this_deal(text: str, buyer: str, happened: str) -> bool:
    """Does it say this merger closed or ended, with the buyer named close by?"""
    body, name = _HEADINGS.sub(" ", _plain(text)), core_name(buyer)
    if not name:
        return False
    named = re.compile(rf"(?<!\w){re.escape(name)}(?!\w)")
    said = (_CLOSED if happened == "closed" else _ENDED).finditer(body)
    return any(named.search(body[max(0, m.start() - NEAR) : m.end() + NEAR]) for m in said)


def outcome(
    filings: Iterable[Filing],
    buyer: str,
    since: date,
    deadline: date,
    today: date,
    text_of: Callable[[str], str],
) -> tuple[int | None, str]:
    """(1, why) closed, (0, why) broke, (None, why) not known."""
    unclear = []
    after = [f for f in filings if f.filed >= since]
    news = [(f, f.items.split(",")) for f in after if f.form.startswith("8-K")]
    ended = [f for f, codes in news if "1.02" in codes and about_this_deal(text_of(f.url), buyer, "ended")]
    closed = [f for f, codes in news if CLOSING_ITEMS & set(codes) and about_this_deal(text_of(f.url), buyer, "closed")]
    if ended and closed:
        return None, f"a person should check: filings point both ways ({ended[0].url} and {closed[0].url})"
    for f in ended:
        if "1.01" in f.items.split(",") or _RIVAL.search(_plain(text_of(f.url))):
            return None, f"a person should check: the deal ended, perhaps for a better one ({f.url})"
        later = [
            x for x in after
            if x.filed > f.filed and (x.form.startswith("DEFM14")
                                      or ("1.01" in x.items.split(",") and _SIGNED.search(_plain(text_of(x.url)))))
        ]  # fmt: skip
        if later:
            return (
                None,
                f"a person should check: the deal ended, then came {later[0].form} of {later[0].filed} ({f.url})",
            )
        if today <= f.filed + timedelta(days=WAIT_DAYS):
            return None, f"ended on {f.filed}: waiting {WAIT_DAYS} days in case a better deal follows"
        return 0, f"ended: 8-K of {f.filed} names the buyer ({f.url})"
    if closed:
        return 1, f"closed: 8-K of {closed[0].filed} names the buyer ({closed[0].url})"
    unclear += [f"8-K item {c} of {f.filed}" for f, codes in news for c in ("1.02", "2.01", "5.01") if c in codes]
    unclear += [f"Form {f.form} of {f.filed}" for f in after if f.form in ("25", "25-NSE", "15-12B", "15-12G")]
    if unclear:
        return None, "a person should check: " + "; ".join(unclear[:6])
    if today > deadline + timedelta(days=GRACE_DAYS):
        # Deadlines are often extended, so the calendar alone proves nothing.
        return None, f"a person should check: no news {GRACE_DAYS} days after its deadline"
    return None, "still open"
