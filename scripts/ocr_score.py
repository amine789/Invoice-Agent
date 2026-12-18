"""Count how many right answers OCR saw on the page.

Usage: .venv/bin/python scripts/ocr_score.py sroie   (after ocr_exam.py)
"""

import json
import re
import sys

from invoice_agent.eval.metrics import clean, parse_day
from invoice_agent.normalize import parse_amount

AMOUNTS = {"total", "net amount", "tax"}


def has_amount(texts, value):
    """Is this amount printed somewhere? "9.20 21.60" holds two, "1 054,10" only one."""
    wanted = parse_amount(value)
    for text in texts:
        parts = re.findall(r"\d[\d.,]*", text)
        parts += re.findall(r"\d{1,3}(?: \d{3})+(?:[.,]\d{2})?", text)
        for part in parts:
            if wanted is not None and parse_amount(part.rstrip(".,")) == wanted:
                return True
    return False


def has_date(texts, value):
    """Is this day printed somewhere, also inside "Date :11/04/18"?"""
    wanted = parse_day(value)
    for text in texts:
        parts = re.findall(r"\d{1,4}[-/.]\d{1,2}[-/.]\d{2,4}", text)
        words = text.replace(":", " ").split()
        parts += [" ".join(words[start:]) for start in range(len(words))]
        if wanted is not None and any(parse_day(part) == wanted for part in parts):
            return True
    return False


def is_printed(field, texts, value):
    if field in AMOUNTS:
        return has_amount(texts, value)
    if field == "date":
        return has_date(texts, value)
    return clean(value) in clean("".join(texts))


if __name__ == "__main__":
    name = sys.argv[1]
    counted, found = {}, {}
    for number, line in enumerate(open(f"runs/ocr_{name}.jsonl")):
        saved = json.loads(line)
        texts = [word["text"] for word in saved["words"]]
        for field, right in saved["right"].items():
            if not right:
                continue
            counted[field] = counted.get(field, 0) + 1
            if is_printed(field, texts, right):
                found[field] = found.get(field, 0) + 1
            elif field in AMOUNTS or field == "date":
                print(number, field, "not seen by OCR:", right)
    for field in counted:
        print(field, found.get(field, 0), "out of", counted[field])
