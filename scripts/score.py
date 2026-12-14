import json
import sys

from invoice_agent.eval.metrics import same_date, same_text, same_total

RULES = {"total": same_total, "net amount": same_total, "tax": same_total, "date": same_date}


def answers_from(invoice):
    vendor = invoice["vendor"]
    return {
        "total": invoice["total"],
        "net amount": invoice["net_amount"],
        "tax": invoice["vat_amount"],
        "date": invoice["issue_date"],
        "invoice number": invoice["invoice_number"],
        "company": vendor["name"],
        "address": vendor["address"],
        "seller": (vendor["name"] or "") + (vendor["address"] or ""),
        "tax id": vendor["vat_id"],
        "iban": vendor["iban"],
    }


name = sys.argv[1]
points = {}
counted = {}

for number, line in enumerate(open(f"runs/{name}.jsonl")):
    saved = json.loads(line)
    answers = answers_from(saved["invoice"]) if saved["invoice"] else {}
    for field, right in saved["right"].items():
        if not right:
            continue
        counted[field] = counted.get(field, 0) + 1
        rule = RULES.get(field, same_text)
        if rule(answers.get(field), right):
            points[field] = points.get(field, 0) + 1
        else:
            print(number, field, "| model:", answers.get(field), "| right:", right)

for field in counted:
    print(field, points.get(field, 0), "out of", counted[field])