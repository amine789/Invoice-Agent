from invoice_agent.schema import Invoice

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