from typing import Literal

from pydantic import BaseModel, Field


class LineItem(BaseModel):
    description: str | None = None
    quantity: str | None = None
    unit_price: str | None = None
    amount: str | None = None


class Party(BaseModel):
    name: str | None = None
    address: str | None = None
    vat_id: str | None = None
    iban: str | None = None


class Invoice(BaseModel):
    document_type: Literal["invoice", "receipt", "credit_note", "other"] = Field(
        description="invoice = payment request; "
        "credit_note = Gutschrift; "
        "receipt = proof of payment"
    )
    vendor: Party
    customer: Party | None = None
    invoice_number: str | None = None
    issue_date: str | None = None
    due_date: str | None = None
    currency: str | None = None
    net_amount: str | None = None
    vat_amount: str | None = None
    total: str | None = None
    line_items: list[LineItem] = []
