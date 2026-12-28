# InvoiceAgent

![Python 3.11](https://img.shields.io/badge/python-3.11-3776AB?logo=python&logoColor=white)
![vLLM](https://img.shields.io/badge/served%20with-vLLM-30A2FF)
![Qwen2.5-VL-7B](https://img.shields.io/badge/model-Qwen2.5--VL--7B--AWQ-6A4CE2)
![FastAPI](https://img.shields.io/badge/API-FastAPI-009688?logo=fastapi&logoColor=white)
![Docker](https://img.shields.io/badge/container-Docker-2496ED?logo=docker&logoColor=white)
![Tests](https://img.shields.io/badge/tests-pytest%2C%20no%20GPU%20needed-0A9EDC?logo=pytest&logoColor=white)

**A self-hosted AI agent that reads invoices and receipts, checks its own answers, and
knows when to ask for help.**

A vision-language model (Qwen2.5-VL-7B, served with vLLM) reads the page. Plain code then
checks what it says, because a model can be wrong without showing it. Where a check finds
a problem, an OCR tool reads the page and the model fills only the flagged fields. What
still doesn't pass goes to a person.

> **Work in progress, launch on 5 January 2027.** The agent, the evaluation, the picture-size
> and prefix-cache experiments, the web service, the Docker image and the load test are done.

## At a glance

| | |
|---|---|
| **Accuracy on unseen documents** | totals 98 / 99 on receipts, 97 / 100 on invoices; dates 96–100 |
| **Throughput on one RTX 4090** | 4.39 documents per second, **8×** the one-at-a-time rate |
| **GPU cost** | about **$0.06 per 1,000 documents** at full batching |
| **Agent loop** | the OCR tool recovered **7 of 7** IBANs the model had left empty |
| **Under load** | at 6 requests/s: a crash without load shedding; with it, fast 503s and no crash |
| **Performance numbers** | predicted from theory first, then measured; the gaps are explained in [docs/gpu_maths.md](docs/gpu_maths.md) |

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

## Inference performance

![Throughput and p95 latency against the number of documents sent at once](docs/images/batching.png)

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

### Smaller pictures: faster only while accuracy holds

![Throughput and accuracy at three picture sizes](docs/images/picture_size.png)

- **Fewer pixels, fewer tokens.** The model turns each 28 × 28 pixel square into one token,
  so half the width and height leaves a quarter of the image tokens.
- **Half size was 1.67× faster**, close to the predicted 1.75×, but the address dropped
  from 87 to 60 of 100.
- **Quarter size was slower than half.** The model missed more, so the OCR fix-up ran on
  51 documents instead of 23, on the CPU, and ate the GPU savings.
- **The agent uses full size (1,600 px).** The lesson: a smaller picture saves GPU time
  only while accuracy holds.

### Prefix caching: the saving predicted in seconds

Every request starts with the same 1,209 prompt tokens. With vLLM's prefix cache, their
KV is computed once and reused.

| | Predicted | Measured |
|---|---|---|
| Documents per second, cache on | 4.73 | 2.69 |
| Documents per second, cache off | 3.09 | 2.14 |
| Extra time for 100 documents with the cache off | 11.1 s | 9.5 s |

The saving in seconds matches; the percentage is smaller (20% instead of 35%) because the
real total includes OCR, the vision encoder and the network, which the cache doesn't touch
(Amdahl's law).

## The service

A FastAPI web service in a Docker image: `POST /extract` takes a picture or a PDF and
returns the fields, the review decision and the time of every step. `GET /health` also
checks that the model answers.

| Answer | When |
|---|---|
| `200` | the fields, `review`, `still_wrong`, and the steps with their timings |
| `400` | not a PDF, PNG or JPG, or a broken file |
| `401` | missing or wrong `X-API-Key` |
| `502` | the model answered, but the answer was unusable |
| `503` | the model isn't reachable, or the service is busy (load shedding) |
| `504` | the model took longer than 90 s |

**No retries inside the service:** the caller decides. Retrying at two layers turns one
failure into many calls to a model that is already struggling.

### Load test: why the service refuses work on purpose

![Documents served and p95 latency against requests sent per second](docs/images/load_test.png)

- **Without a limit,** requests piled up in memory. Latency reached 50 s at 5 requests/s,
  and at 6/s the container died (most likely out of memory).
- **With at most 32 documents in progress,** request 33 gets a `503` at once. At 6
  requests/s the service kept serving 4.0 documents/s and refused 87 requests fast,
  instead of crashing.
- **Why 32:** Little's law gives about 16 in progress at the GPU's limit (3.2 documents/s ×
  about 5 s); twice that leaves room for slow documents. It's a guess from measured
  numbers, not a measurement.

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

<details>
<summary>Running the web service with Docker</summary>

`.env` also needs `IA_SERVICE_API_KEY`, the key callers send. Only the 4 settings the
service needs go into the container:

```bash
docker build -t invoice-agent .
docker run --rm -p 8001:8000 --env-file <(grep -E '^(IA_SERVICE_API_KEY|IA_VLM_)' .env) invoice-agent

curl localhost:8001/health
curl -H "X-API-Key: $IA_SERVICE_API_KEY" -F "file=@receipt.jpg" localhost:8001/extract
.venv/bin/python scripts/load_test.py --rates 1 2 3   # open-loop load test
```

</details>

## What is where

| Path | Content |
|---|---|
| `src/invoice_agent/api.py` | the web service: `/extract`, `/health`, load shedding |
| `src/invoice_agent/agent.py` | the agent loop: read, check, OCR, fill, check again |
| `src/invoice_agent/vlm.py` | pictures to the model, structured answer back |
| `src/invoice_agent/ocr.py` | OCR on the CPU: printed words, lines, IBANs |
| `src/invoice_agent/checks.py` | finds problems without knowing the right answer |
| `src/invoice_agent/schema.py` | the fields of an invoice and a receipt |
| `src/invoice_agent/ingest.py` | PDF or photo to page pictures |
| `src/invoice_agent/eval/` | scoring rules and datasets |
| `Dockerfile` | the service in a container: slim image, non-root user |
| `scripts/load_test.py` | open-loop load test of the service |
| `docs/handbook.md` | concepts and design decisions (ADRs) |
| `docs/gpu_maths.md` | memory, throughput and roofline: predicted and measured |

## Roadmap

- [x] Read PDFs and photos
- [x] Structured extraction with a self-hosted model
- [x] Evaluation, with a final test on unseen documents
- [x] Checks: missing fields, IBAN check digits, cash − change, IBAN printed but missing
- [x] Agent loop: OCR tool, fill only the flagged fields, review routing
- [x] Throughput and latency at 1, 4, 16 and 64 documents at once
- [x] Inference experiments: picture size, prefix caching
- [x] Web service, Docker image, load test, load shedding
- [ ] Inference experiment: AWQ vs FP16

## Datasets

- [SROIE](https://huggingface.co/datasets/podbilabs/sroie-donut): scanned receipts
- [Invoices](https://huggingface.co/datasets/katanaml-org/invoices-donut-data-v1): computer-generated invoices (MIT)
