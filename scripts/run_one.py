"""Run the agent on a few documents, one at a time, and show where the time goes.

Usage: .venv/bin/python scripts/run_one.py sroie 5
       (dataset name, how many documents; nothing is saved)
"""

import sys
import time

from datasets import load_dataset
from dotenv import dotenv_values
from openai import OpenAI

from invoice_agent.agent import run_agent
from invoice_agent.eval.sources import DATASETS

name = sys.argv[1]
count = int(sys.argv[2]) if len(sys.argv) > 2 else 5
address, _ = DATASETS[name]

env = dotenv_values(".env")
client = OpenAI(base_url=env["IA_VLM_BASE_URL"], api_key=env["IA_VLM_API_KEY"], timeout=90)
documents = load_dataset(address, split="train", streaming=True)

agent_seconds = 0.0
clock = time.perf_counter()  # wall clock: includes loading each picture from the dataset
for number, document in enumerate(documents.take(count)):
    log = run_agent(document["image"], client, env["IA_VLM_MODEL"])["log"]
    agent_seconds += log["total_seconds"]

    print(f"document {number}: {log['total_seconds']:.2f} s in total")
    for step in log["steps"]:
        tokens = f"  {step['input_tokens']} in, {step['output_tokens']} out" if step["input_tokens"] else ""
        print(f"   {step['step']:<5} {step['seconds']:.2f} s{tokens}")
    other = log["total_seconds"] - sum(step["seconds"] for step in log["steps"])
    print(f"   other {other:.2f} s  (shrinking the picture, checks)")

wall = time.perf_counter() - clock
print()
print(f"{count} documents in {wall:.1f} s on the wall clock")
print(f"agent time {agent_seconds:.1f} s, loading pictures {wall - agent_seconds:.1f} s")
print(f"throughput: {count / wall:.2f} documents per second = {count / wall * 3600:.0f} per hour")
