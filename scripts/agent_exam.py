"""Run the agent on 100 documents and save its answers and logs.

Usage: .venv/bin/python scripts/agent_exam.py sroie
Score the final answers:  scripts/score.py agent_sroie
Score the first answers:  scripts/score.py agent_sroie first
Without the few-shot examples:  scripts/agent_exam.py sroie --no-examples
    (saved as runs/agent_sroie_noexamples.jsonl)
Final test on the unseen documents 100-199:  scripts/agent_exam.py sroie --test
    (saved as runs/agent_sroie_test.jsonl; run once, change nothing afterwards)
Throughput test, 16 documents at the same time:  scripts/agent_exam.py sroie --parallel 16
    (saved as runs/agent_sroie_parallel16.jsonl)
Smaller picture for the model (longest side in pixels, default 1600):
    scripts/agent_exam.py sroie --parallel 16 --max-side 800
    (saved as runs/agent_sroie_parallel16_side800.jsonl)
"""

import json
import statistics
import sys
import time
from concurrent.futures import ThreadPoolExecutor

from datasets import load_dataset
from dotenv import dotenv_values
from openai import APIError, OpenAI

from invoice_agent import vlm
from invoice_agent.agent import run_agent
from invoice_agent.eval.sources import DATASETS
from invoice_agent.vlm import ExtractionError

COUNT = 100
name = sys.argv[1]
address, read_right = DATASETS[name]
output = f"runs/agent_{name}.jsonl"
if "--no-examples" in sys.argv:
    vlm.EXAMPLES = ""  # extract() reads it at call time
    output = f"runs/agent_{name}_noexamples.jsonl"
skip = 0
if "--test" in sys.argv:
    skip = 100  # documents 0-99 were used to develop the prompt and the checks
    output = f"runs/agent_{name}_test.jsonl"
parallel = 1
if "--parallel" in sys.argv:
    parallel = int(sys.argv[sys.argv.index("--parallel") + 1])
    output = f"runs/agent_{name}_parallel{parallel}.jsonl"
max_side = 1600
if "--max-side" in sys.argv:
    max_side = int(sys.argv[sys.argv.index("--max-side") + 1])
    output = output.replace(".jsonl", f"_side{max_side}.jsonl")

env = dotenv_values(".env")
client = OpenAI(base_url=env["IA_VLM_BASE_URL"], api_key=env["IA_VLM_API_KEY"], timeout=90)
documents = load_dataset(address, split="train", streaming=True)

# Load every picture first, so that downloading doesn't count as model time.
items = []
for number, document in enumerate(documents.skip(skip).take(COUNT), start=skip):
    right = read_right(json.loads(document["ground_truth"])["gt_parse"])
    items.append((number, document["image"], right))


def solve(item):
    """Run the agent on one document; a failure is saved, not raised."""
    number, image, right = item
    try:
        result = run_agent(image, client, env["IA_VLM_MODEL"], max_side)
        saved = {
            "right": right,
            "invoice": result["document"].model_dump(),
            "first": result["log"]["first"],
            "log": result["log"],
        }
        mark = result["log"]["calls"]
    except (ExtractionError, APIError) as error:  # a bad answer, or a timeout under load
        print(number, "no usable answer:", error)
        saved = {"right": right, "invoice": None, "first": None, "log": None}
        mark = "x"
    print(f"{number}:{mark}", end=" ", flush=True)
    return saved


solve(items[0])  # warm-up, not counted: fills the prefix cache with the shared prompt
print("(warm-up)")

clock = time.perf_counter()
with ThreadPoolExecutor(max_workers=parallel) as pool:
    results = list(pool.map(solve, items))  # map keeps the document order
wall = time.perf_counter() - clock

with open(output, "w") as file:
    for saved in results:
        file.write(json.dumps(saved) + "\n")

latencies = sorted(saved["log"]["total_seconds"] for saved in results if saved["log"])
print()
print(f"{len(items)} documents, {parallel} at a time, longest side {max_side} px, in {wall:.1f} s")
print(f"throughput: {len(items) / wall:.2f} documents per second = {len(items) / wall * 3600:.0f} per hour")
print(f"latency: average {statistics.mean(latencies):.2f} s, p95 {latencies[int(0.95 * len(latencies)) - 1]:.2f} s")
