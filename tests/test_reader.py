import json

import pytest

from stock_market_model import llm, reader

TEXT = (
    "The Merger Consideration is $36.00 in cash per share. The Outside Date is September 30, 2027. The closing price "
    "on the last trading day before the announcement was $26.10."
)
GOOD = {
    "is_target": True, "consideration": "cash", "cash_per_share": 36.0, "stock_ratio": 0, "stock_issuer": None,
    "acquirer_ticker": None, "price_before_announcement": 26.1, "unaffected_price": None, "premium_percent": None,
    "outside_date": "2027-09-30", "signed_date": "2026-11-02",
    "quotes": {
        "cash_per_share": "The Merger Consideration is $36.00 in cash per share.",
        "before": "last trading day before the announcement was $26.10",
        "outside_date": "The Outside Date is September 30, 2027.",
    },
}  # fmt: skip


def answers(*readings):
    it = iter(readings)
    return lambda prompt, model, timeout: {"result": json.dumps(next(it, {}))}


def test_agreeing_readings_found_in_the_text_are_verified():
    r = reader.read("ABC", "DEFM14A", TEXT, runner=answers(GOOD, GOOD))
    assert r["status"] == "verified" and r["problems"] == []


@pytest.mark.parametrize(
    "a,b,why",
    [
        ({}, {"cash_per_share": 35.0}, "disagree"),
        ({}, {"stock_issuer": "acquirer"}, "stock_issuer"),
        ({"cash_per_share": 37.0}, {"cash_per_share": 37.0}, "not in the filing"),
        ({"is_target": False}, {"is_target": False}, "not the company being bought"),
        # Both finding nothing used to pass as agreement, and code then made up a deadline.
        ({"outside_date": None}, {"outside_date": None}, "no deadline"),
        ({"price_before_announcement": None}, {"price_before_announcement": None}, "no pre-deal price"),
        # One reader saw a leak and the other did not (the Penumbra mistake).
        ({}, {"unaffected_price": 24.0}, "pre-deal price"),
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


def test_a_fact_needs_an_exact_quote_that_contains_it():
    wrong = GOOD | {
        "quotes": GOOD["quotes"] | {"outside_date": "The Merger Consideration is $36.00 in cash per share."}
    }
    invented = GOOD | {"quotes": GOOD["quotes"] | {"outside_date": "The deadline shall be September 30, 2027."}}
    r = reader.read("ABC", "DEFM14A", TEXT, runner=answers(wrong, invented))
    assert r["problems"] == ["outside_date: no exact quote backs it"]
    r = reader.read("ABC", "DEFM14A", TEXT, runner=answers(wrong, GOOD))  # one good quote is enough
    assert r["status"] == "verified" and r["sources"]["outside_date"] == GOOD["quotes"]["outside_date"]


@pytest.mark.parametrize("quotes", [None, "text", {"outside_date": 5}])
def test_malformed_quotes_are_disputed_not_a_crash(quotes):
    bad = GOOD | {"quotes": quotes}
    assert reader.read("ABC", "DEFM14A", TEXT, runner=answers(bad, bad))["status"] == "disputed"


def test_a_stated_premium_is_enough_for_a_cash_deal():
    text = TEXT.replace("$26.10", "a premium of approximately 47.1% to that close")
    quotes = GOOD["quotes"] | {"before": "a premium of approximately 47.1% to that close"}
    says = GOOD | {"price_before_announcement": None, "premium_percent": 47.1, "quotes": quotes}
    r = reader.read("ABC", "DEFM14A", text, runner=answers(says, says))
    assert r["status"] == "verified"


def test_prices_printed_in_the_filing_are_kept_only_when_both_agree():
    text = TEXT + " On December 1, 2026, the latest practicable date, the stock closed at $34.90."
    seen = GOOD | {"recent_price": 34.9, "recent_price_date": "2026-12-01"}
    assert reader.read("A", "DEFM14A", text, runner=answers(seen, seen))["snapshot"]["price"] == 34.9
    r = reader.read("A", "DEFM14A", text, runner=answers(seen, GOOD))
    assert r["snapshot"] is None and r["status"] == "verified"


def test_excerpt_never_grows_past_its_limit_and_never_repeats():
    text = "x" * 50_000 + " closing price was $12.34 on the last trading day before " * 5_000
    assert len(reader.excerpt(text)) <= reader.MAX_CHARS


def test_a_premium_over_an_average_price_is_not_accepted():
    # iRobot: "25% to the 30-day volume weighted average closing price". Both models took it for a one-day premium.
    quote = "a premium of approximately 25% to the 30-day volume weighted average closing price"
    says = GOOD | {
        "price_before_announcement": None,
        "premium_percent": 25,
        "quotes": GOOD["quotes"] | {"before": quote},
    }
    r = reader.read("IRBT", "DEFM14A", TEXT + quote, runner=answers(says, says))
    assert r["problems"] == ["before: no exact quote backs it"]


def test_a_price_worked_out_from_a_stated_premium_is_backed_by_that_quote():
    quote = "a premium of 44% to the closing price on June 8, 2026, the last trading day before media reports"
    text = TEXT + " The offer of $36.00 is " + quote
    says = GOOD | {"unaffected_price": 25.0, "quotes": GOOD["quotes"] | {"before": quote}}
    assert reader.read("P", "DEFM14A", text, runner=answers(says, says))["status"] == "verified"
    wrong = says | {"unaffected_price": 26.1}
    assert reader.read("P", "DEFM14A", text, runner=answers(wrong, wrong))["status"] == "disputed"


def test_a_ratio_of_one_may_be_spelled_out():
    assert reader.appears(1, "one share of NYCB common stock")
    assert not reader.appears(1, "one of the reasons")


def test_excerpt_finds_a_deadline_written_with_a_clock_time():
    line = "if the merger has not been consummated by 11:59 p.m. Eastern Time on April 4, 2027, either side may end it"
    assert "April 4, 2027" in reader.excerpt("x " * 50_000 + line + " y" * 50_000)


def test_excerpt_finds_the_side_by_side_price_table():
    table = (
        "prices on August 9, 2017, the last trading day before public announcement, and October 13, 2017, the latest "
        "practicable trading day. High Low Close August 9, 2017 $ 33.91 $ 33.52 $ 33.62"
    )
    assert "33.62" in reader.excerpt("x " * 50_000 + table + " y" * 50_000)


def test_a_third_model_settles_a_dispute_only_by_agreeing_in_full():
    slip = GOOD | {"outside_date": "2027-03-31"}
    r = reader.read("ABC", "DEFM14A", TEXT, runner=answers(GOOD, slip, GOOD))
    assert r["status"] == "verified" and r["models"] == ["opus", "sonnet"]
    other = GOOD | {"outside_date": "2028-01-01"}
    r = reader.read("ABC", "DEFM14A", TEXT, runner=answers(GOOD, slip, other))
    assert r["status"] == "disputed" and len(r["answers"]) == 3


def test_a_ratio_that_moves_with_the_share_price_is_refused():
    text = TEXT + " Each share becomes 0.794 shares of Buyer if the average Buyer price is at or above $17.00."
    quotes = GOOD["quotes"] | {"stock_ratio": "Each share becomes 0.794 shares of Buyer"}
    deal = {"consideration": "stock", "cash_per_share": 0, "stock_ratio": 0.794, "stock_issuer": "acquirer"}
    fixed = GOOD | deal | {"quotes": quotes, "ratio_moves": False}
    assert reader.read("G", "DEFM14A", text, runner=answers(fixed, fixed))["status"] == "verified"
    r = reader.read("G", "DEFM14A", text, runner=answers(fixed, fixed | {"ratio_moves": True}))
    assert r["status"] == "disputed" and "moves" in r["problems"][0]


VOTE = "Birch stockholders must approve the issuance of Birch common stock before the merger can close."


@pytest.mark.parametrize(
    "answers,want",
    [
        ([(True, VOTE), (True, None)], True),
        ([(True, "Birch holders love this deal a lot"), (True, None)], None),  # a yes needs a real quote
        ([(False, None), (False, None)], False),
        ([(True, VOTE), (False, None), (True, VOTE)], True),  # the third model settles it
        ([(True, VOTE), (None, None), (False, None)], None),
    ],
)
def test_the_buyers_vote(answers, want):
    replies = iter(answers)

    def runner(*_):
        value, quote = next(replies)
        return {"result": json.dumps({"buyer_vote": value, "quote": quote})}

    assert reader.buyer_vote(f"Merger. {VOTE} More.", "Birch Inc.", runner=runner) is want
