import pytest
from pydantic import ValidationError

from invoice_agent.schema import Invoice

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
    "due_date": "17.12.2026",
    "currency": "EUR",
    "net_amount": "124,80 €",
    "vat_amount": "23,71 €",
    "total": "148,51 €",
    "line_items": [
        {
            "description": "Druckerpapier A4",
            "quantity": "10",
            "unit_price": "4,50 €",
            "amount": "45,00 €",
        }
    ],
}


@pytest.mark.parametrize(
    "data",
    [
        pytest.param(SCHULZ_INVOICE, id="full invoice"),
        pytest.param(
            {"document_type": "receipt", "vendor": {}, "total": "12,00"}, id="blurry photo"
        ),
        pytest.param(
            {"document_type": "receipt", "vendor": {"name": "Shop"}, "total": "9.90"},
            id="receipt without customer",
        ),
        pytest.param(
            {
                "document_type": "receipt",
                "vendor": {},
                "line_items": [{"description": "Coffee", "amount": "3.50"}],
            },
            id="line item without quantity",
        ),
    ],
)
def test_valid_documents_are_accepted(data):
    Invoice.model_validate(data)


@pytest.mark.parametrize(
    ("data", "bad_field"),
    [
        pytest.param({"document_type": "banana", "vendor": {}}, "document_type", id="unknown type"),
        pytest.param({"vendor": {}}, "document_type", id="missing type"),
        pytest.param({"document_type": "receipt"}, "vendor", id="missing vendor"),
    ],
)
def test_invalid_documents_are_rejected(data, bad_field):
    with pytest.raises(ValidationError) as error:
        Invoice.model_validate(data)
    assert error.value.errors()[0]["loc"][0] == bad_field


def test_only_document_type_and_vendor_are_required():
    assert Invoice.model_json_schema()["required"] == ["document_type", "vendor"]
