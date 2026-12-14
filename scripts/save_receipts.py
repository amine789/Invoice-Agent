from datasets import load_dataset

NUMBERS = [66, 74, 97, 98]

receipts = load_dataset("podbilabs/sroie-donut", split="train", streaming=True)

for number, receipt in enumerate(receipts.take(100)):
    if number in NUMBERS:
        receipt["image"].convert("RGB").save(f"data/receipt_{number}.jpg")
        print("saved receipt", number)