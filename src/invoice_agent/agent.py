from invoice_agent.schema import Invoice
from invoice_agent.checks import missing_fields
from openai import OpenAI
from invoice_agent.vlm import extract

NOTES = {
    "vendor.name": "The vendor name is missing: the company that issued the document.",
    "invoice_number": "The invoice number is missing.",
    "issue_date": "The date is missing: the date printed on the document.",
    "total": "The total is missing: the amount due, not the cash handed over.",
}

def fill_missing(old: Invoice, new: Invoice) -> Invoice:
    merged = old.model_copy(deep=True)
    for field in missing_fields(old):
        if field == "vendor.name":
            merged.vendor.name = new.vendor.name
        else:
            setattr(merged, field, getattr(new, field))
    return merged


def write_note(invoice: Invoice) -> str | None:
    missing = missing_fields(invoice)
    if not missing:
        return None
    lines = [NOTES[field] for field in missing]
    lines.append("Look at the document again and answer with the full JSON.")
    return "\n".join(lines)

MAX_CALLS = 3

def run_agent(urls: list[str], client: OpenAI, model: str) -> dict:
    first = extract(urls, client, model)
    invoice = first.invoice
    calls = [first]
    note = write_note(invoice)
    while note is not None and len(calls) < MAX_CALLS:
        follow_up = [
            {"role": "assistant", "content": invoice.model_dump_json()},
            {"role": "user", "content": note},
        ]
        again = extract(urls, client, model, follow_up)
        calls.append(again)
        invoice = fill_missing(invoice, again.invoice)
        note = write_note(invoice)
    return {
        "invoice": invoice,
        "calls": len(calls),
        "input_tokens": sum(call.input_tokens for call in calls),
        "output_tokens": sum(call.output_tokens for call in calls),
        "seconds": sum(call.seconds for call in calls),
        "review": note is not None,
        "still_missing": missing_fields(invoice),
    }