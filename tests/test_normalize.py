import pytest

from invoice_agent.normalize import parse_amount


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("148,51 €", 148.51),
        ("1.234,56", 1234.56),  # German
        ("1,234.56", 1234.56),  # English
        ("$ 25.50", 25.5),
        ("-12,00", -12.0),  # credit note
        ("EUR 1.234.567,89", 1234567.89),
        ("0,99", 0.99),
        ("100", 100.0),
        ("75,000", 75000.0),  # thousands only
        ("1,591,600", 1591600.0),
        ("0.125", 0.125),
    ],
)
def test_parse_amount(text, expected):
    assert parse_amount(text) == pytest.approx(expected)


@pytest.mark.parametrize("text", ["abc", "", None])
def test_parse_amount_returns_none_when_unparseable(text):
    assert parse_amount(text) is None


@pytest.mark.xfail(
    reason="Known limitation: '1.234' is ambiguous (1234 in German, 1.234 in English)"
)
def test_parse_amount_german_thousands_without_decimals():
    assert parse_amount("1.234") == 1234.0
