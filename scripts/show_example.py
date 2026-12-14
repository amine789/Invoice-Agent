import json

from datasets import load_dataset

NAME = "naver-clova-ix/cord-v2"

documents = load_dataset(NAME, split="train", streaming=True)

for document in documents.take(1):
    right = json.loads(document["ground_truth"])["gt_parse"]
    print(json.dumps(right, indent=2))
    document["image"].convert("RGB").save("data/cord_example.jpg")