import pytest

from invoice_agent.checks import check_cash
from invoice_agent.schema import DOCUMENT


def receipt(total, cash, change):
    data = {"document_type": "receipt", "vendor": {}, "total": total}
    return DOCUMENT.validate_python({**data, "cash": cash, "change": change})


@pytest.mark.parametrize(
    ("total", "cash", "change", "expected"),
    [
        pytest.param("60.30", "70.30", "10.00", True, id="adds up"),
        pytest.param("0.20", "0.30", "0.10", True, id="decimal stored inexactly"),
        pytest.param("118,100", "120,000", "1,900", True, id="thousands"),
        pytest.param("120,000", "120,000", "1,900", False, id="cash given as total"),
        pytest.param("334,000", "350,000", "-16,000", True, id="change printed negative"),
        pytest.param("14.65", "-50.00", "35.35", True, id="cash printed negative"),
        pytest.param("60.30", None, None, True, id="paid by card"),
        pytest.param(None, "70.30", "10.00", True, id="total empty"),
    ],
)
def test_check_cash(total, cash, change, expected):
    assert check_cash(receipt(total, cash, change)) is expected


def test_check_cash_on_an_invoice():
    invoice = DOCUMENT.validate_python({"document_type": "invoice", "vendor": {}, "total": "5"})
    assert check_cash(invoice) is True
