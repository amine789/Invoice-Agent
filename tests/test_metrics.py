import pytest
from datetime import date, timedelta
from invoice_agent.eval.metrics import  FORMATS, parse_day, same_date, same_text, same_total


def test_ev_1_totals_are_compared_as_numbers():
    assert same_total("RM29.30", "29.30")
    assert not same_total("7.92", "7.50")


def test_ev_2_dates_are_compared_as_days():
    for text in ["03/07/2018 5:22:43 PM", "03-07-18", "03 Jul 2018 18:29",
                 "2018-07-03", "03-Jul-2018", "20180703"]:
        assert same_date(text, "03/07/2018")
    assert not same_date("04/07/2018", "03/07/2018")


def test_ev_3_day_comes_before_month():
    assert same_date("07/03/2018", "07 Mar 2018")
    assert not same_date("07/03/2018", "03 Jul 2018")


def test_ev_4_texts_are_compared_by_letters_and_digits():
    assert same_text("King's s/b", "KING'S S/B.")
    assert not same_text("Tampol", "TAMPOI")


def test_ev_5_a_missing_answer_is_wrong():
    assert not same_total(None, "7.50")
    assert not same_date(None, "03/07/2018")
    assert not same_text(None, "KING'S")


def test_ev_3_day_comes_before_month():
    assert same_date("07/03/2018", "07 Mar 2018")
    assert not same_date("07/03/2018", "03 Jul 2018")


def test_ev_6_every_day_is_read_correctly():
    day = date(2000, 1, 1)
    while day <= date(2068, 12, 31):
        for form in FORMATS:
            expected = day
            if form == "%m/%d/%Y" and day.day <= 12:
                expected = date(day.year, day.day, day.month)
            assert parse_day(day.strftime(form)) == expected
        day += timedelta(days=1)
