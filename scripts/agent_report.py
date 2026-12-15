import json
import sys

name = sys.argv[1]
groups = {}      # number of calls -> the logs of those documents
review = []      # (document number, what is still missing)
crashed = []     # document numbers with no usable answer

for number, line in enumerate(open(f"runs/agent_{name}.jsonl")):
    log = json.loads(line)["log"]
    if log is None:
        crashed.append(number)
        continue
    calls = log["calls"]
    if calls not in groups:
        groups[calls] = []
    groups[calls].append(log)
    if log["review"]:
        review.append((number, log["still_missing"]))

print(f"== {name}")
for calls in sorted(groups):
    logs = groups[calls]
    count = len(logs)
    seconds = sum(log["seconds"] for log in logs) / count
    tokens_in = sum(log["input_tokens"] for log in logs) / count
    tokens_out = sum(log["output_tokens"] for log in logs) / count
    print(f"{calls} call(s): {count} documents, average {seconds:.1f} s, "
          f"{tokens_in:.0f} tokens in, {tokens_out:.0f} tokens out")

retried = sum(len(groups[calls]) for calls in groups if calls > 1)
print(f"retried: {retried}, filled: {retried - len(review)}, to review: {len(review)}")
for number, missing in review:
    print(f"  review {number}: still missing {missing}")
if crashed:
    print(f"no usable answer: {crashed}")