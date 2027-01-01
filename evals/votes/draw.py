"""Draw unseen filings of deals paid in stock, to test the buyer's-vote question.

    python evals/votes/draw.py

Left out: blank-check companies and every company whose filing was used to build, test or fit anything before.
"""

from __future__ import annotations

import csv
import json
import random
import re
import sys
from pathlib import Path

from stock_market_model import config, sec

HERE = Path(__file__).parent
sys.path[:0] = [str(HERE.parent / "real"), str(HERE.parents[1] / "research" / "past_deals")]
import draw as real  # noqa: E402
import read_deals  # noqa: E402

SEED, WANTED = 20270101, 40
FOLDER = config.root() / "data" / "raw" / "votes"
# Does every target share (or some of them) turn into the buyer's shares? Only the opening pages are searched.
STOCK = re.compile(
    r"exchange ratio|shares? of [\w.,&' -]{3,60} (?:common stock|ordinary shares)[^.]{0,80} for each", re.I
)


def main() -> None:
    used = set((HERE.parent / "real" / "used_before.txt").read_text().split())
    with open(HERE.parent / "real" / "filings.csv", encoding="utf-8") as f:
        used |= {row["id"] for row in csv.DictReader(f)}
    used |= {str(d["cik"]) for d in read_deals.chosen()}
    rows = [r for r in real.index() if str(int(r[1])) not in used and r[1] not in used]
    random.Random(SEED).shuffle(rows)
    FOLDER.mkdir(parents=True, exist_ok=True)
    picked: list[list[str]] = []
    seen = 0
    for name, cik, day, path in rows:
        if len(picked) == WANTED:
            break
        if any(int(cik) == p[0] for p in picked) or real.industry(cik) == real.BLANK_CHECK:
            continue
        page = sec.get("https://www.sec.gov/Archives/" + path)
        if page is None:
            continue
        seen += 1
        text = real.main_document(page.content.decode("utf-8", "replace"))
        if STOCK.search(text[:30_000]):
            (FOLDER / f"{int(cik)}.txt").write_text(text, encoding="utf-8")
            picked.append([int(cik), name, day, "https://www.sec.gov/Archives/" + path])
    with open(HERE / "filings.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["id", "company", "filed", "url"])
        w.writerows(picked)
    print(json.dumps({"looked at": seen, "picked": len(picked)}))


if __name__ == "__main__":
    main()
