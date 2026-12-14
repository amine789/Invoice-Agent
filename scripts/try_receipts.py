from datasets import load_dataset
import json


receipts = load_dataset("podbilabs/sroie-donut", split="train", streaming=True)
for receipt in receipts.take(5):
    answers = json.loads(receipt["ground_truth"])["gt_parse"]
    print(answers["total"], answers["date"], answers["company"])