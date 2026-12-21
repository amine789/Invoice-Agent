"""The agent loop with a fake model and fake OCR: no GPU, no OCR models."""

import base64
import io
import json
from types import SimpleNamespace

import pytest
from PIL import Image

from invoice_agent import agent
from invoice_agent.schema import DOCUMENT

PAGE = Image.new("RGB", (40, 40), "white")


class FakeModel:
    """Answers the first call with `first`, the fill call with `fill`, and records both."""

    def __init__(self, first, fill=None):
        self.replies = [json.dumps(first), json.dumps(fill or {})]
        self.requests = []
        self.chat = SimpleNamespace(completions=SimpleNamespace(create=self.create))

    def create(self, **request):
        self.requests.append(request)
        message = SimpleNamespace(content=self.replies[len(self.requests) - 1])
        return SimpleNamespace(
            choices=[SimpleNamespace(finish_reason="stop", message=message)],
            usage=SimpleNamespace(prompt_tokens=100, completion_tokens=10),
        )


@pytest.fixture(autouse=True)
def fake_ocr(monkeypatch):
    monkeypatch.setattr(agent, "read_words", lambda image: [])
    monkeypatch.setattr(agent, "page_lines", lambda words: ["Date :11/04/18", "Grand Total 12.40"])


RECEIPT = {"document_type": "receipt", "vendor": {"name": "Shop"}, "issue_date": "11/04/18", "total": "12.40"}


def test_no_problem_means_one_call_and_no_ocr():
    model = FakeModel(RECEIPT)
    result = agent.run_agent(PAGE, model, "m")
    assert len(model.requests) == 1
    assert result["log"]["calls"] == 1 and result["log"]["review"] is False


def test_a_missing_total_is_filled_from_the_ocr_text():
    model = FakeModel({**RECEIPT, "total": None}, fill={"total": "12.40"})
    result = agent.run_agent(PAGE, model, "m")
    assert result["document"].total == "12.40"
    assert result["log"]["review"] is False
    question = model.requests[1]["messages"][1]["content"]
    assert "total: missing" in question and "Grand Total 12.40" in question


def test_only_the_problem_fields_can_change():
    model = FakeModel({**RECEIPT, "total": None}, fill={"total": "12.40"})
    agent.run_agent(PAGE, model, "m")
    schema = model.requests[1]["response_format"]["json_schema"]["schema"]
    assert list(schema["properties"]) == ["total"]


def test_a_receipt_without_a_date_needs_no_second_call():
    model = FakeModel({**RECEIPT, "issue_date": None})
    result = agent.run_agent(PAGE, model, "m")
    assert len(model.requests) == 1 and result["log"]["review"] is False


def test_not_in_the_text_keeps_the_gap_and_goes_to_review():
    model = FakeModel({**RECEIPT, "total": None}, fill={"total": None})
    result = agent.run_agent(PAGE, model, "m")
    assert result["document"].total is None
    assert result["log"]["still_wrong"] == {"total": "missing"}
    assert result["log"]["review"] is True


def test_cash_given_as_total_is_replaced():
    wrong = {**RECEIPT, "total": "120,000", "cash": "120,000", "change": "1,900"}
    model = FakeModel(wrong, fill={"total": "118,100"})
    result = agent.run_agent(PAGE, model, "m")
    assert "not cash" in result["log"]["problems"]["total"]
    assert result["document"].total == "118,100" and result["log"]["review"] is False


def test_an_iban_with_wrong_check_digits_is_read_again():
    invoice = {
        "document_type": "invoice", "vendor": {"name": "Schulz", "iban": "DE89 3704 0044 0532 0130 01"},
        "invoice_number": "1", "issue_date": "03.12.2026", "total": "5",
    }
    model = FakeModel(invoice, fill={"vendor.iban": "DE89 3704 0044 0532 0130 00"})
    result = agent.run_agent(PAGE, model, "m")
    assert "vendor.iban" in result["log"]["problems"]
    assert result["document"].vendor.iban == "DE89 3704 0044 0532 0130 00"


def test_a_fix_that_fails_the_check_is_rejected():
    """CORD receipt 5: the right total was replaced with "261" because OCR split the number."""
    wrong_cash = {**RECEIPT, "total": "261,333", "cash": "100,000", "change": "161,333"}
    model = FakeModel(wrong_cash, fill={"total": "261"})
    result = agent.run_agent(PAGE, model, "m")
    assert result["document"].total == "261,333"
    assert result["log"]["rejected"] == {"total": "261"}
    assert result["log"]["review"] is True


def test_a_failed_fill_call_keeps_the_first_answer():
    model = FakeModel({**RECEIPT, "total": None})
    model.replies[1] = "not json"
    result = agent.run_agent(PAGE, model, "m")
    assert result["log"]["error"] and result["document"].issue_date == "11/04/18"
    assert DOCUMENT.validate_python(result["log"]["first"]).total is None


INVOICE = {
    "document_type": "invoice", "vendor": {"name": "Schulz", "iban": None},
    "invoice_number": "1", "issue_date": "03.12.2026", "total": "5",
}


def ocr_shows(monkeypatch, lines):
    monkeypatch.setattr(agent, "page_lines", lambda words: lines)


def test_an_invoice_without_iban_and_none_printed_needs_no_second_call(monkeypatch):
    ocr_shows(monkeypatch, ["Invoice no: 1", "Total 5"])
    model = FakeModel(INVOICE)
    result = agent.run_agent(PAGE, model, "m")
    assert len(model.requests) == 1 and result["log"]["review"] is False


def test_an_empty_iban_is_filled_when_ocr_sees_one(monkeypatch):
    """18 Dec run: 11 invoices had an empty IBAN although it was printed."""
    ocr_shows(monkeypatch, ["Invoice no: 1", "IBAN: GB82 WEST 1234 5698 7654 32"])
    model = FakeModel(INVOICE, fill={"vendor.iban": "GB82WEST12345698765432"})
    result = agent.run_agent(PAGE, model, "m")
    assert "IBAN is printed" in result["log"]["problems"]["vendor.iban"]
    assert result["document"].vendor.iban == "GB82WEST12345698765432"
    assert result["log"]["review"] is False


def test_a_misread_iban_from_ocr_is_rejected(monkeypatch):
    ocr_shows(monkeypatch, ["IBAN: GB82 WEST 1234 5698 7654 33"])
    model = FakeModel(INVOICE, fill={"vendor.iban": "GB82WEST12345698765433"})
    result = agent.run_agent(PAGE, model, "m")
    assert result["document"].vendor.iban is None
    assert result["log"]["rejected"] == {"vendor.iban": "GB82WEST12345698765433"}
    assert result["log"]["review"] is True


def test_a_receipt_never_looks_for_an_iban(monkeypatch):
    ocr_shows(monkeypatch, ["IBAN: GB82 WEST 1234 5698 7654 32"])
    model = FakeModel(RECEIPT)
    result = agent.run_agent(PAGE, model, "m")
    assert len(model.requests) == 1 and result["log"]["ocr_seconds"] == 0.0


def test_a_clean_document_logs_one_step():
    result = agent.run_agent(PAGE, FakeModel(RECEIPT), "m")
    assert [s["step"] for s in result["log"]["steps"]] == ["read"]


def test_a_problem_logs_read_ocr_and_fill():
    model = FakeModel({**RECEIPT, "total": None}, fill={"total": "12.40"})
    log = agent.run_agent(PAGE, model, "m")["log"]
    assert [s["step"] for s in log["steps"]] == ["read", "ocr", "fill"]
    assert log["steps"][2]["input_tokens"] == 100  # the fake model reports 100 per call
    assert log["total_seconds"] >= sum(s["seconds"] for s in log["steps"])


def test_the_model_sees_a_smaller_picture_when_asked():
    """--max-side 800: the picture sent to the model is shrunk, OCR keeps the original."""
    model = FakeModel(RECEIPT)
    agent.run_agent(Image.new("RGB", (1600, 800), "white"), model, "m", max_side=800)
    url = model.requests[0]["messages"][1]["content"][0]["image_url"]["url"]
    picture = Image.open(io.BytesIO(base64.b64decode(url.split(",", 1)[1])))
    assert picture.size == (800, 400)
