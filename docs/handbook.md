# InvoiceAgent Engineering Handbook

Key engineering concepts and architecture decisions of InvoiceAgent, in plain language.

**Last updated:** 17 Dec 2026

# Part 1: The architect's checklist

Ask these questions before building any component:

1. What problem does it solve?
2. What depends on it?
3. What are the options, and their trade-offs?
4. How can it fail?
5. How will we measure it?
6. What does it cost?
7. How hard is it to change later?

**Rule:** the more parts depend on something, the earlier and more carefully it is designed.

# Part 2: Concepts

## C1. Schema

**Definition.** A description of what data must look like: which fields exist, their types, and which are required. It is a contract: data that does not match is rejected.

**Our schema.** There are two kinds of document, and each has its own class:

![The data schema](images/data_schema.png)

**How to read it.**
- **Solid arrow = inherits.** The lower class gets every field of the one above and adds its own. The amounts sit in each type, in the order they are printed, because the model writes fields in schema order (see ADR-004). `Invoice` and `Receipt` start from `Document`; `Party` starts from `Shop`, and `Vendor` from `Party`.
- **Dashed arrow = contains** (*composition*). The field holds that class instead of plain text.
- **The vendor:** `Document` contains a `Shop`, so both types have one. A receipt keeps it. An invoice replaces it with a `Vendor`, which is a `Shop` plus tax ID and IBAN.

**Example.** The same kind of answer for two documents:

```
Receipt                               Invoice
-------                               -------
document_type   "receipt"             document_type    "invoice"
vendor.name     "Corner Shop"         vendor.name      "Schulz GmbH"
vendor.address  "Main Street 5"       vendor.address   "Hauptstr. 12, Berlin"
issue_date      "12/03/2018"          vendor.vat_id    "DE123456789"
vat_amount      null                  vendor.iban      "DE89 3704 0044 0532 ..."
total           "8.20"                invoice_number   "RE-2026-0457"
cash            "10.00"               customer.name    "Müller Consulting"
change          "1.80"                net_amount       "124,80 €"
                                      total            "148,51 €"   (and so on)
```

`null` means "not found on the page". Only `document_type` and `vendor` must be there; everything else may be `null`, so the model never has to invent a value.

**How a reply becomes the right class.**

```
model's reply (JSON text)
        |
        v
DOCUMENT.validate_json(reply)      looks at document_type
        |
        +-- "invoice" --> Invoice object
        +-- "receipt" --> Receipt object
        +-- anything else --> error
```

`DOCUMENT = TypeAdapter(Invoice | Receipt)` is the sorter. It also writes the JSON Schema that tells vLLM which two shapes are allowed.

**Why it matters.** It is the shared language of the whole system: model output, checks, agent and evaluation all use it. Changing it later means changing all of them.

**Interview line.** "The schema is the contract for the whole pipeline. Each document type has its own class, and every field in it can be scored against a right answer."

## C2. Pydantic

**Definition.** A Python library to define a schema as typed classes (`BaseModel`). It does four things: **describe** the shape, **validate** data, **convert** types (`"25.50"` → `25.5`), and **export** a JSON Schema.

**Example.**

```python
Invoice.model_validate(data)    # check data; raises ValidationError if wrong
Invoice.model_json_schema()     # JSON Schema to send to vLLM
```

**Why it matters.** One definition, used everywhere, so the parts of the system cannot drift apart.

**Interview line.** "Pydantic is my single source of truth: it validates data and generates the JSON Schema for constrained decoding."

## C3. JSON

**Definition.** A text format for structured data: objects `{}` with keys and values, lists `[]`, strings, numbers, `true`/`false`, `null`.

**JSON vs Python dict.** A JSON object looks like a dict (keys mapped to values), but a dict lives in Python's memory, while JSON is *text* that can be saved, sent and read by any language.

**Example.** The model's output:

```json
{"vendor_name": "ACME GmbH",
 "invoice_number": "2024-117",
 "date": "03.12.2026",
 "total": 25.50,
 "line_items": [
   {"description": "Widget", "quantity": 2, "unit_price": 10.0, "amount": 20.0}
 ]}
```

**Why it matters.** It is the format every component (model, API, database, UI, MCP clients) exchanges.

## C4. Structured output (constrained decoding)

**Definition.** The model writes one token at a time. With structured output, vLLM blocks every token that would break the schema, so the output is **always valid JSON** of the right shape.

**Input vs output.**

```
Pydantic class ------> JSON Schema --+
                                     +--> vLLM + Qwen2.5-VL
page image + prompt -----------------+          |
                                                v
              Invoice object <-- Pydantic <-- JSON with values
```

The JSON Schema is the empty form (rules, no values). The output is the filled-in form.

**Limit.** It guarantees the *shape*, not the *truth*: a valid JSON can still contain a wrong total. That is why the agent has check tools.

**Interview line.** "Constrained decoding guarantees valid JSON but not correct values, so I validate the content with deterministic checks."

## C5. Serialization

**Definition.** Turning data in memory into text or bytes (serialize), and back (deserialize).

**Example.**

```python
text = json.dumps({"total": 25.5})           # dict -> JSON text
data = json.loads(text)                      # JSON text -> dict
inv  = Invoice.model_validate_json(text)     # JSON text -> validated Invoice
```

**Why it matters.** Every boundary between components (model → worker → database → API → UI) is a serialize/deserialize step, and a common place for bugs.

## C6. Composition and cohesion

**Definition.** *Composition:* building a class out of other classes. *DRY (Don't Repeat Yourself):* write each piece of knowledge once. *Cohesion:* things used together live together.

**When a group of fields gets its own class:**
1. **It repeats:** vendor and customer have the same fields → one `Party` class, used twice.
2. **It is used together:** the vendor's IBAN is compared together with the vendor's identity → it lives in `Party`.

Fields that neither repeat nor form a group stay flat.

**Interview line.** "Vendor and customer share one Party type, so checks like VAT validation work on either side."

## C7. Project setup basics

| Term | Definition | In InvoiceAgent |
|---|---|---|
| **Virtual environment** | A private Python install with its own packages, per project | `.venv/`, Python 3.11 |
| **Dependencies** | Outside libraries the code uses | Listed in `pyproject.toml`; heavy ones (OCR) are optional extras |
| **Environment variables** | Settings passed in from outside the code | `IA_VLM_BASE_URL`, `IA_MAX_PAGES`; template in `.env.example` |
| **`.gitignore`** | Files git must never track | `.venv/`, `.env` (secrets), `data/` (licensed), `runs/` |
| **Linter (ruff)** | A tool that reads code and finds mistakes without running it | `.venv/bin/ruff check src/` caught a missing import (`F821 Undefined name`) |
| **Package / src layout** | A folder of importable code (`__init__.py`), kept in `src/` apart from tests and docs | `src/invoice_agent/`, imported as `from invoice_agent.schema import Invoice` |

**Interview line.** "The code is an installable package configured by environment variables, so the same build runs locally and on k3s."

## C8. YAGNI ("You Aren't Gonna Need It")

**Definition.** Do not build for a problem you have not measured. Start with the simplest design; add complexity only when data shows it is needed.

**Example.** A separate document-type router was not built. The single model call already returns `document_type`; a router is added only if the evaluation shows poor accuracy on one type.

**Interview line.** "I considered a router, measured first, and only add complexity where the numbers justify it."

## C9. Automated tests (pytest)

**Definition.** Code that checks other code. Each test runs a function with a known input and asserts the expected output. `pytest` finds and runs every `test_*.py` file with one command.

**Example.**

```python
@pytest.mark.parametrize(("text", "expected"), [
    ("1.234,56", 1234.56),
    ("-12,00", -12.0),
])
def test_parse_amount(text, expected):
    assert parse_amount(text) == expected
```

Run: `.venv/bin/pytest`. *Parametrize* runs one test with many inputs. *xfail* marks a known limitation (the ambiguous `"1.234"`), so it is documented without breaking the run.

**Why it matters.** Every later change (new fields, a better parser) is checked in seconds, so nothing breaks silently. A test that fails for the wrong reason proves nothing: always check *why*.

**Interview line.** "Parsing and schema rules are covered by unit tests, including known limitations marked as expected failures."

## C10. HTTP API (client, server, endpoint)

**Definition.** A *server* is a program that waits for requests. A *client* is a program that sends them. *HTTP* is the common language between them. An *API* defines which requests the server accepts, and an *endpoint* is one address for one job.

**Example.** `vlm.py` is the client, vLLM is the server:

```
POST  http://localhost:8000/v1/chat/completions
      |      |         |    |
      |      machine   port endpoint (the job: answer a chat)
      HTTP, not encrypted
```

- **OpenAI-compatible API:** vLLM accepts the same requests as OpenAI's API. The `openai` library works with our own server by changing `base_url`; nothing goes to OpenAI.
- **HTTPS** is HTTP with encryption. Plain HTTP is fine inside one machine (`localhost`). Between our laptop and a rented GPU, invoices need HTTPS or an SSH tunnel.

**Interview line.** "The model runs behind an OpenAI-compatible HTTP API, so I can swap the model or the engine without changing the client code."

## C11. Caching

**Definition.** Keep the result of expensive work, so it doesn't have to be done again. The risk is a *stale* result: the input changed, but the old answer is returned.

| Cache | What is kept | Reused when |
|---|---|---|
| KV cache (I4) | keys and values of earlier tokens | writing the next token of the same request |
| Prefix cache (I7) | KV cache of the shared start | another request starts with the same tokens |
| Result cache (planned) | the model's full answer, on disk | the same document, prompt and model run again |

**Interview line.** "Three caches at three levels: within a request, across requests, and across evaluation runs."

## C12. Running cloud machines safely

- **Pod:** a rented GPU machine on Runpod. You pay for the time it is rented, not for the work it does.
- **Infrastructure as code:** the machine's settings are in a file (`scripts/pod_settings.json`), not clicked together on a website. Every start is identical, so results can be compared.
- **Least privilege:** a key gets only the rights it needs. If it leaks, less can go wrong.
- **Stop is not delete:** a stopped Pod can still cost money for its disk. We delete it and then check that the list is empty.

| Command | What it does |
|---|---|
| `scripts/gpu.py start` | shows the price, asks, rents the GPU |
| `scripts/gpu.py status` | running? model ready? |
| `scripts/gpu.py stop` | deletes it and checks that it is gone |

**HTTP status codes** say how a request went:

| Code | Meaning |
|---|---|
| 200 | fine |
| 401 | the key is missing or wrong |
| 403 | the key is known, but not allowed to do this |
| 404 | doesn't exist |
| 5xx | the server has a problem |

**Interview line.** "The GPU setup is a file in the repo, so anyone can reproduce my measurements with one command."

# Part 3: Inference concepts

Each concept ends with **Test it in**: the experiment that measures it. Rule: **predict the number first, then measure, then explain the gap.**

**The one idea behind most of them:** HBM (GPU memory) bandwidth is the bottleneck. Batching shares weight reads, GQA shrinks KV-cache reads, FlashAttention avoids reading the N×N matrix, quantization shrinks weight reads.

## I1. Memory-bound vs compute-bound (roofline)

**Definition.** A step is *memory-bound* when the cores wait for data from HBM, and *compute-bound* when the cores are busy calculating. *Arithmetic intensity* = calculations per byte read. The *roofline* shows the limit: below the *ridge point* you are limited by bandwidth, above it by compute.

**In LLMs.** **Prefill** (reading the prompt and image) processes many tokens at once: compute-bound. **Decode** (writing the answer) produces one token per step and must read all weights each time: memory-bound.

**Test it in.** Experiment 1 (image resolution drives prefill cost) and Experiment 3.

**Interview line.** "Prefill is compute-bound, decode is memory-bound, so they need different optimisations."

## I2. Decode speed estimate

**Definition.** One request in decode reads every weight once per token, so: tokens per second ≈ memory bandwidth ÷ model size in bytes.

**Example.**

```
7B in FP16  ~ 14 GB   A10 (~600 GB/s)  ->  ~40 tokens/s per request
7B in AWQ   ~ 4-5 GB  A10 (~600 GB/s)  ->  ~120-150 tokens/s per request
```

**Measured (13 Dec, RTX 4090).** Each step reads 4.48 GB of weights and 0.19 GB of KV cache. At 1,008 GB/s that takes at least 4.6 ms; we measured 6.2 ms, or 162 tokens/s. So about 75% of the bandwidth is really used.

**Test it in.** Experiment 4 (FP16 vs AWQ vs FP8): compare the estimate with the measurement.

**Interview line.** "Single-stream decode speed is bounded by bandwidth over model size, which is why 4-bit weights speed it up roughly 3-4x."

## I3. Batching

**Definition.** Running many requests together. In decode, the weights are read from HBM **once per step and shared by every request in the batch**, so 32 requests get 32 tokens for the cost of one weight read. *Continuous batching* (vLLM) adds and removes requests at every step instead of waiting for a whole batch to finish.

**Where it stops.**
1. The step becomes **compute-bound** (the ridge point is reached).
2. The **KV cache fills memory**: each request has its own cache, which is not shared.
3. **Reading the KV cache takes over**: each step also reads every request's cache. With long inputs, this limit can come before the compute limit; Experiment 3 will show whether it does for us. Formulas: `docs/gpu_maths.md`.

**Test it in.** Experiment 3 (concurrency 1, 4, 16, 64): throughput rises, then flattens; latency rises.

**Prediction for Experiment 3** (written 20 Dec 2026, before the parallel run)

1. **Documents that fit at once:** 215,728 tokens of KV cache (measured 13 Dec) ÷ tokens per document (18 Dec logs): SROIE about 2,700 in + 150 out = 2,850, so **75**; invoices about 3,600 + 230 = 3,830, so **56**. At 64 at once, some invoices wait.
2. **Work per document:** 2 calculations (multiply, add) × 7 billion weights × 2,850 tokens ≈ **40 trillion**. Reading is about 95% of it, writing about 5%.
3. **GPU speed:** RTX 4090 about 165 trillion per second on the spec sheet; assumed **80 trillion** in practice (half: a guess, to check).
4. **Ceiling:** 80 ÷ 40 = **about 2 documents per second, 7,200 per GPU hour**.
5. **Where it flattens:** around **16 at once**; beyond that, latency rises and throughput barely grows.

| At once | Throughput | Latency per document |
|---|---|---|
| 1 | about 0.65 docs/s (**measured** 20 Dec, `run_one.py`, 5 SROIE receipts after a warm-up one) | 1.3–2.0 s |
| 4 | about 1.5 docs/s | a bit higher |
| 16 | about 2 docs/s | clearly higher |
| 64 | about 2 docs/s | much higher (queue) |

**Why one at a time is slow:** writing is memory-bound (all 6.7 GB of weights loaded per token, for one document), so the calculators wait. In a batch, one load serves every document, and the arithmetic becomes the limit.

**Interview line.** "Weight reads are shared across the batch, so throughput rises with batch size. It flattens when KV-cache reads dominate, the compute roofline is reached, or the KV cache no longer fits."

## I4. KV cache and GQA

**Definition.** During decode, the model stores the keys (K) and values (V) of all previous tokens so it does not recompute them: the *KV cache*. *GQA (grouped-query attention)* lets several query heads share one K/V head, which shrinks the cache.

**Formula and example** (Qwen2.5-7B: 28 layers, 4 KV heads, head_dim 128, FP16):

```
size = 2 (K,V) x layers x kv_heads x head_dim x bytes x tokens
per token:  2 x 28 x 4 x 128 x 2 bytes  = 57,344 bytes ~ 56 KB
8,000 tokens:                             ~ 0.46 GB
without GQA (28 KV heads): 7x bigger      ~ 3.2 GB
```

**The memory budget.** The KV cache gets what is left on the GPU, and that decides how many invoices can run at the same time. Predicted on 13 Dec, before starting vLLM:

| Step | Calculation | Result |
|---|---|---|
| Usable memory | 24 GB x 0.9 | 21.6 GB |
| Left for the KV cache | 21.6 - 7 (weights, overhead) | 14.6 GB |
| Tokens that fit | 14.6 GB / 56 KB | about 260,000 |
| 1-page invoices at once | 260,000 / 3,500 | 74 |
| Same at 300 DPI, not shrunk | 260,000 / 12,300 | 21 |

- **Measured (13 Dec):** 11.52 GiB = 12.4 GB, **215,728 tokens**, so 62 one-page invoices instead of 74.
- **Why lower:** besides the weights (6.67 GiB), vLLM reserves working memory for calculations (2.54 GiB) and CUDA graphs (0.43 GiB). That is 10.4 GB together, not 7.
- **Fits is not the same as fastest:** with many requests at once, each one gets its answer more slowly. Experiment 3 finds the best number.
- **vLLM's own "maximum concurrency"** assumes every request uses the longest allowed length, so it is lower: 13 requests of 16,384 tokens.

**Test it in.** Experiment 3: predict the maximum concurrency from free memory ÷ KV cache per request; check it in vLLM's logs.

**Interview line.** "GQA cuts the KV cache 7x on Qwen2.5-7B, which is what lets dozens of long requests share one GPU."

## I5. FlashAttention

**Definition.** An *IO-aware* attention kernel. Standard attention writes the full N×N score matrix to HBM and reads it back several times. FlashAttention loads tiles of Q, K, V into fast on-chip **SRAM**, does matmul → softmax → matmul there in **one fused kernel**, and writes only the output. *Online softmax* (a running max and sum, corrected tile by tile) makes the tiling possible.

**Key point.** It does **not** reduce calculations. It is faster because it reduces HBM reads and writes. Using less memory (O(N) instead of O(N²)) is a side effect.

**Test it in.** Long inputs: multi-page documents and high image resolution (Experiment 1).

**Interview line.** "FlashAttention doesn't reduce FLOPs; it reduces HBM traffic by fusing attention into one kernel over SRAM tiles."

## I6. PagedAttention

**Definition.** vLLM splits the KV cache into small blocks and gives a request a new block only when it needs one, like an operating system does with memory pages.

**Example.** Without it, a request with a limit of 16,384 tokens reserves space for all of them, even if it uses 3,500: about 79% is wasted. With blocks, it takes about what it uses. That is why about 62 invoices fit at once and not 13 (calculated from the measured cache size).

**Test it in.** Experiment 3: watch the KV-cache usage in vLLM's logs while the number of requests grows.

**Interview line.** "PagedAttention doesn't make the KV cache smaller; it stops reserving memory that is never used."

## I7. Prefix caching and TTFT

**Definition.** *TTFT (time to first token)* is the wait until the model writes its first token; it is mostly prefill. *Prefix caching* reuses the KV cache of an identical start, so that part of the prefill is skipped.

**Example.** Our instructions and schema (783 tokens, measured) are the same for every invoice, so they come before the pages. The page (about 2,300 tokens) differs and is always computed. At most 783 of 3,078 input tokens can be saved, about 25%.

**Measured (13 Dec).** The same invoice sent again: prefill drops from 0.43 s to 0.03 s. That is the best case, because the page is reused too. **Trap:** a speed test that repeats one document measures the cache, not the GPU.

**Test it in.** Experiment 2: TTFT with prefix caching on and off. The agent loop should gain more, because a retry can reuse the pages too.

**Interview line.** "I put the fixed instructions before the images so every request shares a prefix."

## I8. Speculative decoding

**Definition.** A way to make decode faster without changing the answer: a cheap "draft" guesses the next few tokens, and the big model checks them all in one pass.

**The problem it solves.** Decode writes 1 token per step, and each step reads all ~7 GB of weights. The GPU spends most of its time moving weights, not computing (memory-bound, I1).

**How it works.**
1. **Guess:** the draft proposes the next k tokens, for example 4.
2. **Check:** the big model checks all k in **one pass**, like a small prefill, so the weights are read once instead of k times.
3. **Keep:** the guesses it agrees with are kept, up to the first wrong one, where it puts its own token.

**Example (our JSON answer).** The draft guesses `"total": "12`. The big model agrees with the first 3 tokens and not the 4th: 3 accepted + 1 corrected = 4 tokens in one pass instead of 4 passes.

**Why the answer doesn't change.** The big model checks every token, so the output is exactly what it would have written alone, just in fewer passes.

**Where the guesses come from** (all supported by vLLM):
- a **small model** of the same family (for example a 0.5B Qwen);
- **n-gram:** copy text that already appeared in the prompt;
- **EAGLE / Medusa:** small extra heads trained on the big model.

**When it helps.**

| Situation | Effect | Why |
|---|---|---|
| Small batches (memory-bound) | helps a lot | spare compute for the checking |
| Big batches (compute-bound) | helps less, can slow down | no spare compute left: our case at 16 at once (Run 2) |
| Predictable output | high acceptance | our JSON is a good fit: keys, quotes, braces are easy to guess |

**Not measured in this project.** We run at 16 at once, near compute-bound, where the gain would be small.

**Interview line.** "Decode is memory-bound, so speculative decoding trades spare compute for fewer weight reads: a cheap draft proposes k tokens, the big model verifies them in one pass, and the output is unchanged. It pays off at low batch sizes and predictable outputs, and much less once you're compute-bound."

# Part 4: Decisions

## ADR-001: Python 3.11

**Decision.** The project runs on Python 3.11.

**Why.** ML libraries ship ready-made packages for older Python versions first; 3.15 is too new.

**Rejected.** Python 3.15.

## ADR-002: Datasets are never committed

**Decision.** `data/` and `runs/` are git-ignored; only code and metrics are published.

**Why.** DocILE, SROIE and CORD are licensed.

**Rejected.** Committing sample documents.

## ADR-003: Configuration through environment variables

**Decision.** All settings come from `IA_*` environment variables, read with `pydantic-settings`.

**Why.** The same code runs on a laptop, a rented GPU and k3s; secrets stay out of git.

**Rejected.** Hard-coded constants; a YAML config file.

## ADR-004: Schema structure

**Changed on 17 Dec 2026.** The first version was one large class for every document type. It is replaced by one class per type.

**Decision.** Two classes, `Invoice` and `Receipt`, built on a shared `Document`. A field exists only if our datasets have a label (a right answer) for it. The drawing is in C1.

| Field | Invoice | Receipt | Labels come from |
|---|---|---|---|
| vendor name, address | yes | yes | Invoices (as one text), SROIE |
| issue_date | yes | yes | Invoices, SROIE |
| total | yes | yes | Invoices, SROIE, CORD |
| vat_amount | yes | yes | Invoices, CORD |
| vendor tax ID | yes | | Invoices |
| vendor IBAN | yes | | Invoices (many labels are invalid, so we test the check digits) |
| invoice_number, net_amount | yes | | Invoices |
| customer name, address, tax ID | yes | | Invoices |
| cash, change | | yes | CORD |

`document_type` has no label of its own, but the answer is known: SROIE and CORD are all receipts, the third dataset is all invoices.

**Required fields** are enforced by the agent, not by the schema:

```python
REQUIRED_FIELDS = {
    "invoice": ["vendor.name", "invoice_number", "issue_date", "total"],
    "receipt": ["vendor.name", "total"],
}
```

**Changed on 18 Dec 2026, after the first run with this schema:**
- *No required date on receipts.* Most CORD receipts print no date, so 99 of 99 went through OCR and a second call for nothing, and all ended in review.
- *Field order.* `total` came before `net_amount`, and the model put the net amount into the total (invoice totals fell from 97 to 64 of 98). The model writes fields in schema order, so the amounts now follow the printed order: net, tax, total.
- *Receipt listed first:* tested, changed nothing (81 of 100 SROIE receipts still called "invoice"). Undone.
- *Type rule on the field, plus examples in the prompt:* the model writes `document_type` first, so the rule now sits on that field, and the prompt shows three short examples ("TAX INVOICE ... CASH ... CHANGE → receipt"). SROIE receipts typed right: 19 → 77 of 100, CORD 73 → 100 of 100.
- *Tax ID back on receipts* (`vendor: Party`): not scored, but without a place for it, the model wrote "GST Reg No: ..." into the address (10 of 20 address errors). An exception to "no label, no field": the field keeps wrong text out of a scored one.

**Why.**
- **No label, no field:** without a right answer, a wrong value would go unnoticed and we could not claim the field works.
- **One class per type:** a receipt is never asked for an IBAN or a customer, so the agent does not search for things that cannot be there.
- **Cash and change have their own place:** the old schema had no field for them, and the model sometimes put the cash into `total`. They also allow a check: total = cash - change.
- **Still one model call:** the model writes `document_type` first, and that choice decides which fields may follow.
- **Every field optional:** a required field forces the model to invent a value it cannot read. `null` makes the gap visible to the agent.
- **Values stored as printed** (`"148,51 €"`, `"03.12.2026"`): code converts them later, so reading errors (model) stay separate from conversion errors (code).
- **Identifiers are strings:** they contain letters (`RE-2026-0457`), and `int("000457")` loses leading zeros.

**Known limits.**
- Every document must be an invoice or a receipt. A letter or a credit note is forced into one of the two.
- If the model picks the wrong type, the fields of the other type are lost. On 15 Dec, with the old schema, it called 63 of 100 SROIE receipts "receipt", so this number has to be watched.

**Removed.** Credit notes and "other" documents, currency, due date and customer IBAN (no labels); line items (labels exist, but we do not score them).

**Rejected.**
- *Required fields in the schema:* forces invented values.
- *A separate first call to choose the type:* doubles the calls, and the single call can choose it as well.
- *Typed fields filled by the model* (`total: float`): mixes reading and converting.

## ADR-005: Project scope: agent + inference, no UI

**Decision.** InvoiceAgent covers two stories on one workload: **agent** (checks, repair, routing, automation-vs-accuracy curve) and **inference** (cost and speed of a self-hosted VLM). Kept: evaluation harness, agent, inference experiments, load test, API, MCP server, deployment. Dropped: review UI.

**Inference experiments** (each scored on field accuracy, done when one chart + one sentence):
1. Image resolution vs accuracy vs tokens
2. Prefix caching on vs off (prompt and schema are shared by every document)
3. Concurrency sweep: throughput vs latency (continuous batching)
4. FP16 vs AWQ vs FP8: speed, memory, accuracy
5. Structured output on vs off: latency overhead

**Why.**
- Target roles include AI inference jobs; the agent results alone are the wrong evidence for them.
- Both stories share the vLLM server and the evaluation harness: every speed-up needs an accuracy number, and the agent needs cost numbers.
- Human review without a UI: the MCP server returns review reasons and a page image with the doubtful field boxed.

**Rejected.** Agent-only scope (weak for inference roles); review web UI (time better spent on experiments).

## ADR-006: At most 4 pages, longer documents go to review

**Decision.** The model reads the first 4 pages (`max_pages = 4`). A longer document is flagged for review with the reason, for example "7 pages, only 4 read".

**Why.**

- Each A4 page costs about 2,300 visual tokens (about 0.13 GB of KV cache), so the limit protects cost and concurrency.
- The limit only matters for long documents: a 1-page invoice costs the same at any limit.
- The total is often on the last page. Flagging means a missing total is never accepted unnoticed.

**Rejected.** Dropping extra pages silently (wrong invoices without a warning); a limit of 10 (about 1.3 GB of KV cache for one document).

**Revisit** after counting the DocILE documents with more than 4 pages: if there are many, a higher limit is cheaper than human review.

**Status.** Decided 12 Dec 2026; the flag is coded with the review routing.

## ADR-007: `null` triggers a repair, at most 3 model calls

**Decision.** The model returns `null` for a value it can't read, never a guess. A `null` in a required field triggers a repair in the agent loop. A document gets at most 3 model calls (the first plus 2 retries), then it goes to review.

**Why.**

- The loop can only repair what it knows is broken. A `null` is always visible; a wrong invoice number or date often isn't.
- Only required fields (`REQUIRED_FIELDS`) trigger a repair: a receipt without a due date is normal.
- The limit (*retry budget*) caps the cost: at most about 3 times a normal document.
- Counting happens only in the loop. If `vlm` retried as well, the two limits would multiply.

**Rejected.** Best guess (looks correct, so nobody checks it); retries inside `vlm`.

**Revisit** after the evaluation: if the third call rarely fixes anything, lower the limit to 2 calls.

**Update 17 Dec 2026.** Measured: asking again with the same picture recovered none of the 17 empty dates and totals on SROIE. The loop is being redesigned, see `agent.py` in Part 5.

## ADR-008: RTX 4090 for all GPU runs

**Decision.** All experiments run on one NVIDIA RTX 4090 (24 GB), rented on Runpod's secure cloud. Backup: the L4, same chip generation but slower.

**Why.**

1. **Memory:** 24 GB fits the uncompressed model (FP16) needed for Experiment 4.
2. **Software support:** vLLM's table lists AWQ and FP8 for its generation (Ada).
3. **Memory bandwidth:** decode is memory-bound, so bandwidth limits the speed of one request.
4. **One GPU for all runs:** results from different GPUs can't be compared.

| GPU (24 GB) | Price/hour | Bandwidth | AWQ + FP8 in vLLM's table |
|---|---|---|---|
| **RTX 4090** | $0.89 | 1,008 GB/s | yes |
| L4 | $0.69 | 300 GB/s | yes |
| RTX PRO 4000 | $0.57 | 672 GB/s | generation not listed |
| RTX 3090 | $0.50 | not checked | AWQ only |

Prices: Runpod secure cloud, 13 Dec 2026. Bandwidth: NVIDIA product pages; RTX 4090 from Tom's Hardware.

**Rejected.** RTX PRO 4000: cheaper, but its generation (Blackwell) isn't in vLLM's table, and a user reported slowdowns on this card (one report, April 2026). RTX 3090: no FP8 support.

**Trade-off.** $0.32 more per hour than the RTX PRO 4000, and availability was low on 13 Dec.

**Interview question: "Why did you choose the RTX 4090?"**

Two steps:

1. **Which generation? Ada, the safe choice.** vLLM documents both formats we need, AWQ and FP8. In an experiment, an immature chip would be a *confounding factor*: if FP8 were slow, we couldn't tell whether the format or the chip was the reason.
2. **Which card within Ada? The RTX 4090.** Its memory is more than 3 times faster than the L4's, for $0.20 more per hour, and decode is limited by memory bandwidth.

**Be precise about Blackwell:** it is *not listed* in vLLM's quantization table, which is not the same as *not supported*. It runs, but a user reported performance problems.

**In a company** serving millions of invoices, the cheaper Blackwell card could be worth some days of tuning.

**Answer.** "Ada for reliable results, and the 4090 for its memory speed. I checked software support before comparing hardware: a cheaper GPU isn't cheaper if the engine doesn't run well on it."

## ADR-009: A fixed workflow, not ReAct

**Decision.** The agent loop stays a fixed workflow: read → checks → OCR → fill the flagged fields → checks again → review. The model does not choose its own tools (no ReAct). Decided 18 Dec 2026, before building anything.

**What ReAct would be.** The model writes a thought and picks an action (`ocr`, `fill`, `finish`), we run it and send back the result ("observation"), and it repeats until it says finish or a step limit is reached.

**Why not.**

1. **The checks already decide the next step.** A missing field or a failed check always leads to the same action: read the page with OCR and fill the gap. There is no choice for a model to make.
2. **Only two tools.** ReAct pays off when there are many tools and the right order depends on the document. With OCR and fill, the order is always the same.
3. **Little left to fix.** The loop ran on 13 of 300 documents (run 3, 18 Dec). Most remaining errors are rounding (RM7.72 vs RM7.70), wrong labels and character misreads: no tool fixes them.
4. **What it would cost:** more calls and tokens per document, answers that differ from run to run, and harder tests.

| | Fixed workflow (built) | ReAct (rejected) |
|---|---|---|
| Who picks the next step | our code, from the checks | the model |
| Model calls per document | 1, or 2 on a problem | 1 + up to N steps |
| Same input, same steps | yes | not guaranteed |
| Tested with | fake model, fixed answers | would need fake multi-step conversations |

**Trade-off.** A fixed workflow can't handle a case we didn't foresee, such as a wrong value that no check catches (SROIE receipt 98: 38.41 instead of 73.55). Those go unnoticed, not to review.

**When I'd change this.** With more tools (zoom into a region, look up a vendor, a second model), or when the right next step depends on the document and can't be decided by a rule.

**Interview question: "Why didn't you use an agent framework or ReAct?"**

**Answer.** "I started with the simplest loop that works: checks decide, OCR reads, the model fills only what's flagged. I considered ReAct, but the checks already decide the next step, the loop runs on 4% of documents, and the remaining errors are label noise. A model picking tools would add cost and unpredictability without a measurable gain. I'd use ReAct when the order of steps really depends on the input."

## ADR-010: The API: error codes and no retries

**Decision.** `src/invoice_agent/api.py` (FastAPI) answers each failure with its own code, and does not retry calls to the model. Decided 23 Dec 2026.

**Error codes.** Each code tells the caller whose problem it is:

| Code | When | Whose problem |
|---|---|---|
| `400` | not a picture or PDF, or a broken file | the caller's file |
| `401` | missing or wrong `X-API-Key` | the caller's key |
| `502` | the model answered, but the answer is unusable (cut off, not valid JSON) | the model |
| `503` | the model is not reachable, or 32 documents are already in progress ("busy") | the network or the GPU is down, or too much load: retry later |
| `504` | the model took longer than 90 s | the model is too slow |

`502` was added while building: it's the standard code for "the server behind me gave a bad answer".

**No retries (`max_retries=0`).** The OpenAI client retries twice by default.

1. **Retry at one layer only.** If the service retries 2 times and the caller also retries 2 times, one failure becomes 3 × 3 = 9 calls to the model. Under load this piles up and makes a slow GPU slower (a "retry storm").
2. **The caller decides.** The caller, or a gateway in front, knows whether a retry is worth it.
3. **A known worst case.** A caller waits at most 90 s, not up to about 270 s (3 tries × 90 s). 90 s is far above the measured p95 (11 s at 16 at once).

**Other API choices (same day).**
- The key goes in a header (`X-API-Key`), read from an environment variable (ADR-003): `.env` on the laptop, a Kubernetes Secret in production. It is checked before any work, with `secrets.compare_digest`.
- `/health` also asks vLLM for its model list, and answers `503` if the model doesn't reply (a readiness check, not only liveness).
- `/extract` is a plain `def`: FastAPI runs each request in its own thread, so many requests wait for the model at the same time and vLLM batches them (Run 2).
- A PDF uses page 1 only for now: `run_agent` takes one picture.

**Load shedding: at most 32 documents in progress (added 23 Dec, after the load test).**

*What happened.* The load test sent requests at fixed rates through the Docker service:

| Rate sent | Throughput | Average wait | p95 | Errors |
|---|---|---|---|---|
| 4/s | 3.57/s | 4.9 s | 12.4 s | none |
| 5/s | 3.21/s | 26.9 s | 49.8 s | none |
| 6/s | 3.14/s | 8.6 s | 22.0 s | 172 of 360 got no answer |
| 8/s | 0 | – | – | all 480 got no answer |

*Why it crashed (most likely; the container's log ended without an error, the pattern of a program killed for memory, not proven).*

1. The GPU finishes about 3.2 documents per second: its ceiling.
2. At 5–6 per second, more arrived than left, so the number waiting kept growing (at 5/s about 135: 5/s × 27 s, Little's law).
3. The service accepted all of them, and each waiting request holds memory: the upload, the decoded picture (a big receipt is 10–30 MB as pixels), OCR's work for some.
4. Past the 8.3 GB Docker had on the laptop, the system killed the container. Then every request failed.

*Analogy.* A restaurant with one cook who makes 3 meals a minute. If 6 customers come in every minute and the door never closes, the room fills until the building is closed and nobody eats. A host at the door saying "full, come back in 5 minutes" turns some away, but the kitchen keeps serving.

*What the limit does.* A counter in `api.py` (`MAX_IN_PROGRESS = 32`, a `threading.BoundedSemaphore`):
- at most 32 `/extract` requests in progress;
- request 33 gets `503 "busy: too many documents in progress, try again later"` at once: no memory used, no waiting;
- the key is checked first, so callers without a key never take a place;
- the place is always given back, also after an error (`try` / `finally`);
- `/health` is never refused.

Without the limit, at 6/s: everything crashed, 0 answers per second. With it: the GPU's maximum (about 3.2/s), plus fast 503s for the rest.

*Why 32* (a guess from measured numbers, not measured):
- **Lower bound, about 16:** at the limit, in progress = 3.2/s × about 5 s ≈ 16 (Little's law), the same 16 where Run 2 flattened. Fewer, and the GPU sometimes waits for work.
- **Above 16, extra requests only wait:** with 32 in progress the wait is about 32 ÷ 3.2 = 10 s, with 64 about 20 s.
- **2 × 16** leaves room for slow documents (OCR plus a second call) and uneven arrivals, keeps the wait near 10 s, and stays far below what crashed (about 135) and FastAPI's 40 threads.
- **To check:** the load test again at 6/s and 8/s. Expected: about 3.2/s, p95 near 10 s, fast 503s, no crash.

*Checked (23–24 Dec), with the counter.*

| Pod | Rate sent | Throughput | Average | p95 | 503s |
|---|---|---|---|---|---|
| A (EU-RO-1) | 6/s | 1.36/s | 19.0 s | 63.6 s | 235 of 360 |
| A (EU-RO-1) | 8/s | 1.35/s | 24.5 s | 73.6 s | 349 of 480 |
| B (control) | 3/s | 2.82/s | 4.1 s | 9.4 s | 0 of 180 |
| B (control) | 6/s | 4.00/s | 6.8 s | 19.3 s | 87 of 360 |

*Conclusion.*
1. **No crash:** at 6/s and 8/s the service stayed up, and every error was a fast 503 from the counter. Memory after the run: 4.65 of 7.75 GB, with at most 32 in progress, so about 135 would not have fit (supports the memory explanation).
2. **Below the limit, the counter costs nothing:** pod B at 3/s, all 180 requests answered.
3. **Above the limit, throughput stays at the pod's maximum:** pod B at 6/s finished 4.00/s and refused the rest.
4. **Pods differ a lot:** the same 6/s test gave 1.36/s on pod A and 4.00/s on pod B. Pod A's low number was the machine, not the counter. Compare only runs on the same pod.
5. **Against the "why 32" prediction:** average wait 6.8 s, within Little's law's 32 ÷ 4.0 = 8 s. p95 19 s, not the expected ~10 s: the slowest 5% (OCR plus a second call) wait longer than the average suggests.

*Why not uvicorn's `--limit-concurrency`.* Tested on a small slow app: it counts open connections, not requests being worked on. With a limit of 10 and 20 requests arriving together, only 2 got through: the refused requests still count while their connections are open.

**Interview question: "What happens when more requests arrive than the GPU can handle?"**

**Answer.** "Without protection, the queue grows until memory runs out: my load test killed the container at 6 requests per second, when the GPU's ceiling was about 3.2. So the service sheds load: at most 32 in progress, sized with Little's law from the measured ceiling, and the rest get an immediate 503 they can retry. Throughput stays at the GPU's maximum and the wait stays bounded."

**Interview question: "What happens when the model is down or slow?"**

**Answer.** "Each failure gets its own code: 503 if the model is unreachable, 504 after 90 seconds, 502 if it answers with something unusable, so the caller knows whether to fix the input or retry later. The service itself never retries: retrying at several layers multiplies the load exactly when the GPU is struggling, so the caller or the gateway decides."

# Part 5: Files

## ingest.py (ingestion)

**Definition.** *Ingestion* takes raw input in whatever form it arrives and converts it into the one format the rest of the system expects. `ingest.py` turns a document into page pictures, because Qwen2.5-VL takes images, not PDF files.

```
invoice.pdf  ->  ingest.py  ->  [picture page 1, picture page 2]  ->  model
```

**`load_pages`: PDF to a list of page pictures**

- *What:* opens the PDF, renders each page at `dpi` (150) and returns the pictures, at most `max_pages` (4).
- *Returns:* `list[Image.Image]`, one picture per page, in page order.
- *Why render:* the model reads pixels, so digital PDFs and scans go through the same path.
- *Why a page limit:* every A4 page at 150 DPI costs about 2,800 visual tokens.
- *Why `min(len(doc), max_pages)`:* a 1-page invoice must not crash when the limit is 4.

**`cap_size`: shrink a picture that is too big**

- *What:* if the longest side is over `max_side` (1600 px), resizes the picture. Smaller pictures are returned unchanged.
- *Returns:* `Image.Image`, one picture: the smaller copy, or the original if it already fits.
- *Why:* tokens grow with the number of pixels. A 4000x3000 phone photo costs about 15,300 tokens; at 1600x1200 it costs about 2,400.
- *Why one scale for both sides:* different scales would stretch the text and cause misreadings.
- *Why never enlarge:* more tokens, but no new detail.

**`to_data_url`: picture to text**

- *What:* saves the picture as PNG in memory, encodes the bytes as base64 and adds the prefix `data:image/png;base64,`.
- *Returns:* `str`, one string: the prefix followed by the picture as base64 text.
- *Why base64:* the picture is sent inside a JSON request, and JSON can only hold text. The cost is about 33% more data.
- *Why PNG, not JPEG:* PNG keeps every pixel exactly; JPEG compression can blur small digits.
- *Why in memory:* no temporary files to clean up, and no customer documents left on disk.

**Known limitation.** Pages after `max_pages` are still dropped without a warning; the review flag (ADR-006) comes with routing.

**Interview question: "Why not just extract the information with pypdf or another PDF library?"**

pypdf extracts text, not information:

| | Output |
|---|---|
| pypdf | `Schulz GmbH 12.11.2026 26.11.2026 100,00 19,00 119,00` |
| What we need | `due_date = 26.11.2026`, `total = 119,00` |

- Something still has to work out what each value means: rules per vendor layout, or a model.
- A scan or phone photo without a text layer gives pypdf nothing to extract.
- For digital PDFs, pypdf plus a text model is a valid, cheaper option, and its characters are exact.

**Answer.** "pypdf gives me text, not fields. I'd still need a model to work out what each value means, and it returns nothing on a scan without a text layer. For digital PDFs, pypdf plus a text model is a valid, cheaper option. I chose images because they cover every document with one path."

**Evidence.** Baseline A (OCR text + text model) against Baseline B (picture + Qwen2.5-VL) on the same documents. Results: to be added.

**Interview question: "Why do you encode the image as base64?"**

The request to the model is JSON, and JSON can only hold text. Base64 writes the bytes of the PNG as plain letters, so the picture fits inside the request. It is only needed on the way in: what comes back is already text.

```
IN   {"model": "...",
      "messages": [ instructions + "data:image/png;base64,iVBOR..." ]}
                              |
                              v
                     vLLM + Qwen2.5-VL
                              |
                              v
OUT  {"choices": [ {"message": {
        "content": "{\"vendor\": ..., \"total\": \"119,00\"}" }} ]}
```

The reply has two layers of JSON: the outer one is the API's envelope; the inner one, in `content`, is the invoice, written to match the `Invoice` schema.

- **Not more efficient:** about 33% more data (4 letters for every 3 bytes).
- **Nothing is lost, nothing is hidden:** the server decodes exactly the same PNG. Base64 is not compression and not encryption.
- **No extra visual tokens:** the model sees the decoded pixels, not the letters.
- **Rejected:** a link to the picture (the invoice would have to be hosted where the server can reach it); raw file upload (this chat API expects JSON).

**Answer.** "The API takes JSON, so the image has to be text. Base64 adds about 33% to the request size, but I expected inference to dominate the latency, so I chose the simplest option that works with the API."

## vlm.py (talking to the model)

**Definition.** Sends the page pictures and the instructions to Qwen2.5-VL on vLLM and returns a checked `Invoice`, with the tokens and the time it took.

```
urls -> build_messages -> request to vLLM -> cut off? -> valid Invoice? -> Extraction
```

**`build_messages`: rules and pictures in the API's format**

- *What:* puts the instructions and the schema in the `system` message and the pages in the `user` message.
- *Returns:* `list[dict]`, the two messages. It sends nothing.
- *Why instructions first:* every request starts with the same tokens, which vLLM can reuse (prefix caching).
- *Why the schema is in the text too:* `response_format` enforces the shape, but doesn't show the model our descriptions.

**`extract`: one model call, checked**

- *What:* sends the request, measures the time, refuses a cut-off or invalid reply.
- *Returns:* `Extraction`: `invoice`, `input_tokens`, `output_tokens`, `seconds`.
- *Why check "cut off" first:* half a JSON is also invalid, but the fix is different (a higher token limit).
- *Why `model_validate_json`:* it turns the reply text into an `Invoice` and checks the shape, not the truth.
- *Why a dataclass for `Extraction`:* Pydantic checks data from outside; our own code puts these four values together, so a plain box is enough.

**Interview question: "What happens when a document or the model fails?"**

| Problem | Who raises | Who handles it |
|---|---|---|
| Broken file | `ingest`: `ValueError` | the loop over documents |
| Bad reply | `vlm`: `ExtractionError` | the agent loop: repair, then review |
| Server down | the `openai` library's own error | the loop: pause the run |

**Answer.** "Modules raise errors, the loop over documents catches them. One corrupt invoice is recorded and the other 999 continue. A server that is down is a different error, so it isn't mistaken for a bad document." This is called *fault isolation*. Status: the errors are coded and tested; the loop comes with `eval`.

**First real result (13 Dec).** On a test invoice we made ourselves, vendor, customer, dates, amounts and all 3 line items were correct. The IBAN came back as `null` although it is printed. One invoice proves that the parts work together, not how accurate the model is; that is the evaluation's job.

## agent.py (the agent loop)

**Status (17 Dec 2026).** This is the design. Built so far: `missing_fields`, `empty_fields` and `valid_iban` in `checks.py`. The OCR library (RapidOCR, runs on the CPU) is installed and tried on a few receipts. Zoom, proof and the new loop are not written yet.

**Definition.** The agent reads a document, checks the result, and looks closer only where something is wrong.

**The idea.** The agent does not trust the model. Every value needs proof on the page.

![The agent loop](images/agent_loop.png)

**Why the first version (15 Dec) was not enough.** It told the model "the date is missing, look again" and sent the same picture. On SROIE it recovered none of the 17 empty dates and totals. On CORD it retried 98 of 100 receipts, mostly for a date that is not printed (8.0 s instead of 2.2 s per document). Asking again is not the same as looking closer.

**The steps**

1. **Read.** The model sees the page and fills in the schema.
2. **Check.** Our code looks for problems (table below). No problem: accept.
3. **Locate.** OCR lists every printed word with its position. We search it for clues such as "Date", "Tax" or "IBAN".
4. **Zoom.** Our code cuts that part out of the *original* picture, so the text is sharper than in the first look.
5. **Read again.** The model reads only that part. The answer fills the gap, and we check again.

When the step limit is reached and a problem is left, the document goes to human review with the reason.

**The checks, and what they tell the model**

| Check | Finds | Signal to the model |
|---|---|---|
| `missing_fields` | a required field is empty | "this should be there, look carefully" |
| `empty_fields` | any other field is empty | "only if it is printed, don't force it" |
| `valid_iban` | a misread IBAN | "the check digits are wrong" |
| cash check (planned) | total is not cash - change | "these amounts don't fit together" |
| proof (planned) | a value OCR did not see on the page | "this may be invented or misread" |

A concrete reason instead of "look again" is called *reflection*.

**The tools**

| Tool | What it does | Cost |
|---|---|---|
| OCR | returns the printed words and their positions | no GPU needed |
| zoom | returns one part of the page in full detail | one short model call to read it |

**Why OCR and the model fit together**

| | OCR | Vision model |
|---|---|---|
| Invents values | hardly ever | can |
| Misreads characters | yes | yes |
| Knows which number is the total | no | yes |
| Gives exact positions | yes | roughly |

OCR finds and proves; the model understands.

**Memory**

- *For this document:* what was already looked at and found, so the agent does not zoom into the same place twice. Thrown away afterwards.
- *For each document type:* required fields and example layouts (few-shot). The examples are made up, never taken from our test documents.

**What can go wrong**

- **OCR misses faint text.** "Not found by OCR" raises suspicion; it never deletes a value.
- **A wrong value can still be printed.** If the model gives the cash as the total, OCR confirms that number. Only the cash check catches it.
- **The zoom lands in the wrong place.** The checks run again, and the step limit stops the loop.

**What we measure before building on it**

1. Does OCR see the right answers? Bar: at least 90% for total and date (a guess at what is useful).
2. Do smaller first pictures lose accuracy? If not, zoom has nothing to win back.
3. Agent vs one call: correct fields, invented values, tokens and seconds per document.

**Open decision.** Who chooses the next step: our code (fixed order, as drawn) or the model (tool calling)? We build the fixed order first and compare.

**Interview story: why the agent uses OCR**

1. **I saw the problem.** I asked the model to look again, and it recovered none of the 17 empty dates and totals on SROIE.
2. **I looked for the reason.** A language model gives the most *likely* answer, and it can't reliably check itself. Asking the same model again is like asking a witness to confirm their own statement. (This is the likely explanation; the retry result is measured, the reason is not proven.)
3. **I chose a tool that is weak in different places.** OCR does not understand the page, but it rarely invents anything, and it knows where every word is.
4. **I let code decide.** Check digits, cash - change, and proof that the value is printed.

**Interview line.** "I don't ask the model if it's sure. I check whether the page agrees."

**Questions to expect**

- **"How much did it help?"** Not measured yet. The OCR test and the comparison with one call will give the number; until then this is an idea, not a result.
- **"Why not OCR alone?"** On one receipt OCR reads 60.31, 60.30 and 70.30 and can't tell which one is the total. The model understands, OCR proves. There, cash - change decides: 70.30 - 10.00 = 60.30.

## api.py (the web service)

**What it is.** A small web server around the agent. Another program sends a picture or PDF, and gets the fields back as JSON. Decisions: ADR-010.

```
caller --(service key)--> api.py on the laptop --(model key)--> vLLM on the GPU
```

**Try it for real, in 5 steps.**

**1. Make the service key** (once):
```
python3 -c "import secrets; print('IA_SERVICE_API_KEY=' + secrets.token_urlsafe(32))" >> .env
```
- `secrets.token_urlsafe(32)`: 32 random bytes written as text, safe to put in a header.
- `print('IA_SERVICE_API_KEY=' + ...)`: makes the line `IA_SERVICE_API_KEY=...`.
- `>> .env`: adds that line at the end of `.env` (one `>` would erase the file).
- The key never appears on screen, and `.env` is git-ignored.

**2. Start the GPU** (costs money until `stop`):
```
.venv/bin/python scripts/gpu.py start
.venv/bin/python scripts/gpu.py status
```
Repeat `status` until it says "The model is ready."

**3. Start the service** (in its own terminal; it keeps running):
```
.venv/bin/uvicorn invoice_agent.api:app --env-file .env --port 8001
```
- `uvicorn`: the server program that runs a FastAPI app.
- `invoice_agent.api:app`: the file (`invoice_agent/api.py`), then the object in it (`app`).
- `--env-file .env`: loads the keys and the model address from `.env` as environment variables.
- `--port 8001`: the "door number" on the laptop. The address becomes `localhost:8001`.
- Stop it with Ctrl+C.

**4. Call it** (from a second terminal):
```
export $(grep IA_SERVICE_API_KEY .env)
curl localhost:8001/health
curl -H "X-API-Key: $IA_SERVICE_API_KEY" -F "file=@data/receipt_74.jpg" localhost:8001/extract
curl -H "X-API-Key: $IA_SERVICE_API_KEY" -F "file=@data/test_invoice.pdf" localhost:8001/extract
```
- `grep IA_SERVICE_API_KEY .env`: finds the key's line in `.env`.
- `export $(...)`: makes it a variable in this terminal, so `$IA_SERVICE_API_KEY` means the key without typing or showing it.
- `curl`: sends an HTTP request from the terminal.
- `curl localhost:8001/health`: a GET request to `/health`. Expected: `{"status":"ok","model":...}`, or `503` if the model isn't ready.
- `-H "X-API-Key: ..."`: adds the header with the key.
- `-F "file=@data/receipt_74.jpg"`: attaches the file as an upload named `file`. The `@` means "the file at this path", not the text.
- Using `-F` makes curl send a `POST`, so the request goes to `POST /extract`.
- Expected: JSON with `document`, `review`, `still_wrong`, `steps` and `total_seconds`.

**5. Stop the GPU:**
```
.venv/bin/python scripts/gpu.py stop
```

## Dockerfile (the service in a container)

**What it is.** A recipe for an image: the service plus OCR, ready to run on any machine with Docker. The model is not inside: it stays on the GPU pod, and the service reaches it over the internet. No keys are inside: they are passed only when the container starts.

```
FROM python:3.11-slim
WORKDIR /app
COPY pyproject.toml README.md ./
COPY src/ src/
RUN pip install --no-cache-dir ".[serve,ocr]"
RUN python -c "from rapidocr import RapidOCR; RapidOCR()"
RUN useradd app
USER app
CMD ["uvicorn", "invoice_agent.api:app", "--host", "0.0.0.0", "--port", "8000"]
```

| Line | What it does |
|---|---|
| `FROM python:3.11-slim` | starts from the official Python 3.11 image, small version |
| `WORKDIR /app` | the folder inside the image where the next lines work |
| `COPY pyproject.toml README.md ./` | the list of libraries, and the README that `pyproject.toml` names |
| `COPY src/ src/` | the code |
| `RUN pip install ...` | the main libraries + `serve` (FastAPI, uvicorn) + `ocr`; `--no-cache-dir` keeps the image smaller. No vLLM, PyTorch or CUDA. |
| `RUN python -c "...RapidOCR()"` | starts OCR once while building: if a system library is missing, the build fails on the laptop, not the first flagged document in production ("fail early") |
| `RUN useradd app` / `USER app` | the service runs as a normal user, not root: less damage if someone takes control of it. After the installs, which need root. |
| `CMD [...]` | starts the service. A list, so stop signals reach uvicorn. `--host 0.0.0.0` accepts connections from outside the container (`localhost` inside a container means only the container itself). |

**`.dockerignore`.** Docker sends the whole project folder to its engine before building (the "build context"). `.dockerignore` keeps out `.env`, `data/`, `runs/`, `LOG.md`, the private PDF, `.venv/`, `.git/`, tests, docs and scripts.

**Run it, in 5 steps.**

**1. Build the image** (once, and after every code change):
```
docker build -t invoice-agent .
docker images invoice-agent
```
- `-t invoice-agent`: the image's name ("t" for tag).
- `.`: the project folder is the build context.
- The second command shows the image and its size (1.2 GB, 23 Dec).

**2. Start the GPU first**, and wait for "The model is ready":
```
.venv/bin/python scripts/gpu.py start
.venv/bin/python scripts/gpu.py status
```
`gpu.py start` writes the new pod's address into `.env`, and the container reads `.env` only when it starts. Started before the GPU, it keeps the old address and answers `503`: stop it and start it again.

**3. Start the container** (it keeps running):
```
docker run --rm -p 8001:8000 --env-file <(grep -E '^(IA_SERVICE_API_KEY|IA_VLM_)' .env) invoice-agent
```
- `--rm`: delete the container when it stops.
- `-p 8001:8000`: the laptop's port 8001 leads to the container's port 8000.
- `--env-file <(grep ...)`: only the 4 settings the service needs (`IA_SERVICE_API_KEY` and the `IA_VLM_...` lines), not `RUNPOD_API_KEY`, which can rent and delete GPUs. Rule: **least privilege**, give a program only the keys it needs.
- `invoice-agent`: the image to run.
- Stop it with Ctrl+C.

**4. Call it** (second terminal): the same curl commands as for `api.py`, on `localhost:8001`.
```
export $(grep IA_SERVICE_API_KEY .env)
curl localhost:8001/health
curl -H "X-API-Key: $IA_SERVICE_API_KEY" -F "file=@data/receipt_74.jpg" localhost:8001/extract
curl -H "X-API-Key: $IA_SERVICE_API_KEY" -F "file=@data/test_invoice.pdf" localhost:8001/extract
```
Tried 23 Dec: the same answers as without Docker. The invoice ran read → OCR → fill, so OCR works inside the slim image.

**5. Stop the GPU:**
```
.venv/bin/python scripts/gpu.py stop
```

**Interview question: "How do you handle secrets in the container?"**

**Answer.** "None are baked into the image: `.dockerignore` keeps `.env` out of the build, and the keys are passed as environment variables when the container starts, only the ones the service needs. In production they would come from a Kubernetes Secret; the code reads environment variables, so nothing changes."

# Part 6: vLLM

## V1. What vLLM does

**Definition.** vLLM is an *inference engine*: a server that loads a model onto a GPU and answers requests as fast as possible. We rent the GPU, vLLM runs the model, and `vlm.py` sends the requests.

**What it gives us:** continuous batching (I3), PagedAttention (I6), prefix caching (I7), structured output (C4) and an OpenAI-compatible API (C10).

## V2. How to check what vLLM supports

| Question | Where | Our answer |
|---|---|---|
| Is the model supported? | docs.vllm.ai, "Supported models" | yes: `Qwen2_5_VLForConditionalGeneration` |
| Does the format run on the GPU? | "Quantization", hardware table | AWQ and FP8 on Ada: yes |
| Is the feature there? | "Features" | structured outputs, image inputs: yes |
| What changed or broke? | GitHub releases and issues, forum | search for the GPU's name |

- **The model's technical name** is in its `config.json` on Hugging Face, under `architectures`.
- **The table lists chip generations, not cards:** RTX 30xx and A100 are Ampere, RTX 40xx and L4 are Ada, H100 is Hopper.
- **Check the version:** pages with `/latest/` describe the newest release.
- **Supported is not the same as fast, and not listed is not the same as not supported** (ADR-008).
- **The real proof is starting it:** the startup log shows the model and settings that were loaded.

## V3. Context limit (`--max-model-len`)

**Decision.** 16,384 tokens. It is the limit for **one request** and counts everything together, input and output:

```
16,384 tokens
|-- up to 4 pages            max. 12,996  (4 x 3,249 for the largest picture)
|-- the answer (max_tokens)          512
|-- instructions + schema          2,876 left (needs 783)
```

**It is our limit, not the model's.** The model's `config.json` allows 128,000. We set a lower limit on purpose:

| | 16,384 | 128,000 |
|---|---|---|
| Enough for our invoices? | yes | far more than we need |
| KV cache for one full request | about 0.9 GB | about 7.3 GB |
| Full requests in the measured 215,728 tokens | 13 | 1 |

- **A request that is too long** is refused with an error; no pages are cut off silently. The document goes on the list of failures and the others continue.
- **It is a maximum, not a reservation:** thanks to PagedAttention, a 1-page invoice takes only the memory it uses.
- **Measured with the model's tokenizer:** instructions and schema need 783 tokens, so they fit.

**Where `max_tokens` comes from.** 2,048 started as a round number. Measured on example answers, it safely fits about 28 line items:

| Line items | Tokens in the answer |
|---|---|
| 1 | 360 to 397 |
| 10 | 834 to 943 |
| 28 | 1,782 to 2,035 |
| 50 | 2,945 to 3,374 |

**Lowered to 512 (26 Dec, code review).** The schema no longer has line items, so the reason above is gone. The longest of 1,998 measured first replies was 264 tokens; 512 is about twice that (the margin is a guess). Normal replies run the same, because vLLM allocates KV only as tokens are written. A runaway reply (the model repeating itself) now stops after 512 tokens instead of 2,048 (`docs/proofs.md`, P2).

**Interview question: "Why not use the model's full 128,000 tokens?"**

**Answer.** "I derived the limit from the workload: four pages at the maximum size, the answer and the instructions fit in 16,384 tokens. A higher limit would let one oversized request take a large part of the KV cache that other requests need."

## V4. What the startup log tells us

| Line in the log | Our value (13 Dec) | Why it matters |
|---|---|---|
| Model loading took ... memory | 6.67 GiB | the weights, language and picture part |
| Available KV cache memory | 11.52 GiB | what is left for requests |
| GPU KV cache size | 215,728 tokens | how many invoices fit at once |
| Maximum concurrency for 16,384 tokens | 13.17x | the worst case: every request is as long as allowed |
| Default sampling parameters overridden | `repetition_penalty` 1.05 | a setting we didn't choose |

**Repetition penalty.** It makes tokens that already appeared less likely. That helps against endless repetition in chats, but an invoice repeats amounts for good reasons. Whether it hurts us is open: P13 in `docs/proofs.md`.

**Interview line.** "I read the startup log, because it shows the settings that are really active, including defaults I never set."

## V5. Prefix cache

**Definition.** The *prefix* is the beginning of a request. vLLM keeps its notes (the KV cache) about requests it has already read. If a new request **starts with exactly the same tokens**, vLLM reuses those notes and only reads the rest. It is switched on by default.

**It only works from the beginning.** As soon as one token is different, everything after it has to be read again. That is why our instructions come first and the picture second:

```
instructions + schema (the same every time)  | picture (different every time)
reused from the cache                        | has to be read
```

**It only saves reading time** (prefill). Writing the answer takes just as long.

**When we used it (13 Dec)**

| When | What happened |
|---|---|
| Same invoice sent a second time with `run_one.py` | vLLM recognised it. Its log showed a hit rate of 49.9%: of the tokens in the two requests, about half came from the cache, which is almost the whole second request. |
| Measuring the reading time | The cache would have given us a time that is far too short. So we made the picture one pixel smaller (1599 instead of 1600), and vLLM had to read it as a new one. |
| Exam with the receipts | The instructions are the same for every receipt, so vLLM should only have to read them once. Not measured yet. |

**Difference to the KV cache:** the KV cache helps *within* one request, the prefix cache *between* requests. More on this: C11 and I7.

**Interview line.** "I put the fixed instructions before the picture, so vLLM can reuse them for every document. And when I measure speed, I make sure the cache isn't giving me a wrong result."
