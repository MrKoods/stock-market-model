"""Draw the real-filing test set at random, before anyone reads the filings.

    python evals/real/draw.py

Source: every merger proxy (DEFM14A) in SEC's own index, 2005 to 2026. Blank-check companies are skipped, and so is any
company whose filing was used while the reader was being built. Texts go to data/raw/real (not uploaded); the list of
filings goes to filings.csv.
"""

from __future__ import annotations

import csv
import gzip
import json
import random
import re
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from stock_market_model import config, sec

HERE = Path(__file__).parent
SEED, WANTED = 20261229, 70
BLANK_CHECK = "6770"
FIRST_YEAR, LAST_YEAR = 2005, 2026


def index() -> list[list[str]]:
    """[company, cik, date, path] for every DEFM14A."""
    cache = config.root() / "data" / "raw" / "defm14a.json"
    if cache.exists():
        rows: list[list[str]] = json.loads(cache.read_text(encoding="utf-8"))
        return rows
    rows = []
    for year in range(FIRST_YEAR, LAST_YEAR + 1):
        for quarter in range(1, 5):
            r = sec.get(f"https://www.sec.gov/Archives/edgar/full-index/{year}/QTR{quarter}/form.gz")
            if r is None:
                raise RuntimeError(f"no index for {year} Q{quarter}")
            for line in gzip.decompress(r.content).decode("latin-1").splitlines():
                if m := re.match(r"DEFM14A\s+(.*?)\s{2,}(\d+)\s+(\d{4}-\d\d-\d\d)\s+(\S+)", line):
                    rows.append(list(m.groups()))
    cache.parent.mkdir(parents=True, exist_ok=True)
    cache.write_text(json.dumps(rows), encoding="utf-8")
    return rows


def industry(cik: str) -> str:
    r = sec.get(f"https://data.sec.gov/submissions/CIK{int(cik):010d}.json")
    return str(r.json().get("sic") or "") if r else ""


def main_document(submission: str) -> str:
    """The proxy itself, out of the file that bundles it with its exhibits."""
    m = re.search(r"(?s)<TYPE>DEFM14A.*?<TEXT>(.*?)</TEXT>", submission)
    return sec.to_text(m.group(1) if m else submission)


def main() -> None:
    used = set((HERE / "used_before.txt").read_text().split())
    rows = [r for r in index() if r[1] not in used]
    random.Random(SEED).shuffle(rows)
    picked: list[list[str]] = []
    companies: set[str] = set()
    for r in rows:
        if r[1] not in companies and industry(r[1]) != BLANK_CHECK:
            picked.append(r)
            companies.add(r[1])
        if len(picked) == WANTED:
            break
    folder = config.root() / "data" / "raw" / "real"
    folder.mkdir(parents=True, exist_ok=True)

    def save(r: list[str]) -> None:
        got = sec.get("https://www.sec.gov/Archives/" + r[3])
        if got is None:
            raise RuntimeError(f"missing filing: {r}")
        text = main_document(got.content.decode("utf-8", "replace"))
        (folder / f"{int(r[1])}.txt").write_text(text, encoding="utf-8")

    with ThreadPoolExecutor(4) as pool:
        list(pool.map(save, picked))
    with open(HERE / "filings.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["id", "company", "filed", "url"])
        w.writerows([int(cik), name, day, "https://www.sec.gov/Archives/" + path] for name, cik, day, path in picked)


if __name__ == "__main__":
    main()
