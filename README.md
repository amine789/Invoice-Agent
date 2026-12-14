# InvoiceAgent

**A self-hosted AI agent that reads invoices and receipts, checks its own answers, and
knows when to ask for help.**

A vision-language model reads the page. Plain code then checks what it says, because a
model can be wrong without showing it. The goal: fix what can be fixed automatically, and
send only the doubtful documents to a person.

> **Work in progress, launch on 5 January 2027.** Extraction, evaluation and the first
> check work today. The repair loop and the review routing are next.

## How it works

```mermaid
flowchart LR
    A[PDF or photo] --> B[Page pictures]
    B --> C[Qwen2.5-VL on vLLM]
    C --> D[Structured invoice]
    D --> E{Checks}
    E -->|all good| F[Accepted]
    E -.->|problem found| G[Ask the model again]
    G -.-> C
    E -.->|still a problem| H[Review by a person]

    classDef planned stroke-dasharray: 5 5
    class F,G,H planned
```

Dashed parts are planned. The model runs on a rented GPU under our control, so no document
goes to an external AI service.

## Results so far

The model alone, **without the agent**: the baseline the agent has to beat. First 100
documents of each dataset, measured on 14 December 2026.

| Field | Invoices | SROIE receipts | CORD receipts |
|---|---|---|---|
| Total | 98 / 98 | 97 / 100 | 87 / 98 |
| Net amount, tax | 99 / 99 each | – | – |
| Date | 99 / 99 | 90 / 100 | – |
| Invoice number | 98 / 98 | – | – |
| Company | – | 96 / 100 | – |
| Address | – | 85 / 99 | – |
| Seller (name and address) | 94 / 99 | – | – |
| Tax ID | 64 / 98 | – | – |
| IBAN with a valid check number | 96 / 99 | – | – |

"–" means the dataset has no answer for this field, or it isn't scored there. Fields
without a right answer are not counted, so some columns have fewer than 100.

**How to read these numbers**

- The invoices are computer-generated and tidy. 100% there says little about real invoices.
- Two runs on the same 100 receipts gave 3 different answers out of 400, although the
  temperature is 0. One point more or less is not an improvement.
- The scoring rules were improved on these same documents. The final score will come from
  documents that were never looked at.

## What the mistakes taught us

- **Check the exam before blaming the model.** The date score on receipts was 61% at first.
  28 of the 39 mistakes came from our own scoring rule, not from the model.
- **The dataset can be wrong too.** 29 of 99 "right" IBANs fail their own check number, so
  we count valid check numbers instead of comparing with them.
- **Missing is better than wrong.** All missing dates can be found without knowing the
  right answer. A wrong total looks like any other number.
- **Simple arithmetic isn't enough.** On two receipts, the model added the tax a second
  time. "Items + tax = total" would have confirmed the wrong amount.

## Speed and cost

One simple test invoice on an RTX 4090 ($0.89 per hour), one request at a time:

| | Measured |
|---|---|
| Time per invoice | 4.5 s, including the internet |
| Writing speed | 164 tokens per second |
| Cost per 1,000 invoices | $1.11 |
| Invoices that fit in GPU memory at once | 62 calculated from the measured cache (predicted: 74) |

The prediction, the measurement and the reason for the gap are in
[docs/gpu_maths.md](docs/gpu_maths.md).

## Try it

You need Python 3.11 or 3.12. The tests run without a GPU:

```bash
git clone https://github.com/amine789/Invoice-Agent.git
cd Invoice-Agent
python3 -m venv .venv
.venv/bin/pip install -e ".[dev]" datasets
.venv/bin/pytest
```

To run the evaluation, you also need a vLLM server with Qwen2.5-VL. Copy the settings, then
enter your server's address and key in `.env`:

```bash
cp .env.example .env
mkdir -p runs
.venv/bin/python scripts/exam.py sroie     # asks the model, saves every answer
.venv/bin/python scripts/score.py sroie    # counts the points, needs no GPU
```

The other datasets are `invoices` and `cord`. They are downloaded from Hugging Face and are
not part of this repository.

<details>
<summary>Renting the GPU on Runpod</summary>

`scripts/gpu.py` rents an RTX 4090 with the settings in `scripts/pod_settings.json`. It
needs `RUNPOD_API_KEY` in `.env`, and a Runpod secret called `vllm_api_key` with the same
value as `IA_VLM_API_KEY`.

```bash
.venv/bin/python scripts/gpu.py start      # asks first, costs money
.venv/bin/python scripts/gpu.py status     # is the model ready?
.venv/bin/python scripts/gpu.py stop       # deletes it, so it costs nothing
```

</details>

## What is where

| Path | Content |
|---|---|
| `src/invoice_agent/ingest.py` | PDF or photo to page pictures |
| `src/invoice_agent/vlm.py` | pictures to the model, structured answer back |
| `src/invoice_agent/schema.py` | the fields of an invoice |
| `src/invoice_agent/checks.py` | finds problems without knowing the right answer |
| `src/invoice_agent/eval/` | scoring rules and datasets |
| `specs/` | what each module must do, written before the code |
| `docs/proofs.md` | where every chosen number comes from: guess, derived or proven |

## Roadmap

- [x] Read PDFs and photos
- [x] Structured extraction with a self-hosted model
- [x] Evaluation on three datasets
- [ ] Checks: missing fields (done), IBAN check number, arithmetic, "is it really printed?"
- [ ] Agent loop: ask again when a check fails
- [ ] Review routing, with a curve of automation against accuracy
- [ ] Inference experiments: image size, prefix caching, batching, quantization
- [ ] API, MCP server, deployment

Details are in [roadmap.md](roadmap.md).

## Datasets

- [SROIE](https://huggingface.co/datasets/podbilabs/sroie-donut): scanned receipts
- [CORD v2](https://huggingface.co/datasets/naver-clova-ix/cord-v2): photos of Indonesian receipts (CC BY 4.0)
- [Invoices](https://huggingface.co/datasets/katanaml-org/invoices-donut-data-v1): computer-generated invoices (MIT)
