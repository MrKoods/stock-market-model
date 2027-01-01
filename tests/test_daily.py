"""The daily run with every outside service replaced: no network and no AI."""

from datetime import date, timedelta

import numpy as np
import pytest

from stock_market_model import alerts, daily, ledger, llm, market, odds, prices, sec, trade
from stock_market_model.cli import main
from stock_market_model.sec import Filing

TODAY = date(2027, 1, 4)
TERMS = {
    "is_target": True, "consideration": "cash", "cash_per_share": 50, "stock_ratio": 0, "price_before_announcement": 40,
    "outside_date": "2027-07-01", "acquirer_name": "Birch Holdings", "signed_date": "2026-11-16",
    "financing_condition": False,
}  # fmt: skip


def flat(n, constant, slope):
    weights = np.zeros(n + 1)
    weights[0], weights[1] = constant, slope
    return odds.Model(np.zeros(n), np.ones(n), weights, 1.0)


@pytest.fixture
def world(monkeypatch):
    """One new filing. The stock trades at 48 against a 50 offer, and our odds are above the market's."""
    filing = Filing("ABC", 1, "DEFM14A", TODAY, "", "https://www.sec.gov/Archives/edgar/data/1/0001-27-000001.txt")
    monkeypatch.setattr(sec, "new_filings", lambda form, after, until: [filing])
    monkeypatch.setattr(sec, "get", lambda url: type("R", (), {"content": b"text"})())
    monkeypatch.setattr(sec, "filings", lambda *a: [])
    monkeypatch.setattr(prices, "last_close", lambda t: 48.0)
    past = [(date(2026, 11, 13), 39.5), (date(2026, 11, 16), 40.0), (date(2026, 11, 17), 47.5)]
    monkeypatch.setattr(prices, "closes", lambda *a: past)
    monkeypatch.setattr(market, "conditions", lambda signed, on: market.Conditions(0.04, 1.0, 1.6))
    monkeypatch.setattr(
        daily.pipeline.reader, "read",
        lambda *a, **k: {"status": "verified", "problems": [], "terms": TERMS, "check": TERMS, "sources": {}},
    )  # fmt: skip
    (daily.config.root() / "data").mkdir(exist_ok=True)
    odds.store("test-model", flat(1, 0, 1), flat(len(odds.FACTS), 2, 1))


def go(day=TODAY):
    return daily.run(day, bill_rate=lambda: 0.04)


def test_a_new_deal_is_read_forecast_and_suggested_once(world):
    first = go()
    assert first["new"] == 1 and first["record"] == "intact" and len(first["waiting"]) == 1
    again = go()
    assert again["new"] == 0 and len(ledger.forecasts()) == 1 and len(again["waiting"]) == 1


def test_without_a_fitted_model_nothing_is_forecast(world):
    (daily.config.root() / "data" / "odds_model.json").unlink()
    assert go()["waiting"] == [] and ledger.forecasts() == []


def test_yes_records_one_paper_trade_and_no_order(world):
    key = go()["waiting"][0]["id"]
    assert daily.answer(key, True, TODAY) == "yes"
    assert ledger.forecasts()[0]["paper_trade"]["price"] == 48.0 and ledger.verify() == []
    with pytest.raises(LookupError):
        daily.answer(key, True, TODAY)


def test_a_late_answer_does_not_trade(world):
    key = go()["waiting"][0]["id"]
    assert daily.answer(key, True, TODAY + timedelta(days=4)) == "expired"
    assert "paper_trade" not in ledger.forecasts()[0]


def test_a_failing_filing_is_tried_three_times_then_left(world, monkeypatch):
    calls = []

    def broken(*a, **k):
        calls.append(1)
        raise llm.LLMError("no answer")

    monkeypatch.setattr(daily.pipeline.reader, "read", broken)
    for _ in range(5):
        report = go()
    assert len(calls) == 3 and report["record"] == "intact"


def test_a_finished_deal_is_graded(world, monkeypatch):
    go()
    eight_k = Filing("ABC", 1, "8-K", TODAY, "2.01,9.01", "https://www.sec.gov/x")
    monkeypatch.setattr(sec, "filings", lambda *a: [eight_k])
    monkeypatch.setattr(sec, "text_of", lambda url: "Birch Holdings completed the previously announced merger.")
    assert "graded 1" in go()["graded"][0] and ledger.forecasts()[0]["outcome"] == 1


def test_a_vanished_ticker_is_not_taken_as_proof(world, monkeypatch):
    go()

    def gone(*a):
        raise LookupError

    monkeypatch.setattr(sec, "filings", gone)
    assert "a person should check" in go()["graded"][0] and ledger.forecasts()[0]["status"] == "open"


@pytest.mark.parametrize(
    "change,why",
    [
        ({"kind": "stock"}, "not a cash deal"),
        ({"p_ours": 0.8}, "not clearly better"),
        ({"p_ours": 0.81}, "not clearly better"),
        ({"price": 49.9}, "Treasury"),
        ({}, ""),
    ],
)
def test_the_trade_rule(change, why):
    deal = {"kind": "cash", "price": 48.0, "offer": 50.0, "before": 40.0, "p_ours": 0.98, "p_market": 0.8}
    idea = trade.weigh(**(deal | change), today=TODAY, deadline=date(2027, 7, 1), bill_rate=0.04)
    assert why in idea.why and idea.suggested is (why == "")


def test_a_paper_trade_needs_an_open_forecast():
    with pytest.raises(ledger.LedgerError):
        ledger.paper_trade("nope", {"price": 1})
    assert ledger.read() == []


class Reply:
    def __init__(self, body):
        self.body = body

    def raise_for_status(self):
        pass

    def json(self):
        return self.body


def test_an_alert_goes_out_once_and_a_button_press_counts_once(world, monkeypatch):
    sent = []
    monkeypatch.setenv("SMM_ALERT_URL", "http://n8n/alert")
    monkeypatch.setenv("SMM_ANSWER_URL", "http://n8n/answers")
    monkeypatch.setattr(alerts.requests, "post", lambda url, json, **k: sent.append(json) or Reply({}))
    key = go()["waiting"][0]["id"]
    alerts.send()
    alerts.send()
    assert len(sent) == 1 and sent[0]["id"] == key and "ours" in sent[0]["text"]
    pressed = [
        {"id": key, "reply": "yes"},
        {"id": key, "reply": "no"},
        {"id": "9", "reply": "yes"},
        "junk",
        {"id": key},
    ]
    monkeypatch.setattr(alerts.requests, "get", lambda url, **k: Reply({"answers": pressed}))
    assert alerts.collect(TODAY) == [f"{key}: yes"]
    assert alerts.collect(TODAY) == [] and ledger.verify() == []


def test_n8n_being_down_is_reported_and_the_alert_waits(world, monkeypatch):
    def down(*a, **k):
        raise alerts.requests.ConnectionError

    monkeypatch.setenv("SMM_ALERT_URL", "http://n8n/alert")
    monkeypatch.setenv("SMM_ANSWER_URL", "http://n8n/answers")
    monkeypatch.setattr(alerts.requests, "post", down)
    monkeypatch.setattr(alerts.requests, "get", down)
    go()
    assert "not sent" in alerts.send()[0] and "could not fetch" in alerts.collect(TODAY)[0]
    assert not next(iter(daily.load("suggestions.json", {}).values())).get("sent")


def test_an_old_price_is_never_used_for_a_later_forecast(world, monkeypatch):
    model = daily.config.root() / "data" / "odds_model.json"
    saved = model.read_text(encoding="utf-8")
    model.unlink()
    go()
    model.write_text(saved, encoding="utf-8")
    monkeypatch.setattr(prices, "last_close", lambda t: 49.0)
    go(TODAY + timedelta(days=3))
    assert ledger.forecasts()[0]["p_market_raw"] == 0.9


def test_a_price_from_earlier_the_same_day_is_fetched_again(world, monkeypatch):
    model = daily.config.root() / "data" / "odds_model.json"
    saved = model.read_text(encoding="utf-8")
    model.unlink()
    go()  # a morning run: priced, but no forecast
    model.write_text(saved, encoding="utf-8")
    monkeypatch.setattr(prices, "last_close", lambda t: 46.0)
    go()
    assert ledger.forecasts()[0]["p_market_raw"] == pytest.approx(0.6)


def test_no_bill_rate_stops_forecasts_but_not_the_run(world):
    def down():
        raise RuntimeError("no Treasury bill rate")

    report = daily.run(TODAY, bill_rate=down)
    assert "no forecasts today" in report["problems"][0] and ledger.forecasts() == []
    assert len(go()["waiting"]) == 1


def test_a_run_that_stopped_after_recording_does_not_repeat_the_forecast(world):
    key = go()["waiting"][0]["id"]
    daily.save("suggestions.json", {})  # lost before it was written down
    assert key in daily.load("deals.json", {})
    assert go()["problems"] == [] and len(ledger.forecasts()) == 1


def test_a_person_can_settle_an_unclear_deal(world):
    key = go()["waiting"][0]["id"]
    assert main(["settle", key, "broke", "https://www.sec.gov/x"]) == 0
    assert ledger.forecasts()[0]["outcome"] == 0 and ledger.verify() == []


def test_a_pre_deal_price_from_the_wrong_day_stops_the_forecast(world, monkeypatch):
    shifted = [(date(2026, 11, 13), 40.0), (date(2026, 11, 16), 42.0), (date(2026, 11, 17), 47.5)]
    monkeypatch.setattr(prices, "closes", lambda *a: shifted)
    report = go()
    assert ledger.forecasts() == [] and "closed at 42.00" in report["today"][0]["why"]


def test_a_stock_deal_gets_the_vote_question(world, monkeypatch):
    terms = TERMS | {"consideration": "stock", "cash_per_share": 0, "stock_ratio": 1, "stock_issuer": "acquirer",
                     "acquirer_ticker": "BRCH"}  # fmt: skip
    monkeypatch.setattr(prices, "last_close", lambda t: 50.0 if t == "BRCH" else 48.0)
    got = {"status": "verified", "problems": [], "check": terms, "sources": {}}
    monkeypatch.setattr(daily.reader, "read", lambda *a, **k: got | {"terms": dict(terms)})
    monkeypatch.setattr(daily.reader, "buyer_vote", lambda text, buyer: None)
    report = go()
    assert ledger.forecasts() == [] and report["problems"] == [] and "must vote" in report["today"][0]["why"]


@pytest.fixture
def clock(monkeypatch):
    """Forecasts are stamped with the pretend day, not today's date."""

    def at(day):
        monkeypatch.setattr(ledger, "now", lambda: f"{day}T23:00:00Z")
        return go(day)

    return at


def quiet():
    """Our odds equal the market's, so nothing is ever suggested."""
    odds.store("test-model", flat(1, 0, 1), flat(len(odds.FACTS), 0, 1))


def test_odds_are_updated_only_when_they_move_or_a_month_passes(world, clock, monkeypatch):
    quiet()
    clock(TODAY)
    clock(TODAY + timedelta(days=1))
    assert len(ledger.forecasts()) == 1
    monkeypatch.setattr(prices, "last_close", lambda t: 47.0)
    clock(TODAY + timedelta(days=2))
    first, second = ledger.forecasts()
    assert second["deal"] == first["id"] and second["update"] and second["p_market"] < first["p_market"] - 0.02
    clock(TODAY + timedelta(days=31))
    assert len(ledger.forecasts()) == 2
    clock(TODAY + timedelta(days=32))
    assert len(ledger.forecasts()) == 3 and ledger.verify() == []


def test_every_forecast_of_a_deal_is_graded_and_none_follows_the_news(world, clock, monkeypatch):
    quiet()
    clock(TODAY)
    monkeypatch.setattr(prices, "last_close", lambda t: 46.0)
    clock(TODAY + timedelta(days=2))
    # It closed on the day of the update, and the filing is found a day later.
    eight_k = Filing("ABC", 1, "8-K", TODAY + timedelta(days=1), "2.01,9.01", "https://www.sec.gov/x")
    monkeypatch.setattr(sec, "filings", lambda *a: [eight_k])
    monkeypatch.setattr(sec, "text_of", lambda url: "Birch Holdings completed the previously announced merger.")
    monkeypatch.setattr(prices, "last_close", lambda t: 49.9)
    clock(TODAY + timedelta(days=3))
    clock(TODAY + timedelta(days=4))
    assert [f["outcome"] for f in ledger.forecasts()] == [1, 1]


def test_sec_being_down_stops_updates_but_not_the_run(world, clock, monkeypatch):
    quiet()
    clock(TODAY)

    def down(*a):
        raise RuntimeError("SEC did not answer")

    monkeypatch.setattr(sec, "filings", down)
    monkeypatch.setattr(prices, "last_close", lambda t: 45.0)
    report = clock(TODAY + timedelta(days=2))
    assert len(ledger.forecasts()) == 1 and "not checked today" in report["graded"][0]


@pytest.mark.parametrize("agrees,forecasts", [(True, 1), (False, 0)])
def test_a_strange_price_needs_a_third_reading(world, monkeypatch, agrees, forecasts):
    asked = []
    monkeypatch.setattr(prices, "last_close", lambda t: 41.0)  # the market gives it 10%
    monkeypatch.setattr(daily.reader, "confirm", lambda *a: asked.append(1) or ([] if agrees else ["offer differs"]))
    for _ in range(2):
        report = go()
    assert len(asked) == 1 and len(ledger.forecasts()) == forecasts
    assert agrees or "did not agree" in report["today"][0]["why"]
    assert not agrees or "held for review" in ledger.forecasts()[0]["odd"]


def test_a_deal_already_bought_is_not_suggested_again(world, clock, monkeypatch):
    key = clock(TODAY)["waiting"][0]["id"]
    daily.answer(key, True, TODAY)
    monkeypatch.setattr(prices, "last_close", lambda t: 47.0)
    assert clock(TODAY + timedelta(days=2))["waiting"] == [] and len(ledger.forecasts()) == 2


def test_a_person_settles_every_forecast_of_a_deal(world, clock, monkeypatch):
    quiet()
    clock(TODAY)
    monkeypatch.setattr(prices, "last_close", lambda t: 46.0)
    clock(TODAY + timedelta(days=2))
    assert main(["settle", ledger.forecasts()[1]["id"], "broke", "https://www.sec.gov/x"]) == 0
    assert [f["outcome"] for f in ledger.forecasts()] == [0, 0]


def test_a_disputed_filing_says_what_the_readers_disagreed_on(world, monkeypatch):
    got = {"status": "disputed", "problems": ["no deadline found"], "terms": TERMS, "check": TERMS, "sources": {}}
    monkeypatch.setattr(daily.pipeline.reader, "read", lambda *a, **k: got)
    assert go()["today"][0]["why"] == "no deadline found"
