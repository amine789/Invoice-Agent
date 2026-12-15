from invoice_agent.schema import Invoice
import re

REQUIRED_FIELDS = {
    "invoice": ["vendor.name", "invoice_number", "issue_date", "total"],
    "credit_note": ["vendor.name", "invoice_number", "issue_date", "total"],
    "receipt": ["vendor.name", "issue_date", "total"],
    "other": ["total"],
}


def missing_fields(invoice: Invoice) -> list[str]:
    values = {
        "vendor.name": invoice.vendor.name,
        "invoice_number": invoice.invoice_number,
        "issue_date": invoice.issue_date,
        "total": invoice.total,
    }
    missing = []
    for field in REQUIRED_FIELDS[invoice.document_type]:
        value = values[field]
        if value is None or value.strip() == "":
            missing.append(field)
    return missing


def valid_iban(iban: str) -> bool:
    iban = iban.replace(" ", "").upper()
    if not re.fullmatch(r"[A-Z]{2}[0-9]{2}[A-Z0-9]{11,30}", iban):
        return False
    moved = iban[4:] + iban[:4]
    digits = "".join(str(int(sign, 36)) for sign in moved)
    return int(digits) % 97 == 1