"""SEC EDGAR: find merger filings and turn them into text. Free and public; at most 8 requests a second."""

from __future__ import annotations

import html
import re
import threading
import time
from dataclasses import dataclass
from datetime import date

import requests

from . import config

MERGER_FORMS = ("DEFM14A", "PREM14A", "DEFM14C", "PREM14C", "SC 14D9")
GAP_SECONDS = 1 / 8  # SEC's limit is 10 a second

_lock = threading.Lock()
_next = 0.0


@dataclass(frozen=True)
class Filing:
    ticker: str
    cik: int
    form: str
    filed: date
    items: str  # 8-K item codes, e.g. "2.01,9.01"
    url: str


def get(url: str, tries: int = 5) -> requests.Response | None:
    """A polite GET. Missing pages return None; busy answers are retried with growing waits."""
    global _next
    agent = config.setting("SEC_EDGAR_USER_AGENT")
    if not agent:
        raise RuntimeError("Set SEC_EDGAR_USER_AGENT in .env: SEC requires a contact name and email")
    for attempt in range(tries):
        with _lock:
            wait = _next - time.monotonic()
            _next = max(_next, time.monotonic()) + GAP_SECONDS
        time.sleep(max(0.0, wait))
        try:
            r = requests.get(url, headers={"User-Agent": agent}, timeout=30)
        except requests.RequestException:
            time.sleep(2**attempt)
            continue
        if r.status_code == 404:
            return None
        if r.status_code in (403, 429, 500, 502, 503, 504):
            time.sleep(2 ** (attempt + 1))
            continue
        r.raise_for_status()
        return r
    raise RuntimeError(f"SEC did not answer after {tries} tries: {url}")


def to_text(raw: bytes | str) -> str:
    s = raw.decode("utf-8", "replace") if isinstance(raw, bytes) else raw
    s = re.sub(r"(?is)<(script|style|head|ix:header)\b[^>]*>.*?</\1>", " ", s)
    s = re.sub(r"(?is)<div[^>]*display:\s*none[^>]*>.*?</div>", " ", s)
    s = re.sub(r"(?i)<br\s*/?>|</(p|div|tr|li|h\d)>", "\n", s)
    s = html.unescape(re.sub(r"(?s)<[^>]+>", " ", s)).replace("\xa0", " ")
    s = re.sub(r"[ \t\r\f\v]+", " ", s)
    return re.sub(r"\n\s*\n+", "\n", s).strip()


def text_of(url: str) -> str:
    if not url.startswith("https://www.sec.gov/"):
        raise ValueError("only sec.gov addresses are read")
    r = get(url)
    return to_text(r.content) if r is not None else ""


def cik_of(ticker: str) -> int:
    r = get("https://www.sec.gov/files/company_tickers.json")
    want = ticker.upper().replace(".", "-")
    for row in (r.json() if r else {}).values():
        if row["ticker"].upper() == want:
            return int(row["cik_str"])
    raise LookupError(f"SEC has no company with ticker {ticker} (it may no longer trade)")


def filings(ticker: str, cik: int | None = None) -> list[Filing]:
    """A company's recent filings, newest first. SEC drops a ticker once the company is bought, but keeps its number."""
    cik = cik or cik_of(ticker)
    r = get(f"https://data.sec.gov/submissions/CIK{cik:010d}.json")
    if r is None:
        return []
    f = r.json()["filings"]["recent"]
    base = f"https://www.sec.gov/Archives/edgar/data/{cik}"
    rows = zip(f["form"], f["filingDate"], f["items"], f["accessionNumber"], f["primaryDocument"], strict=True)
    return [
        Filing(ticker.upper(), cik, form, date.fromisoformat(day), items, f"{base}/{acc.replace('-', '')}/{doc}")
        for form, day, items, acc, doc in rows
    ]


def new_filings(form: str, after: date, until: date) -> list[Filing]:
    """Every filing of one form, by any company, filed after one day and up to another. From SEC's daily lists."""
    r = get("https://www.sec.gov/files/company_tickers.json")
    ticker_of: dict[int, str] = {}
    for row in (r.json() if r else {}).values():
        ticker_of.setdefault(int(row["cik_str"]), row["ticker"])  # a company's main share class comes first
    out = []
    for year, quarter in sorted({(d.year, (d.month - 1) // 3 + 1) for d in (after, until)}):
        folder = f"https://www.sec.gov/Archives/edgar/daily-index/{year}/QTR{quarter}/"
        listing = get(folder + "index.json")
        for item in listing.json()["directory"]["item"] if listing else []:
            m = re.fullmatch(r"form\.(\d{8})\.idx", item["name"])
            if not m or not after < date.fromisoformat(m[1]) <= until:
                continue
            page = get(folder + item["name"])
            for line in page.text.splitlines() if page else []:
                hit = re.match(rf"{re.escape(form)}\s{{2,}}.*?\s{{2,}}(\d+)\s+(\d{{8}})\s+(\S+)", line)
                if hit:
                    cik = int(hit[1])
                    url = "https://www.sec.gov/Archives/" + hit[3]
                    out.append(Filing(ticker_of.get(cik, ""), cik, form, date.fromisoformat(hit[2]), "", url))
    return out


def main_document(submission: str, form: str) -> str:
    """The document itself, out of the file that bundles it with its exhibits."""
    m = re.search(rf"(?s)<TYPE>{re.escape(form)}.*?<TEXT>(.*?)</TEXT>", submission)
    return to_text(m[1] if m else submission)


def merger_filing(ticker: str) -> Filing | None:
    """The newest merger document this company filed."""
    return next((f for f in filings(ticker) if f.form in MERGER_FORMS), None)
