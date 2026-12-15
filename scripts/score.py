import json
import sys

from invoice_agent.checks import valid_iban
from invoice_agent.eval.metrics import same_date, same_text, same_total


def valid_answer(answer, right):
    """The IBAN is right if its check number is valid. The dataset's answer is ignored."""
    return answer is not None and valid_iban(answer)


# Fields with a special rule. Every other field is compared as text.
RULES = {
    "total": same_total,
    "net amount": same_total,
    "tax": same_total,
    "date": same_date,
    "iban": valid_answer,
}


def choose_rule(field):
    if field in RULES:
        return RULES[field]
    else:
        return same_text


def answers_from(invoice):
    """Give the model's answers the same names as the right answers in sources.py."""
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
counted = {}  # how many times each field was marked
points = {}  # how many times it was right

for number, line in enumerate(open(f"runs/{name}.jsonl")):
    saved = json.loads(line)

    if saved["invoice"] is None:
        answers = {}  # no usable answer: every field counts as wrong
    else:
        answers = answers_from(saved["invoice"])

    for field, right in saved["right"].items():
        if not right:
            continue  # the dataset has no right answer: don't count this field

        if field not in counted:
            counted[field] = 0
            points[field] = 0
        counted[field] = counted[field] + 1

        model_answer = answers.get(field)
        rule = choose_rule(field)

        if rule(model_answer, right):
            points[field] = points[field] + 1
        else:
            print(number, field, "| model:", model_answer, "| right:", right)

for field in counted:
    print(field, points[field], "out of", counted[field])
