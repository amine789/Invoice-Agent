import json

from invoice_agent.checks import missing_fields
from invoice_agent.schema import Invoice, Party

found = 0

for number, line in enumerate(open("runs/sroie_baseline.jsonl")):
    answers = json.loads(line)["answers"]
    invoice = Invoice(
        document_type="receipt",
        vendor=Party(name=answers["company"], address=answers["address"]),
        issue_date=answers["date"],
        total=answers["total"],
    )
    missing = missing_fields(invoice)
    if missing:
        found += 1
        print("receipt", number, "| missing:", missing)

print(found, "receipts with missing fields")