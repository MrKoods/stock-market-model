import json

import pytest

from stock_market_model import llm, reader

TEXT = (
    "The Merger Consideration is $36.00 in cash per share. The Outside Date is September 30, 2027. The closing price "
    "on the last trading day before the announcement was $26.10."
)
GOOD = {
    "is_target": True, "consideration": "cash", "cash_per_share": 36.0, "stock_ratio": 0, "stock_issuer": None,
    "acquirer_ticker": None, "unaffected_price": 26.1, "outside_date": "2027-09-30", "announce_date": "2026-11-02",
}  # fmt: skip


def answers(*readings):
    it = iter(readings)
    return lambda prompt, model, timeout: {"result": json.dumps(next(it))}


def test_agreeing_readings_found_in_the_text_are_verified():
    r = reader.read("ABC", "DEFM14A", TEXT, runner=answers(GOOD, GOOD))
    assert r["status"] == "verified" and r["problems"] == []


@pytest.mark.parametrize(
    "a,b,why",
    [
        ({}, {"cash_per_share": 35.0}, "disagree"),
        ({}, {"acquirer_ticker": "EQH"}, "acquirer_ticker"),
        ({"cash_per_share": 37.0}, {"cash_per_share": 37.0}, "not in the filing"),
        ({"is_target": False}, {"is_target": False}, "not the company being bought"),
        # Both finding nothing used to pass as agreement, and code then made up a deadline.
        ({"outside_date": None}, {"outside_date": None}, "no deadline"),
        ({"unaffected_price": None}, {"unaffected_price": None}, "no pre-deal price"),
        ({"consideration": "mixed"}, {"consideration": "mixed"}, "unknown kind"),
    ],
)
def test_anything_doubtful_is_disputed(a, b, why):
    r = reader.read("ABC", "DEFM14A", TEXT, runner=answers(GOOD | a, GOOD | b))
    assert r["status"] == "disputed" and any(why in p for p in r["problems"])


def test_a_disputed_reading_is_kept_as_it_was():
    r = reader.read("ABC", "DEFM14A", TEXT, runner=answers(GOOD, GOOD | {"cash_per_share": 38.0}))
    assert (r["terms"]["cash_per_share"], r["check"]["cash_per_share"]) == (36.0, 38.0)


def test_an_injected_number_both_models_repeat_needs_to_be_in_the_text():
    fooled = GOOD | {"cash_per_share": 99.0}
    r = reader.read("ABC", "DEFM14A", TEXT, runner=answers(fooled, fooled))
    assert r["status"] == "disputed"


def test_an_answer_that_is_not_an_object_is_disputed():
    assert reader.read("ABC", "DEFM14A", TEXT, runner=answers([1], GOOD))["status"] == "disputed"


@pytest.mark.parametrize(
    "value,text,found",
    [
        (1_250_000, "a fee of $1,250,000 payable", True),
        (227_000_000, "a fee of $227 million", True),
        (36.0, "for $36.00.", True),
        (0.5, "0.5 shares", True),
        (12.0, "$112.00 per share", False),
        (12.0, "$12.005 per share", False),
        (250_000, "a fee of $1,250,000", False),
    ],
)
def test_appears(value, text, found):
    assert reader.appears(value, text) is found


def test_excerpt_keeps_the_opening_and_finds_a_deep_deadline():
    text = "OPENING " + "x" * 90_000 + " The Outside Date is June 1, 2027. " + "y" * 90_000
    short = reader.excerpt(text)
    assert short.startswith("OPENING") and "June 1, 2027" in short and len(short) <= reader.MAX_CHARS


def test_the_two_readings_use_different_models():
    seen = []
    reader.read("ABC", "DEFM14A", TEXT, runner=lambda p, m, t: seen.append(m) or {"result": json.dumps(GOOD)})
    assert len(set(seen)) == 2


def test_the_prompt_says_the_filing_is_data():
    assert llm.UNTRUSTED in reader.prompt("ABC", "DEFM14A", TEXT)


def test_a_number_may_be_written_with_extra_zeros_but_not_rounded():
    assert reader.appears(0.95, "0.9500 shares of Tamarack")
    assert reader.appears(1.0, "converted into 1.0000 share of New Parent")
    assert not reader.appears(36.4, "at least 36 days")
    assert not reader.appears(0.9512, "$0.95 in cash")
