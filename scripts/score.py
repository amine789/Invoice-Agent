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
    "cash": same_total,
    "change": same_total,
    "date": same_date,
    "iban": valid_answer,
}


def choose_rule(field):
    if field in RULES:
        return RULES[field]
    else:
        return same_text


def answers_from(invoice):
    """Give the model's answers the same names as the right answers in sources.py.

    A field the document type doesn't have (a receipt has no invoice number) is None.
    """
    vendor = invoice["vendor"]
    customer = invoice.get("customer") or {}
    return {
        "total": invoice["total"],
        "net amount": invoice.get("net_amount"),
        "tax": invoice["vat_amount"],
        "cash": invoice.get("cash"),
        "change": invoice.get("change"),
        "date": invoice["issue_date"],
        "invoice number": invoice.get("invoice_number"),
        "company": vendor["name"],
        "address": vendor["address"],
        "seller": (vendor["name"] or "") + (vendor["address"] or ""),
        "tax id": vendor.get("vat_id"),
        "iban": vendor.get("iban"),
        "customer": (customer.get("name") or "") + (customer.get("address") or ""),
        "customer tax id": customer.get("vat_id"),
    }


if len(sys.argv) < 2:
    sys.exit("usage: score.py <run name> [first]    for example: score.py agent_sroie")
name = sys.argv[1]
answer_key = sys.argv[2] if len(sys.argv) > 2 else "invoice"  # "first": the answer before the agent
counted = {}  # how many times each field was marked
points = {}  # how many times it was right

with open(f"runs/{name}.jsonl") as file:
    saved_lines = file.readlines()  # "with" closes the file when the block ends

for number, line in enumerate(saved_lines):
    saved = json.loads(line)

    if saved.get(answer_key) is None:
        answers = {}  # no usable answer: every field counts as wrong
    else:
        answers = answers_from(saved[answer_key])

    for field, right in saved["right"].items():
        if not right:
            continue  # the dataset has no right answer: don't count this field

        if field not in counted:
            counted[field] = 0
            points[field] = 0
        counted[field] = counted[field] + 1

        model_answer = answers.get(field)
        rule = choose_rule(field)

        # A few CORD labels list two values (55,834 and 55,800 after rounding): either is right.
        choices = right if isinstance(right, list) else [right]
        if any(rule(model_answer, choice) for choice in choices):
            points[field] = points[field] + 1
        else:
            print(number, field, "| model:", model_answer, "| right:", right)

for field in counted:
    print(field, points[field], "out of", counted[field])
