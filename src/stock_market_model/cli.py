"""Command line. `smm --help` lists the commands."""

from __future__ import annotations

import argparse
import json
import sys
from datetime import date
from pathlib import Path
from typing import Any

from . import alerts, config, daily, ledger, mcp_server, pipeline, pricing, trace


def demo() -> dict[str, Any]:
    """A real deal with saved AI answers and prices, so it needs no keys and no internet."""
    d = json.loads((config.root() / "data" / "sample" / "atleos.json").read_text(encoding="utf-8"))
    answers = iter([d["reading_a"], d["reading_b"]])
    result = pipeline.assess(
        d["company"], d["form"], d["text"], lambda t: d["prices"].get(t), d["ticker"],
        runner=lambda *_: {"result": json.dumps(next(answers))},
    )  # fmt: skip
    return result | {"source": d["source"], "price_day": d["price_day"]}


def show(r: dict[str, Any]) -> str:
    t = r["terms"]
    day = f" on {r['price_day']}" if "price_day" in r else ""
    lines = [
        f"{r['ticker']}: {t.get('target_name')} bought by {t.get('acquirer_name')}",
        f"Filing: {r['source']}",
    ]
    lines.append(f"Reading: {r['status']} by {' and '.join(r['models'])}")
    lines += [f"  - {p}" for p in r["problems"]]
    if r["status"] == "verified":
        lines.append(f"Deal: {t['consideration'].replace('_', ' ')}, deadline {t['outside_date']}")
    if m := r["market"]:
        lines.append(
            f"Offer is worth ${m['offer']:.2f}. The stock was at ${m['price']:.2f}{day}, "
            f"and ${m['before']:.2f} before the deal."
        )
        lines.append(f"The market's odds that it closes: {m['odds']:.0%}")
    if r["refused"]:
        lines.append(f"No odds: {r['refused']}")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="smm", description="Reads merger filings and works out the market's odds.")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("demo", help="a real deal, offline, no keys needed")
    deal = sub.add_parser("deal", help="read a company's newest merger filing (uses the AI)")
    deal.add_argument("ticker")
    deal.add_argument("--json", action="store_true")
    sub.add_parser("record", help="check the forecast record")
    sub.add_parser("costs", help="what the AI calls cost")
    sub.add_parser("mcp", help="run the read-only tool server")
    old = sub.add_parser("import-old", help="copy in the old project's forecasts, unchanged")
    old.add_argument("csv", type=Path)
    run = sub.add_parser("run", help="the daily run: new filings, forecasts, suggestions, grading")
    run.add_argument("--publish", action="store_true", help="then send the record to its branch")
    sub.add_parser("waiting", help="paper trades waiting for a yes or no")
    sub.add_parser("answers", help="fetch yes/no button presses from the phone")
    say = sub.add_parser("answer", help="say yes or no to a suggested paper trade")
    say.add_argument("id")
    say.add_argument("reply", choices=["yes", "no"])
    settle = sub.add_parser("settle", help="a person decides a deal the code couldn't")
    settle.add_argument("id")
    settle.add_argument("result", choices=["closed", "broke", "void"])
    settle.add_argument("reason", help="why, with a link to the filing")
    args = parser.parse_args(argv)
    try:
        if args.command == "demo":
            print(show(demo()))
        elif args.command == "deal":
            result = pipeline.assess_ticker(args.ticker.upper())
            print(json.dumps(result, indent=1) if args.json else show(result))
        elif args.command == "record":
            status = mcp_server.record_status()
            print(json.dumps(status, indent=1))
            return 0 if status["intact"] else 1
        elif args.command == "costs":
            print(json.dumps(trace.summary(), indent=1))
        elif args.command == "mcp":
            mcp_server.build().run("stdio")
        elif args.command == "run":
            answered = alerts.collect(date.today())
            report = daily.run(date.today()) | {"answered": answered}
            report["problems"] += alerts.send()
            print(json.dumps(report, indent=1))
            sent = daily.publish() if args.publish else "saved here, not published"
            print(f"record: {sent}")
            return 0 if report["record"] == "intact" and (sent == "sent" or not args.publish) else 1
        elif args.command == "waiting":
            print(
                json.dumps(
                    [s for s in daily.load("suggestions.json", {}).values() if s["answer"] == "waiting"], indent=1
                )
            )
        elif args.command == "answers":
            print("\n".join(alerts.collect(date.today())) or "nothing new")
        elif args.command == "answer":
            print(daily.answer(args.id, args.reply == "yes", date.today()))
        elif args.command == "settle":
            ended = {"closed": 1, "broke": 0, "void": None}[args.result]
            print(f"recorded for {daily.settle(args.id, ended, f'by a person: {args.reason}')} forecast(s)")
        elif args.command == "import-old":
            print(f"{ledger.import_old(args.csv)} entries added")
    except (LookupError, RuntimeError, pricing.Refused, ledger.LedgerError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 1
    return 0
