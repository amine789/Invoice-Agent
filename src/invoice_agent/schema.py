from typing import Literal
from pydantic import BaseModel, TypeAdapter


class Shop(BaseModel):
    name: str | None = None
    address: str | None = None


class Party(Shop):
    vat_id: str | None = None


class Vendor(Party):
    iban: str | None = None


class Document(BaseModel):
    """What both types have. The amounts are in each type, in the order they are printed."""

    document_type: str
    vendor: Shop
    issue_date: str | None = None


class Invoice(Document):
    """A request for payment."""

    document_type: Literal["invoice"]
    vendor: Vendor
    invoice_number: str | None = None
    customer: Party = Party()
    net_amount: str | None = None
    vat_amount: str | None = None
    total: str | None = None


class Receipt(Document):
    """Proof of payment: already paid on the spot."""

    document_type: Literal["receipt"]
    vat_amount: str | None = None
    total: str | None = None
    cash: str | None = None
    change: str | None = None


DOCUMENT = TypeAdapter(Receipt | Invoice)  # receipt first: to be tested (fewer receipts called invoices?)