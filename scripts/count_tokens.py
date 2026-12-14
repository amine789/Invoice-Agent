"""Count the tokens of our prompt and of example answers with the model's own tokenizer.

Usage: python scripts/count_tokens.py tokenizer.json
Needs `pip install tokenizers` and tokenizer.json from the model's Hugging Face page.
The example invoice is invented; real invoices can need more or fewer tokens per line item.
"""

import json
import sys

from tokenizers import Tokenizer

from invoice_agent.vlm import INSTRUCTIONS, SCHEMA

PARTY = {
    "name": "Schulz Gebäudetechnik GmbH & Co. KG",
    "address": "Industriestraße 112, 70565 Stuttgart, Deutschland",
    "vat_id": "DE123456789",
    "iban": "DE89 3704 0044 0532 0130 00",
}
ITEMS = [
    ("Wartung Heizungsanlage inkl. Anfahrt und Kleinmaterial", "2,00 Std.", "1.085,50 €"),
    ("Schrauben M8x40 verzinkt, Packung 100 Stück", "12", "14,90 €"),
    ("Beratung", "1", "95,00 €"),
]


def example_invoice(line_items: int) -> dict:
    rows = []
    for i in range(line_items):
        description, quantity, price = ITEMS[i % len(ITEMS)]
        rows.append(
            {
                "description": description,
                "quantity": quantity,
                "unit_price": price,
                "amount": "2.171,00 €",
            }
        )
    return {
        "document_type": "invoice",
        "vendor": PARTY,
        "customer": PARTY,
        "invoice_number": "RE-2026-0457",
        "issue_date": "12.11.2026",
        "due_date": "26.11.2026",
        "currency": "EUR",
        "net_amount": "12.344,80 €",
        "vat_amount": "2.345,51 €",
        "total": "14.690,31 €",
        "line_items": rows,
    }


def main() -> None:
    tokenizer = Tokenizer.from_file(sys.argv[1])

    def count(text: str) -> int:
        return len(tokenizer.encode(text).ids)

    print("instructions + schema:", count(INSTRUCTIONS + json.dumps(SCHEMA)))
    print("line items | compact JSON | indented JSON")
    for n in (0, 1, 5, 10, 20, 28, 30, 50, 100):
        invoice = example_invoice(n)
        compact = count(json.dumps(invoice, ensure_ascii=False))
        indented = count(json.dumps(invoice, ensure_ascii=False, indent=2))
        print(f"{n:10} | {compact:12} | {indented:13}")


if __name__ == "__main__":
    main()
