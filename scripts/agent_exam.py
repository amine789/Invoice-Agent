"""Run the agent on 100 documents and save its answers and logs.

Usage: .venv/bin/python scripts/agent_exam.py sroie
Score the final answers:  scripts/score.py agent_sroie
Score the first answers:  scripts/score.py agent_sroie first
"""

import json
import sys

from datasets import load_dataset
from dotenv import dotenv_values
from openai import OpenAI

from invoice_agent.agent import run_agent
from invoice_agent.eval.sources import DATASETS
from invoice_agent.vlm import ExtractionError

COUNT = 100
name = sys.argv[1]
address, read_right = DATASETS[name]

env = dotenv_values(".env")
client = OpenAI(base_url=env["IA_VLM_BASE_URL"], api_key=env["IA_VLM_API_KEY"], timeout=90)
documents = load_dataset(address, split="train", streaming=True)

with open(f"runs/agent_{name}.jsonl", "w") as file:
    for number, document in enumerate(documents.take(COUNT)):
        right = read_right(json.loads(document["ground_truth"])["gt_parse"])
        try:
            result = run_agent(document["image"], client, env["IA_VLM_MODEL"])
            saved = {
                "right": right,
                "invoice": result["document"].model_dump(),
                "first": result["log"]["first"],
                "log": result["log"],
            }
            mark = result["log"]["calls"]
        except ExtractionError as error:
            print(number, "no usable answer:", error)
            saved = {"right": right, "invoice": None, "first": None, "log": None}
            mark = "x"
        file.write(json.dumps(saved) + "\n")
        print(f"{number}:{mark}", end=" ", flush=True)
