"""The forecast record: one JSON line per entry, only ever added to.

Each entry holds the fingerprint (hash) of the entry before it, so changing, removing or reordering anything
breaks every later link. A void or an outcome is a new entry, never an edit.

What this proves, and what it doesn't: `verify` catches any change that doesn't rebuild the whole chain. The owner
could still rebuild it. Proof against that needs the latest hash stamped by an outside time service, which is planned
for when live forecasts restart (docs/decisions.md).
"""

from __future__ import annotations

import csv
import hashlib
import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from . import config

START = "0" * 64
CLOSING = ("void", "outcome")
# The columns the old project fingerprinted, in case an imported row is ever questioned.
OLD_COLUMNS = (
    "forecast_id", "desk", "event_id", "ticker", "question", "made_utc", "event_utc", "resolve_by", "p_model",
    "p_market", "p_history", "p_base", "model", "prompt_version", "inputs_sha256", "rationale", "extra",
)  # fmt: skip


class LedgerError(ValueError):
    pass


def now() -> str:
    return datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def digest(obj: Any) -> str:
    return hashlib.sha256(json.dumps(obj, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


def old_digest(row: dict[str, str]) -> str:
    """The old project's row fingerprint, recomputed exactly the way it was written."""
    return hashlib.sha256(json.dumps({k: row[k] for k in OLD_COLUMNS}, sort_keys=True).encode()).hexdigest()


def read(path: Path | None = None) -> list[dict[str, Any]]:
    path = path or config.records_file()
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def _append(new: list[tuple[str, dict[str, Any]]], path: Path | None) -> None:
    path = path or config.records_file()
    entries = read(path)
    if bad := check(entries):
        raise LedgerError(f"the record is damaged, nothing was added: {bad[0]}")
    lines = []
    for kind, body in new:
        entry = {"seq": len(entries), "type": kind, "time": now(), "body": body,
                 "prev": entries[-1]["hash"] if entries else START}  # fmt: skip
        entry["hash"] = digest(entry)
        entries.append(entry)
        lines.append(json.dumps(entry, ensure_ascii=False, sort_keys=True) + "\n")
    if bad := check(entries):
        raise LedgerError(bad[0])
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "a", encoding="utf-8", newline="\n") as f:
        f.writelines(lines)


def add_forecast(body: dict[str, Any], path: Path | None = None) -> None:
    """`body` needs id, ticker, question, p_model, p_market and event_utc. Late or repeated forecasts are refused."""
    _append([("forecast", {**body, "made_utc": now()})], path)


def close(forecast_id: str, outcome: int | None, reason: str, path: Path | None = None) -> None:
    """Grade a forecast (1 = it happened, 0 = it didn't) or void it (None). Once."""
    if outcome is None:
        _append([("void", {"id": forecast_id, "reason": reason})], path)
    else:
        _append([("outcome", {"id": forecast_id, "outcome": int(outcome), "reason": reason})], path)


def paper_trade(forecast_id: str, body: dict[str, Any], path: Path | None = None) -> None:
    """The owner said yes: a pretend purchase, tied to an open forecast. Once per forecast."""
    _append([("paper_trade", {**body, "id": forecast_id})], path)


def check(entries: list[dict[str, Any]]) -> list[str]:
    """Every problem in the record. Empty means clean."""
    bad: list[str] = []
    prev, is_open = START, {}
    traded = set()
    for i, e in enumerate(entries):
        where = f"entry {i}"
        if e["seq"] != i or e["prev"] != prev:
            bad.append(f"{where}: the chain is broken")
        if digest({k: v for k, v in e.items() if k != "hash"}) != e["hash"]:
            bad.append(f"{where}: changed after it was written")
        prev, body = e["hash"], e["body"]
        fid = body.get("id")
        if e["type"] in ("forecast", "imported_forecast"):
            if fid in is_open:
                bad.append(f"{where}: forecast {fid} is repeated")
            is_open[fid] = True
            if not body["made_utc"] < body["event_utc"]:
                bad.append(f"{where}: forecast {fid} was not made before its event")
            if not all(0 < float(body[p]) < 1 for p in ("p_model", "p_market")):
                bad.append(f"{where}: odds must be between 0 and 1")
            if e["type"] == "imported_forecast" and old_digest(body["original"]) != body["original"]["row_sha256"]:
                bad.append(f"{where}: imported row {fid} differs from the original")
        elif e["type"] in CLOSING:
            if not is_open.get(fid):
                bad.append(f"{where}: forecast {fid} is unknown or already closed")
            is_open[fid] = False
            if e["type"] == "outcome" and body["outcome"] not in (0, 1):
                bad.append(f"{where}: an outcome must be 0 or 1")
        elif e["type"] == "paper_trade":
            if not is_open.get(fid) or fid in traded:
                bad.append(f"{where}: a paper trade needs an open forecast, and only one is allowed")
            traded.add(fid)
        else:
            bad.append(f"{where}: unknown type {e['type']!r}")
    return bad


def verify(path: Path | None = None) -> list[str]:
    return check(read(path))


def forecasts(path: Path | None = None) -> list[dict[str, Any]]:
    """Each forecast with its current state: open, void or graded."""
    out: dict[str, dict[str, Any]] = {}
    for e in read(path):
        body = e["body"]
        if e["type"] in CLOSING:
            out[body["id"]] |= {"status": "void" if e["type"] == "void" else "graded", "reason": body["reason"],
                                "outcome": body.get("outcome")}  # fmt: skip
        elif e["type"] == "paper_trade":
            out[body["id"]]["paper_trade"] = {k: v for k, v in body.items() if k != "id"}
        else:
            shown = {k: v for k, v in body.items() if k != "original"}
            out[body["id"]] = shown | {"status": "open", "outcome": None, "imported": "original" in body}
    return list(out.values())


def import_old(csv_path: Path, path: Path | None = None) -> int:
    """Copy the old project's forecasts in, unchanged. Safe to run again: it adds only what is new."""
    have = {f["id"]: f["status"] for f in forecasts(path)}
    new: list[tuple[str, dict[str, Any]]] = []
    with open(csv_path, newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            fid = row["forecast_id"]
            if fid not in have:
                keep = ("ticker", "question", "made_utc", "event_utc", "p_model", "p_market")
                original = {k: row[k] for k in (*OLD_COLUMNS, "row_sha256")}
                new.append(("imported_forecast", {"id": fid, **{k: row[k] for k in keep}, "original": original}))
            if row["status"] != "open" and have.get(fid, "open") == "open":
                body: dict[str, Any] = {
                    "id": fid,
                    "reason": row["resolution"],
                    "closed_utc": row["resolved_utc"],
                }
                if row["status"] == "void":
                    new.append(("void", body))
                else:
                    new.append(("outcome", {**body, "outcome": int(row["outcome"])}))
    if new:
        _append(new, path)
    return len(new)
