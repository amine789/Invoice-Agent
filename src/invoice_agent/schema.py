from typing import Literal
from pydantic import BaseModel, Field, TypeAdapter


# Shown next to document_type, the first field the model writes (18 Dec: without it,
# 81 of 100 SROIE receipts were called "invoice" because they print "TAX INVOICE").
TYPE_RULE = "receipt if already paid (cash, change, card), even if it says Tax Invoice; invoice if it asks to be paid later"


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

    document_type: Literal["invoice"] = Field(description=TYPE_RULE)
    vendor: Vendor
    invoice_number: str | None = None
    customer: Party = Party()
    net_amount: str | None = None
    vat_amount: str | None = None
    total: str | None = None


class Receipt(Document):
    """Proof of payment: already paid on the spot."""

    document_type: Literal["receipt"] = Field(description=TYPE_RULE)
    vendor: Party  # not scored, but without vat_id the tax number ended up in the address (18 Dec)
    vat_amount: str | None = None
    total: str | None = None
    cash: str | None = None
    change: str | None = None


DOCUMENT = TypeAdapter(Invoice | Receipt)  # order tested 18 Dec: receipt first changed nothing