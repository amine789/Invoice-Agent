import json

from invoice_agent.eval.metrics import same_total

wrong = 0

for number, line in enumerate(open("runs/sroie_baseline.jsonl")):
    saved = json.loads(line)
    model = saved["answers"]["total"]
    right = saved["right"].get("total", "")
    if not same_total(model, right):
        wrong += 1
        print("receipt", number, "| model:", model, "| right:", right)

print(wrong, "totals wrong")