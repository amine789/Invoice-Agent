"""Summarise an agent run: problems found, what OCR filled, review, cost.

Usage: .venv/bin/python scripts/agent_report.py sroie
"""

import json
import sys

name = sys.argv[1]
logs = []
for number, line in enumerate(open(f"runs/agent_{name}.jsonl")):
    log = json.loads(line)["log"]
    if log is None:
        print(number, "no usable answer")
        continue
    log["number"] = number
    logs.append(log)


def average(key, group):
    return sum(log[key] for log in group) / len(group) if group else 0


one = [log for log in logs if log["calls"] == 1]
two = [log for log in logs if log["calls"] == 2]
print(f"== {name}: {len(logs)} documents")
for label, group in (("1 call ", one), ("2 calls", two)):
    print(
        f"{label}: {len(group):3} documents, average {average('seconds', group):.1f} s model, "
        f"{average('ocr_seconds', group):.1f} s OCR, {average('input_tokens', group):.0f} tokens in, "
        f"{average('output_tokens', group):.0f} tokens out"
    )

found, fixed = {}, {}
for log in logs:
    for field in log["problems"]:
        found[field] = found.get(field, 0) + 1
        if field not in log["still_wrong"]:
            fixed[field] = fixed.get(field, 0) + 1
for field in found:
    print(f"{field}: problem in {found[field]}, solved in {fixed.get(field, 0)}")

review = [log for log in logs if log["review"]]
print(f"to review: {len(review)}")
for log in review:
    print(f"  {log['number']}: {list(log['still_wrong'])}")
