# InvoiceAgent schedule: 11 Dec 2026 – 5 Jan 2027

Scope: ADR-005 (agent + inference, no UI). Concepts in *italics* are new; each goes into the handbook when used.
Inference rule: **predict the number, measure it, explain the gap.**

If more than a day behind, cut in this order: deployment polish → MCP server → experiment 5 → experiment 1. Never cut: evaluation harness, agent checks, the curve, quantization experiment.

## Week 1: Foundations

**Slip (13 Dec):** Saturday's GPU work was finished on Sunday. Sunday's evaluation part 1
moves to Mon 14, so Monday has two parts. Whether later days move is still to be decided.

| Day | Focus | Done when | SWE concepts | Inference concepts |
|---|---|---|---|---|
| Fri 11 ✅ | Repo, schema, `parse_amount` | Tests pass | Schema, Pydantic, JSON, structured output, serialization, cohesion, YAGNI, tests | Studied: I1–I5 |
| **Sat 12** | vLLM + Qwen2.5-VL on GPU; `ingest.py`, `vlm.py` | One invoice in, valid JSON out | *HTTP API, endpoint, client/server, OpenAI-compatible API, base64, caching* | KV-cache budget at startup (I4); image tokens (28 px rule); *TTFT*; *PagedAttention* |
| Sun 13 (½ day) | Evaluation harness, part 1: SROIE loader, normalization, field metrics | SROIE scored by one function | *Interface / abstract class, reproducibility, fixed subsets* | — |

## Week 2: Evaluation, baselines, agent

| Day | Focus | Done when | SWE concepts | Inference concepts |
|---|---|---|---|---|
| Mon 14 | Evaluation harness, part 2: DocILE + CORD loaders, official DocILE metrics, CLI | One command scores any pipeline | *CLI, precision / recall / F1, Hungarian matching* | — |
| Tue 15 | Baselines B (single-pass VLM) and A (OCR + text model) | Comparison table | *Pipeline abstraction, async requests* | *Throughput of a batch run; GPU-seconds → cost per document* |
| Wed 16 | Locations (OCR word boxes) + check tools + `parse_date` | Check tests pass; values boxed on 20 documents | *Pure functions, fuzzy matching, edge cases* | — |
| Thu 17 | Agent loop: extract → check → repair → route; step limits | Agent runs on 20 documents; ADR: fixed loop vs framework | *State machine, retry budget, guardrails, audit log* | *Cost of extra calls; prefix reuse on rereads* |
| Fri 18 | `lookup_vendor`, `find_duplicate` (Postgres); score condition C | C scored | *Database, SQL, table schema, index, idempotency* | — |
| Sat 19 | Review routing; condition D | Automation-vs-accuracy curve drafted | *Thresholds, review precision* | — |
| Sun 20 | Rest (½ day) + weekly review | — | — | — |

## Week 3: Core result, inference experiments, Christmas

| Day | Focus | Done when | SWE concepts | Inference concepts |
|---|---|---|---|---|
| Mon 21 | Error analysis: 20 failures by hand, one fix, rerun | ✅ Curve final; failure notes in LOG.md | *Error analysis, regression* | — |
| Tue 22 | Exp 1 (image resolution) + Exp 2 (prefix caching) | 2 charts + 2 sentences | — | I1, I5, *prefix caching, TTFT* |
| Wed 23 | Exp 3 (concurrency sweep) + Exp 4 (FP16 / AWQ / FP8) | 2 charts + 2 sentences | — | I2, I3, I4, *continuous batching, quantization, p50/p95* |
| 24–26 | Christmas | — | — | — |
| Sun 27 | Rest + weekly review | — | — | — |

## Week 4: Production and launch

| Day | Focus | Done when | SWE concepts | Inference concepts |
|---|---|---|---|---|
| Mon 28 | Exp 5 (structured output) + Postgres storage + Redis queue with workers | 100 documents through the queue | *Queue, worker, retries, backpressure* | *Constrained-decoding overhead* |
| Tue 29 | FastAPI: upload, status, results | Batch processed via the API | *REST, HTTP methods and status codes, async, OpenAPI docs* | — |
| Wed 30 | MCP server: `process_document`, `get_result`, `search_invoices`, review | Claude processes an invoice | *Protocol, tool schema, transport (stdio vs HTTP)* | — |
| Thu 31 | Deployment: Docker, k3s, scale-to-zero GPU | ✅ Reachable by URL | *Docker image vs container, pod, deployment, service, ConfigMap, secret, ingress, cold start* | *Scale-to-zero cost vs cold-start latency* |
| Fri 1 Jan | New Year | — | — | — |
| Sat 2 | Load test of 1,000 documents; basic metrics and traces | Throughput, p95, € per 1,000 recorded | *Load test, metrics, tracing, logs* | *Throughput vs latency under load, cost per 1,000* |
| Sun 3 | Final runs, numbers frozen; report draft | Final table | — | — |
| Mon 4 | Report, README, demo video | Video recorded | *README, architecture diagram* | — |
| **Tue 5** | Fresh-clone check; **launch** | ✅ Repo, report and post public | *Reproducible build* | — |
