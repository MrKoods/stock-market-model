"""Phone alerts and answers, through n8n (workflows/). Off until SMM_ALERT_URL and SMM_ANSWER_URL are set.

n8n only carries messages. What an answer may do is decided here and in `daily.answer`: it can turn one waiting
suggestion into one paper trade, and nothing else.
"""

from __future__ import annotations

from datetime import date
from typing import Any

import requests

from . import config, daily, ledger


def _headers() -> dict[str, str]:
    return {"x-smm-key": config.setting("SMM_N8N_KEY")}


def text_for(s: dict[str, Any]) -> str:
    odd = f"Unusual deal: {s['odd']}\n" if s.get("odd") else ""
    return (
        f"{s['ticker']}: paper trade?\n{odd}"
        f"Price ${s['price']:.2f}, offer ${s['offer']:.2f}, deadline {s['deadline']}\n"
        f"Odds it closes: ours {s['p_ours']:.0%}, market {s['p_market']:.0%}\n"
        f"Expected profit {s['expected']:.1%} after costs, Treasury bills {s['hurdle']:.1%}\n"
        f"{s['filing']}"
    )


def send() -> list[str]:
    """Send every waiting suggestion that hasn't gone out. One that fails is tried again next time."""
    url = config.setting("SMM_ALERT_URL")
    if not url:
        return []
    asked, problems = daily.load("suggestions.json", {}), []
    for key, s in asked.items():
        if s["answer"] != "waiting" or s.get("sent"):
            continue
        try:
            r = requests.post(url, json={"id": key, "text": text_for(s)}, headers=_headers(), timeout=30)
            r.raise_for_status()
            s["sent"] = True
            daily.save("suggestions.json", asked)
        except requests.RequestException as e:
            problems.append(f"{s['ticker']}: alert not sent ({type(e).__name__})")
    return problems


def collect(today: date) -> list[str]:
    """Fetch button presses and apply them. Repeats, unknown ids and anything malformed are ignored."""
    url = config.setting("SMM_ANSWER_URL")
    if not url:
        return []
    try:
        r = requests.get(url, headers=_headers(), timeout=30)
        r.raise_for_status()
        pressed = r.json()["answers"]
    except (requests.RequestException, ValueError, KeyError, TypeError) as e:
        return [f"could not fetch answers ({type(e).__name__})"]
    done = []
    for p in pressed if isinstance(pressed, list) else []:
        if not isinstance(p, dict) or p.get("reply") not in ("yes", "no"):
            continue
        try:
            done.append(f"{p.get('id')}: {daily.answer(str(p.get('id')), p['reply'] == 'yes', today)}")
        except (LookupError, ledger.LedgerError):
            continue  # already answered, expired or not ours
    return done
