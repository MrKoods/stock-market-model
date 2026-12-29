import csv
import json

import pytest

from stock_market_model import config, ledger

F = {"id": "a", "ticker": "ABC", "question": "closes", "p_model": 0.9, "p_market": 0.8,
     "event_utc": "2999-01-01T00:00:00Z"}  # fmt: skip


def rewrite(change):
    path = config.records_file()
    rows = [json.loads(x) for x in path.read_text(encoding="utf-8").splitlines()]
    change(rows)
    path.write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")


def test_forecast_then_outcome():
    ledger.add_forecast(F)
    ledger.close("a", 1, "8-K says it closed")
    (f,) = ledger.forecasts()
    assert (f["status"], f["outcome"]) == ("graded", 1) and ledger.verify() == []


def test_a_late_forecast_is_refused():
    with pytest.raises(ledger.LedgerError, match="before its event"):
        ledger.add_forecast(F | {"event_utc": "2020-01-01T00:00:00Z"})
    assert ledger.read() == []


def test_a_repeat_and_certain_odds_are_refused():
    ledger.add_forecast(F)
    with pytest.raises(ledger.LedgerError, match="repeated"):
        ledger.add_forecast(F | {"p_model": 0.5})
    with pytest.raises(ledger.LedgerError, match="between 0 and 1"):
        ledger.add_forecast(F | {"id": "b", "p_model": 1.0})


def test_a_forecast_closes_once():
    ledger.add_forecast(F)
    ledger.close("a", None, "wrong price")
    with pytest.raises(ledger.LedgerError, match="already closed"):
        ledger.close("a", 1, "changed my mind")


@pytest.mark.parametrize(
    "change",
    [
        lambda rows: rows[0]["body"].update(p_model=0.99),
        lambda rows: rows.pop(1),
        lambda rows: rows.reverse(),
    ],
    ids=["edited", "removed", "reordered"],
)
def test_tampering_is_caught_and_blocks_new_entries(change):
    for i in "abc":
        ledger.add_forecast(F | {"id": i})
    rewrite(change)
    assert ledger.verify()
    with pytest.raises(ledger.LedgerError, match="damaged"):
        ledger.add_forecast(F | {"id": "z"})


def old_csv(path, status="open", outcome="", resolution=""):
    row = {k: "" for k in ledger.OLD_COLUMNS} | {
        "forecast_id": "old1", "desk": "deals", "ticker": "ABC", "made_utc": "2026-12-26T00:00:00Z",
        "event_utc": "2026-12-28T00:00:00Z", "p_model": "0.9500", "p_market": "0.9900",
        "rationale": "Brink\u2019s"}  # fmt: skip
    row["row_sha256"] = ledger.old_digest(row)
    row |= {
        "status": status,
        "outcome": outcome,
        "resolved_utc": "2026-12-28T00:00:00Z",
        "resolution": resolution,
    }
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(row))
        w.writeheader()
        w.writerow(row)
    return path


def test_old_forecasts_come_over_unchanged_and_only_once(tmp_path):
    f = tmp_path / "old.csv"
    assert ledger.import_old(old_csv(f)) == 1
    assert ledger.import_old(f) == 0
    assert ledger.import_old(old_csv(f, "void", resolution="wrong deadline")) == 1  # closed since the last copy
    (row,) = ledger.forecasts()
    assert (row["p_model"], row["status"], row["reason"]) == ("0.9500", "void", "wrong deadline")
    assert ledger.verify() == []


def test_an_altered_old_forecast_is_refused(tmp_path):
    f = old_csv(tmp_path / "old.csv")
    f.write_text(f.read_text(encoding="utf-8").replace("0.9500", "0.5000"), encoding="utf-8")
    with pytest.raises(ledger.LedgerError, match="differs from the original"):
        ledger.import_old(f)
