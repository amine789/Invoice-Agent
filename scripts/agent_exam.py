import json
import sys
from datasets import load_dataset
from dotenv import dotenv_values
from openai import OpenAI
from invoice_agent.vlm import ExtractionError
from invoice_agent.agent import run_agent
from invoice_agent.eval.sources import DATASETS
from invoice_agent.ingest import cap_size, to_data_url


COUNT = 100
name = sys.argv[1]
address, read_right = DATASETS[name]

env = dotenv_values(".env")
client = OpenAI(base_url=env["IA_VLM_BASE_URL"], api_key=env["IA_VLM_API_KEY"], timeout=90)
documents = load_dataset(address, split="train", streaming=True)
file = open(f"runs/agent_{name}.jsonl", "w")

for number, document in enumerate(documents.take(COUNT)):
    right = read_right(json.loads(document["ground_truth"])["gt_parse"])
    url = to_data_url(cap_size(document["image"]))
    try:
        result = run_agent([url], client, env["IA_VLM_MODEL"])
        invoice = result["invoice"].model_dump()
        log = {key: value for key, value in result.items() if key != "invoice"}
    except ExtractionError as error:
        print(number, "no usable answer:", error)
        invoice = None
        log = None
    file.write(json.dumps({"right": right, "invoice": invoice, "log": log}) + "\n")
    print(f"{number}:{log['calls'] if log else 'x'}", end=" ", flush=True)

file.close()
