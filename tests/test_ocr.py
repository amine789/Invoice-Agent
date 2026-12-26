"""The parts of ocr.py that need no OCR model: finding IBANs and lines."""

import pytest

from invoice_agent.ocr import Word, iban_printed, page_lines


def word(text, left=0, top=0):
    return Word(text, [[left, top], [left + 50, top], [left + 50, top + 20], [left, top + 20]])


def test_page_lines_rebuilds_rows():
    words = [word("60.30", left=200, top=102), word("TOTAL", left=0, top=100), word("CASH", top=130)]
    assert page_lines(words) == ["TOTAL  60.30", "CASH"]


@pytest.mark.parametrize(
    "lines, printed",
    [
        pytest.param(["IBAN: GB80ESDN56327720432862"], True, id="in one piece"),
        pytest.param(["IBAN GB80 ESDN 5632 7720 4328 62"], True, id="split in groups"),
        pytest.param(["Tax Id: 942-80-0517", "Invoice no: 51109338"], False, id="no iban"),
        pytest.param(["VAT GB123456789"], False, id="a vat number is too short"),
        pytest.param(["Invoice #: OR18061602170510"], False, id="a receipt number has the shape"),
        pytest.param(["Bank: GB82 WEST 1234 5698 7654 32"], True, id="no label but valid digits"),
    ],
)
def test_iban_printed(lines, printed):
    assert iban_printed(lines) is printed
