import re

from invoice_agent.normalize import parse_amount
from invoice_agent.schema import Document

REQUIRED_FIELDS = {
    "invoice": ["vendor.name", "invoice_number", "issue_date", "total"],
    
    "receipt": ["vendor.name", "total"],  # many receipts print no date (CORD)
   
}


def missing_fields(document: Document) -> list[str]:
    values = {
        "vendor.name": document.vendor.name,
        "invoice_number": getattr(document, "invoice_number", None),
        "issue_date": document.issue_date,
        "total": document.total,
    }
    missing = []
    for field in REQUIRED_FIELDS[document.document_type]:
        value = values[field]
        if value is None or value.strip() == "":
            missing.append(field)
    return missing


def empty_fields(document: Document) -> list[str]:
    empty = []
    for name, value in document.model_dump().items():
        if name in ("vendor", "customer"):
            for part, text in value.items():
                if not text:
                    empty.append(f"{name}.{part}")
        elif not value:
            empty.append(name)
    return empty


def valid_iban(iban: str) -> bool:
    iban = iban.replace(" ", "").upper()
    if not re.fullmatch(r"[A-Z]{2}[0-9]{2}[A-Z0-9]{11,30}", iban):
        return False
    moved = iban[4:] + iban[:4]
    digits = "".join(str(int(sign, 36)) for sign in moved)
    return int(digits) % 97 == 1


def check_cash(document: Document) -> bool:
    """Is total = cash - change? True when there is nothing to compare."""
    cash = parse_amount(getattr(document, "cash", None))
    change = parse_amount(getattr(document, "change", None))
    total = parse_amount(document.total)
    if cash is None or change is None or total is None:
        return True  # card payment, an invoice, or an empty field: no contradiction
    # Some receipts print the change as -16,000: the sign doesn't matter here.
    return abs(abs(cash) - abs(change) - total) < 0.01  # decimals are stored a tiny bit inexactly
