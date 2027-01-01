"""The daily run: find new merger filings, read them, record forecasts, suggest paper trades, grade finished deals.

Every step is safe to repeat. A filing that fails is tried again on the next run, at most three times.
"""

from __future__ import annotations

import json
import re
import subprocess
from collections.abc import Callable
from dataclasses import asdict
from datetime import date, datetime, timedelta
from typing import Any

from . import config, ledger, market, odds, outcomes, pipeline, prices, pricing, reader, sec, trade

FORM = "DEFM14A"
MAX_TRIES = 3
UPDATE_MOVE = 0.02  # a smaller change in the odds isn't worth a new entry
UPDATE_DAYS = 30
ANSWER_DAYS = 3  # a suggestion nobody answers expires: the price has moved on


def _file(name: str) -> Any:
    return config.root() / "state" / name


def load(name: str, empty: Any) -> Any:
    path = _file(name)
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else empty


def save(name: str, data: Any) -> None:
    path = _file(name)
    path.parent.mkdir(parents=True, exist_ok=True)
    part = path.with_suffix(".part")  # a crash midway must not leave half a file
    part.write_text(json.dumps(data, indent=1), encoding="utf-8")
    part.replace(path)


def find(today: date, deals: dict[str, Any], since: date) -> int:
    """Add filings not seen before. Returns how many."""
    new = 0
    for f in sec.new_filings(FORM, since, today):
        key = re.sub(r"\D", "", f.url.rsplit("/", 1)[-1])
        if key not in deals:
            deals[key] = {"ticker": f.ticker, "cik": f.cik, "filed": str(f.filed), "url": f.url, "status": "new",
                          "tries": 0}  # fmt: skip
            new += 1
    return new


def read_one(d: dict[str, Any], today: date) -> None:
    if not d["ticker"]:
        d.update(status="skipped", why="no US ticker")
        return
    r = sec.get(d["url"])
    if r is None:
        raise LookupError("the filing is gone")
    text = sec.main_document(r.content.decode("utf-8", "replace"), FORM)
    got = pipeline.assess(d["ticker"], FORM, text, prices.last_close, d["ticker"])
    if got["status"] == "verified" and got["terms"].get("consideration") != "cash":
        got["terms"]["buyer_vote"] = reader.buyer_vote(text, str(got["terms"].get("acquirer_name")))
    d.update(status=got["status"], why="; ".join(got["problems"]) or got["refused"], terms=got["terms"],
             sources=got["sources"], market=got["market"], buyer=got["terms"].get("acquirer_name"),
             priced=str(today))  # fmt: skip


def of_deal(key: str) -> list[dict[str, Any]]:
    """Every forecast of one deal in the record, oldest first. Updates carry the first one's id under `deal`."""
    return [f for f in ledger.forecasts() if key in (f["id"], f.get("deal"))]


def worth_updating(last: dict[str, Any], p_ours: float, p_market: float, today: date) -> bool:
    """Has either set of odds moved enough since the last forecast, or has a month gone by?"""
    moved = max(abs(p_ours - float(last["p_model"])), abs(p_market - float(last["p_market"])))
    return moved >= UPDATE_MOVE or (today - date.fromisoformat(last["made_utc"][:10])).days >= UPDATE_DAYS


def not_trusted(d: dict[str, Any], odd: str) -> str:
    """Why this deal's facts aren't safe to use, or "" if they are. Each check is done once and remembered."""
    if not d.get("before_checked"):
        signed = str(d["terms"].get("signed_date"))
        if not re.fullmatch(r"\d{4}-\d\d-\d\d", signed):
            return "no signing date"
        day = date.fromisoformat(signed)
        history = prices.closes(d["ticker"], day - timedelta(days=370), day + timedelta(days=8))
        if wrong := pricing.wrong_before(d["terms"], history):
            return f"held for review: {wrong}"
        d["before_checked"] = True
    if odd and "confirmed" not in d:
        # A strange price means a deal in trouble or a misread offer. The strongest model reads it again to tell which.
        r = sec.get(d["url"])
        if r is None:
            raise LookupError("the filing is gone")
        text = sec.main_document(r.content.decode("utf-8", "replace"), FORM)
        d["confirmed"] = not reader.confirm(d["ticker"], FORM, text, d["terms"])
    if odd and not d["confirmed"]:
        return f"{odd}. A third reading did not agree"
    return ""


def forecast_one(key: str, d: dict[str, Any], today: date, bill_rate: float) -> dict[str, Any] | None:
    """Record our odds for a priced deal, the first time and again when they move. Returns a suggested paper
    trade if there is one."""
    models = odds.load()
    if models is None or d["status"] != "verified":
        return None
    earlier = of_deal(key)
    if any(f["status"] != "open" for f in earlier):
        return None
    deadline = date.fromisoformat(d["terms"]["outside_date"])
    if deadline <= today:
        d["why"] = "past its deadline"
        return None
    # Always fetch the price again. One fetched earlier today, before the close, is yesterday's.
    again = pipeline.priced(d["terms"], d["ticker"], prices.last_close, allow_odd=True)
    if not again["market"]:
        d["why"] = again["refused"]
        return None
    m = again["market"]
    d.update(market=m, priced=str(today))
    if why := not_trusted(d, m["odd"]):
        d["why"] = why
        return None
    now = market.conditions(date.fromisoformat(d["terms"]["signed_date"]), today)
    try:
        row = odds.facts(d["terms"], m["price"], m["buyer_price"], today, now)
    except pricing.Refused as e:
        d["why"] = str(e)
        return None
    both = (models["market"].predict([row[:1]]), models["ours"].predict([row]))
    p_market, p_ours = (min(0.999, max(0.001, float(p[0]))) for p in both)
    d["why"] = ""
    if earlier and not worth_updating(earlier[-1], p_ours, p_market, today):
        return None
    fid = f"{key}-{today:%Y%m%d}" if earlier else key
    ledger.add_forecast({
        "id": fid, "ticker": d["ticker"], "cik": d["cik"], "question": "holders get the agreed deal or better",
        "p_model": round(p_ours, 4),
        "p_market": round(p_market, 4), "p_market_raw": m["odds"], "event_utc": f"{deadline}T21:00:00Z",
        "buyer": d["buyer"], "deadline": str(deadline), "filing": d["url"], "model": models["name"],
    } | ({"deal": key, "update": True} if earlier else {}) | ({"odd": m["odd"]} if m["odd"] else {}))  # fmt: skip
    floor = pricing.break_price(m["offer"], m["before"], now)
    idea = trade.weigh(d["terms"]["consideration"], m["price"], m["offer"], floor, p_ours, p_market, today,
                       deadline, bill_rate)  # fmt: skip
    d["idea"] = asdict(idea)
    if not idea.suggested or any("paper_trade" in f for f in earlier):
        return None
    return {"id": fid, "deal": key, "ticker": d["ticker"], "price": m["price"], "offer": m["offer"],
            "deadline": str(deadline), "p_ours": round(p_ours, 3), "p_market": round(p_market, 3),
            "expected": idea.expected, "hurdle": idea.hurdle, "filing": d["url"], "odd": m["odd"],
            "asked": str(today), "answer": "waiting"}  # fmt: skip


def grade(today: date) -> tuple[list[str], set[str]]:
    """Close every open forecast whose deal has clearly ended. Unclear ones are listed for a person.

    Also returns the deals with any news at all: their odds must not be updated, because the answer may be known.
    """
    notes: list[str] = []
    news: set[str] = set()
    # The old project's rows don't name the buyer. These were read again with the current reader.
    file = config.root() / "data" / "carried_over.json"
    carried = json.loads(file.read_text(encoding="utf-8")) if file.exists() else {}
    deals: dict[str, list[dict[str, Any]]] = {}
    for f in ledger.forecasts():
        deals.setdefault(f.get("deal") or f["id"], []).append({**f, **carried.get(f["id"], {})})
    for key, all_of_it in deals.items():
        f, still = all_of_it[0], [x for x in all_of_it if x["status"] == "open"]
        if not still or not f.get("buyer"):
            continue
        # From the FIRST forecast on: a closing reported just before an update would otherwise be missed.
        since = date.fromisoformat(f["made_utc"][:10])
        try:
            happened, why = outcomes.outcome(sec.filings(f["ticker"], f.get("cik")), f["buyer"], since,
                                             date.fromisoformat(f["deadline"]), today, sec.text_of)  # fmt: skip
        except LookupError:  # its ticker is gone, which is what happens when a deal closes, but that isn't proof
            happened, why = None, "a person should check: the ticker no longer exists"
        except RuntimeError as e:  # SEC is down: nothing is known today, so nothing is updated either
            happened, why = None, f"not checked today: {e}"
        if why != "still open":
            news.add(key)
        if happened is not None:
            for x in still:
                ledger.close(x["id"], happened, why)
            notes.append(f"{f['ticker']}: graded {happened} ({why})")
        elif "person" in why or "not checked" in why:
            notes.append(f"{f['ticker']}: {why}")
    return notes, news


def settle(forecast_id: str, outcome: int | None, reason: str) -> int:
    """A person decides a deal. Every open forecast of that deal gets the same answer. Returns how many."""
    first = next((f.get("deal") or f["id"] for f in ledger.forecasts() if f["id"] == forecast_id), forecast_id)
    ids = [f["id"] for f in of_deal(first) if f["status"] == "open"]
    for fid in ids or [forecast_id]:
        ledger.close(fid, outcome, reason)
    return len(ids)


def answer(key: str, yes: bool, today: date) -> str:
    """The owner's yes or no to a suggestion."""
    asked = load("suggestions.json", {})
    s = asked.get(key)
    if s is None or s["answer"] != "waiting":
        raise LookupError(f"no waiting suggestion {key}")
    if (today - date.fromisoformat(s["asked"])).days > ANSWER_DAYS:
        s["answer"] = "expired"
    elif yes:
        # The record comes first: if it fails, the suggestion is still waiting.
        ledger.paper_trade(key, {"price": s["price"], "size": trade.SIZE, "approved": str(today)})
        s["answer"] = "yes"
    else:
        s["answer"] = "no"
    save("suggestions.json", asked)
    return str(s["answer"])


def run(today: date, bill_rate: Callable[[], float] = prices.bill_rate) -> dict[str, Any]:
    deals, asked = load("deals.json", {}), load("suggestions.json", {})
    seen = load("seen.json", {"through": str(today - timedelta(days=5))})
    since = date.fromisoformat(seen["through"])
    report: dict[str, Any] = {"day": str(today), "problems": []}
    report["new"] = find(today, deals, since)
    save("deals.json", deals)
    # Look back two days next time: SEC's list for a day can appear late.
    save("seen.json", {"through": str(max(since, today - timedelta(days=2)))})
    for d in deals.values():
        if d["status"] in ("new", "error") and d["tries"] < MAX_TRIES:
            d["tries"] += 1
            try:
                read_one(d, today)
            except Exception as e:  # one bad filing must not stop the rest
                d.update(status="error", why=repr(e)[:200])
                report["problems"].append(f"{d['ticker'] or d['cik']}: {d['why']}")
            save("deals.json", deals)
    rate, ready = 0.0, False
    if odds.load() is not None:
        try:
            rate, ready = bill_rate(), True
        except Exception as e:  # no rate today: grade as usual, forecast on the next run
            report["problems"].append(f"no forecasts today: {e!r}"[:200])
    report["graded"], news = grade(today)
    for key, d in deals.items() if ready else ():
        if key in news or any(s["answer"] == "waiting" and s.get("deal", k) == key for k, s in asked.items()):
            continue
        try:
            if idea := forecast_one(key, d, today, rate):
                asked[idea["id"]] = idea
        except Exception as e:  # one bad deal must not stop the grading
            report["problems"].append(f"{d['ticker']}: {e}")
    for s in asked.values():
        if s["answer"] == "waiting" and (today - date.fromisoformat(s["asked"])).days > ANSWER_DAYS:
            s["answer"] = "expired"
    save("deals.json", deals)
    save("suggestions.json", asked)
    report["record"] = ledger.verify() or "intact"
    report["waiting"] = [s for s in asked.values() if s["answer"] == "waiting"]
    report["today"] = [
        {k: d.get(k) for k in ("ticker", "status", "why", "market")} for d in deals.values() if d["filed"] >= str(since)
    ]
    report["finished"] = datetime.now().isoformat(timespec="seconds")
    save("last_run.json", report)
    return report


def publish() -> str:
    """Send the record, and only the record, to its own branch."""
    folder = config.records_file().parent
    if bad := ledger.verify():
        return f"not sent, the record is damaged: {bad[0]}"

    def git(*args: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run(["git", "-C", str(folder), *args], capture_output=True, encoding="utf-8", check=False)

    if git("branch", "--show-current").stdout.strip() != "records":
        return "not sent: records/ is not on the records branch"
    git("add", "ledger.jsonl")
    if git("diff", "--cached", "--quiet").returncode:
        done = git("commit", "-m", f"Record, {date.today()}", "--", "ledger.jsonl")
        if done.returncode:
            return f"not saved: {done.stderr[-200:]}"
    sent = git("push", "origin", "records")
    return "sent" if sent.returncode == 0 else f"not sent: {sent.stderr[-200:]}"
