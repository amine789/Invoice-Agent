"""Read 100 documents with OCR and save the words and their positions.

Usage: .venv/bin/python scripts/ocr_exam.py sroie
"""

import json
import sys

from datasets import load_dataset
from rapidocr import RapidOCR

from invoice_agent.eval.sources import DATASETS

COUNT = 100
name = sys.argv[1]
address, read_right = DATASETS[name]
documents = load_dataset(address, split="train", streaming=True)
read = RapidOCR()

with open(f"runs/ocr_{name}.jsonl", "w") as file:
    for number, document in enumerate(documents.take(COUNT)):
        right = read_right(json.loads(document["ground_truth"])["gt_parse"])
        result = read(document["image"].convert("RGB"))
        print(result)
        words = []
        if result.txts is not None:
            for text, box in zip(result.txts, result.boxes):
                words.append({"text": text, "box": box.tolist()})
        file.write(json.dumps({"right": right, "words": words}) + "\n")
        print(number, end=" ", flush=True)
