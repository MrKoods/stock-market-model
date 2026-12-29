from datetime import date

import pytest

from stock_market_model import outcomes
from stock_market_model.sec import Filing


def outcome(items, text, form="8-K", today=date(2027, 3, 2)):
    f = Filing("ABC", 1, form, date(2027, 3, 1), items, "https://www.sec.gov/x")
    return outcomes.outcome(
        [f], "The Brink's Company", date(2027, 1, 1), date(2027, 9, 1), today, text_of=lambda url: text
    )


def test_a_filing_about_this_deal_decides_it():
    assert outcome("2.01,9.01", "On March 1, Brink\u2019s completed the previously announced merger.")[0] == 1
    ended = "ABC and Brink's agreed to terminate the Merger Agreement."
    assert outcome("1.02", ended, today=date(2027, 8, 1))[0] == 0
    # Monmouth's first deal ended in August 2021. A better one was signed that November.
    assert outcome("1.02", ended)[1].startswith("ended on")


def test_a_new_agreement_after_a_deal_ended_goes_to_a_person():
    days = ((date(2027, 3, 1), "1.02"), (date(2027, 5, 1), "1.01"))
    filings = [Filing("ABC", 1, "8-K", day, items, "https://www.sec.gov/x") for day, items in days]
    text = "ABC and Brink's agreed to terminate the Merger Agreement. ABC entered into an Agreement and Plan of Merger."
    result, why = outcomes.outcome(
        filings, "Brink's", date(2027, 1, 1), date(2027, 9, 1), date(2027, 12, 1), lambda url: text
    )
    assert result is None and "a person should check" in why


@pytest.mark.parametrize(
    "items,text,form",
    [
        ("1.02", "ABC repaid and terminated its revolving credit facility.", "8-K"),
        ("2.01", "ABC completed the acquisition of a warehouse in Ohio.", "8-K"),
        ("1.02", "ABC terminated its merger agreement with Zenith.", "8-K"),
        # The form's own heading is not news about the merger.
        ("2.01", "Item 2.01 Completion of Acquisition or Disposition of Assets. ABC sold a mill to Brink's.", "8-K"),
        # The deal was dropped, but maybe for a better one, which is not a loss for shareholders.
        ("1.02", "ABC terminated the Merger Agreement with Brink's to accept a superior proposal.", "8-K"),
        ("1.01,1.02", "ABC terminated the Merger Agreement with Brink's.", "8-K"),
        ("", "", "25-NSE"),  # also filed when one class of notes is delisted
    ],
)
def test_other_events_are_left_for_a_person(items, text, form):
    result, why = outcome(items, text, form)
    assert result is None and why.startswith("a person should check")


def test_a_sentence_about_the_future_decides_nothing():
    text = "ABC will operate as usual until the completion of the merger with Brink's, which has not been completed."
    assert outcome("8.01", text)[0] is None


def test_far_past_the_deadline_goes_to_a_person():
    assert outcome("", "", "10-Q")[1] == "still open"
    late = outcome("", "", "10-Q", today=date(2027, 11, 15))
    assert late[0] is None and "a person should check" in late[1]
