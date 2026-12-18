import pytest
from pydantic import ValidationError

from invoice_agent.schema import DOCUMENT, Invoice, Receipt

SCHULZ_INVOICE = {
    "document_type": "invoice",
    "vendor": {
        "name": "Bürobedarf Schulz GmbH",
        "address": "Hauptstraße 12, 10115 Berlin",
        "vat_id": "DE123456789",
        "iban": "DE89 3704 0044 0532 0130 00",
    },
    "customer": {"name": "Müller Consulting", "address": "Gartenweg 3, 50667 Köln"},
    "invoice_number": "RE-2026-0457",
    "issue_date": "03.12.2026",
    "net_amount": "124,80 €",
    "vat_amount": "23,71 €",
    "total": "148,51 €",
}


@pytest.mark.parametrize(
    ("data", "kind"),
    [
        pytest.param(SCHULZ_INVOICE, Invoice, id="full invoice"),
        pytest.param({"document_type": "receipt", "vendor": {}, "total": "12,00"}, Receipt, id="blurry photo"),
        pytest.param(
            {"document_type": "receipt", "vendor": {"name": "Shop"}, "total": "8.20", "cash": "10.00", "change": "1.80"},
            Receipt,
            id="receipt with cash",
        ),
    ],
)
def test_each_type_becomes_its_own_class(data, kind):
    assert isinstance(DOCUMENT.validate_python(data), kind)


@pytest.mark.parametrize(
    "data",
    [
        pytest.param({"document_type": "banana", "vendor": {}}, id="unknown type"),
        pytest.param({"vendor": {}}, id="missing type"),
        pytest.param({"document_type": "receipt"}, id="missing vendor"),
        pytest.param({"document_type": "credit_note", "vendor": {}}, id="removed type"),
    ],
)
def test_invalid_documents_are_rejected(data):
    with pytest.raises(ValidationError):
        DOCUMENT.validate_python(data)


def test_a_receipt_has_no_invoice_fields():
    receipt = DOCUMENT.validate_python({**SCHULZ_INVOICE, "document_type": "receipt"})
    assert not hasattr(receipt, "invoice_number")
    assert not hasattr(receipt.vendor, "iban")


def test_an_invoice_always_has_a_customer():
    invoice = DOCUMENT.validate_python({"document_type": "invoice", "vendor": {}})
    assert invoice.customer.name is None


def test_only_document_type_and_vendor_are_required():
    for kind in (Invoice, Receipt):
        assert kind.model_json_schema()["required"] == ["document_type", "vendor"]


def test_amounts_come_in_the_printed_order():
    """The model writes fields in schema order: net must come before total (17 Dec run)."""
    fields = list(Invoice.model_fields)
    assert fields.index("net_amount") < fields.index("vat_amount") < fields.index("total")


def test_receipt_is_the_first_choice_in_the_schema():
    assert DOCUMENT.json_schema()["anyOf"][0]["$ref"].endswith("Receipt")
