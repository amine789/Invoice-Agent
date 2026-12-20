# InvoiceAgent

**A self-hosted AI agent that reads invoices and receipts, checks its own answers, and
knows when to ask for help.**

A vision-language model (Qwen2.5-VL-7B, served with vLLM) reads the page. Plain code then
checks what it says, because a model can be wrong without showing it. Where a check finds
a problem, an OCR tool reads the page and the model fills only the flagged fields. What
still doesn't pass goes to a person.

> **Work in progress, launch on 5 January 2027.** The agent, the evaluation and the
> throughput measurements are done. Inference experiments and deployment are next.

## How it works

```mermaid
flowchart LR
    A[PDF or photo] --> B[Qwen2.5-VL on vLLM]
    B --> C[Structured document]
    C --> D{Checks}
    D -->|all good| E[Accepted]
    D -->|problem| F[OCR reads the page]
    F --> G[Model fills only the flagged fields]
    G --> H{Checks again}
    H -->|passes| E
    H -->|still a problem| I[Review by a person]
```

The model runs on a rented GPU under our control, so no document goes to an external AI
service.

**The checks** (no right answer needed):
- a required field is missing (vendor, invoice number, date, total)
- on receipts: total = cash − change
- the IBAN's check digits are wrong
- an invoice has no IBAN, but OCR finds one printed on the page

**Design decisions**
- **Verify, don't retry.** Asking the model to "look again" recovered 0 of 17 missing
  fields. OCR finds printed text mechanically; the model only picks the right value from it.
- **A fix is kept only if it passes the check.** Otherwise the first answer stays and the
  document goes to review.
- **A fixed workflow, not ReAct.** The checks already decide the next step, so a model
  choosing its own tools would add cost and unpredictability
  ([ADR-009](docs/handbook.md)).
- **Few-shot examples for the document type.** Three short examples in the prompt raised
  correctly typed receipts from 66 to 77 of 100, measured by removing only the examples.

## Results on unseen documents

Documents 100–199 of each dataset, run once with the final agent on 18 December 2026.
Documents 0–99 were used to develop the prompt and the checks.

| SROIE receipts | Score |
|---|---|
| Total | 98 / 99 |
| Date | 96 / 100 |
| Company | 94 / 100 |
| Address | 92 / 100 |

| Invoices | Score |
|---|---|
| Total | 97 / 100 |
| Net amount | 99 / 99 |
| Tax | 100 / 100 |
| Date | 100 / 100 |
| Invoice number | 99 / 100 |
| Vendor tax ID | 100 / 100 |
| IBAN with valid check digits | 99 / 99 |
| Seller (name and address) | 94 / 100 |
| Customer (name and address) | 96 / 100 |
| Customer tax ID | 100 / 100 |

Fields without a right answer in the dataset are not counted, so some rows have fewer than
100. Each number comes from one run.

**What the agent added:** the OCR step recovered all 7 IBANs the model had left empty
(92 → 99), and fixed 2 of 5 flagged receipt totals. The loop ran on 5 receipts and 7
invoices out of 200.

## What the mistakes taught us

- **The model writes fields in schema order.** With `total` before `net_amount`, it put the
  net amount into the total (97 → 64). Putting the amounts in printed order fixed it.
- **Rules belong next to the field they're about.** The model decides the document type in
  its first word. Moving the rule onto that field (plus examples) took correctly typed
  receipts from 19 to 77 of 100.
- **An empty slot isn't neutral.** Without a field for the tax number, the model wrote it
  into the address (10 of 20 address errors).
- **Check the exam before blaming the model.** 28 of 39 early date "mistakes" came from our
  own scoring rule.
- **The dataset can be wrong too.** 29 of 99 "right" IBANs fail their own check digits, so
  we count valid check digits instead.

## Throughput and latency

100 SROIE receipts on one RTX 4090 ($0.89 per hour), with B documents sent at the same
time (20 December 2026):

| At once | Documents per second | Per GPU hour | Latency p95 | GPU cost per 1,000 |
|---|---|---|---|---|
| 1 | 0.53 | 1,900 | 3.0 s | $0.47 |
| 4 | 2.02 | 7,300 | 3.5 s | $0.12 |
| 16 | **4.39** | **15,800** | 5.7 s | **$0.06** |
| 64 | 3.96 | 14,300 | 16.8 s | $0.06 |

- **Batching gives 8× the throughput** on the same GPU, because the weights are read once
  per step and shared by every document.
- **It flattens at about 16 at once.** Reading the pictures (prefill) fills the GPU's
  calculators; beyond that, documents only wait longer.
- **Predicted before measuring** from the model's architecture and the GPU's limits (the
  roofline): the memory each document needs, how many fit (about 75), and where
  throughput stops growing. The prediction, the measurement and why they differ are in
  [docs/gpu_maths.md](docs/gpu_maths.md).

## Try it

You need Python 3.11 or 3.12. The tests run without a GPU:

```bash
git clone https://github.com/amine789/Invoice-Agent.git
cd Invoice-Agent
python3 -m venv .venv
.venv/bin/pip install -e ".[dev,ocr]" datasets
.venv/bin/pytest
```

To run the agent, you also need a vLLM server with Qwen2.5-VL. Copy the settings, then
enter your server's address and key in `.env`:

```bash
cp .env.example .env
mkdir -p runs
.venv/bin/python scripts/agent_exam.py sroie                # runs the agent, saves every answer
.venv/bin/python scripts/score.py agent_sroie               # counts the points, needs no GPU
.venv/bin/python scripts/agent_exam.py sroie --parallel 16  # throughput and latency
```

The other dataset is `invoices`. Datasets are downloaded from Hugging Face and are not part
of this repository.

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
| `src/invoice_agent/agent.py` | the agent loop: read, check, OCR, fill, check again |
| `src/invoice_agent/vlm.py` | pictures to the model, structured answer back |
| `src/invoice_agent/ocr.py` | OCR on the CPU: printed words, lines, IBANs |
| `src/invoice_agent/checks.py` | finds problems without knowing the right answer |
| `src/invoice_agent/schema.py` | the fields of an invoice and a receipt |
| `src/invoice_agent/ingest.py` | PDF or photo to page pictures |
| `src/invoice_agent/eval/` | scoring rules and datasets |
| `docs/handbook.md` | concepts and design decisions (ADRs) |
| `docs/gpu_maths.md` | memory, throughput and roofline: predicted and measured |

## Roadmap

- [x] Read PDFs and photos
- [x] Structured extraction with a self-hosted model
- [x] Evaluation, with a final test on unseen documents
- [x] Checks: missing fields, IBAN check digits, cash − change, IBAN printed but missing
- [x] Agent loop: OCR tool, fill only the flagged fields, review routing
- [x] Throughput and latency at 1, 4, 16 and 64 documents at once
- [ ] Inference experiments: AWQ vs FP16, prefix caching, image size
- [ ] API, Docker, load test

## Datasets

- [SROIE](https://huggingface.co/datasets/podbilabs/sroie-donut): scanned receipts
- [Invoices](https://huggingface.co/datasets/katanaml-org/invoices-donut-data-v1): computer-generated invoices (MIT)
