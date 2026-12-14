# GPU maths worksheet

**Rule:** no guessed numbers. Every value is measured in our own runs, read from a
file or log, or calculated from such values. Empty means: not measured yet.

**How we use it:** measure a simple case, calculate what a harder case should give,
run it, then explain the gap in one sentence.

## 1. Inputs to collect

Measured on our own invoices, with our own prompt.

| Symbol | What | Where it comes from | Value |
|---|---|---|---|
| `GPU` | GPU model | `nvidia-smi` | |
| `price` | price per hour | RunPod invoice | |
| `bandwidth` | memory bandwidth | RTX 4090, [Tom's Hardware](https://www.tomshardware.com/features/nvidia-ada-lovelace-and-geforce-rtx-40-series-everything-we-know) | 1,008 GB/s |
| `peak` | peak FP16 compute | same data sheet | |
| `params` | number of parameters of the language model | the model's files | |
| `weights` | size of the language model's weights in memory | vLLM startup log | |
| `kv_token` | KV cache per token: 2 × layers × KV heads × head size × bytes | the model's `config.json` | |
| `kv_tokens` | KV-cache size in tokens | vLLM startup log | |
| `input` | input tokens per invoice | `Extraction.input_tokens`, median | |
| `output` | output tokens per invoice | `Extraction.output_tokens`, median | |

## 2. Formulas

**Measured directly**

| Metric | Formula |
|---|---|
| **TTFT**, time to first token | time of the first token - time of the request |
| **Latency** | time of the last token - time of the request |
| **TPOT**, time per output token | (latency - TTFT) ÷ (output - 1) |
| **Prefill speed** (tokens/s read) | input ÷ (TTFT - queue time) |
| **Decode speed** (tokens/s written), one request | 1 ÷ TPOT |
| **Throughput** (tokens/s in total) | output tokens of all requests ÷ time of the run |
| **Requests per second** | finished requests ÷ time of the run |
| **p50, p95, p99** | sort all latencies; 95% are faster than p95 |
| **Goodput** | requests per second that meet the latency target |

**Calculated from measured values**

| Metric | Formula |
|---|---|
| **Concurrency** (Little's law) | requests per second × latency |
| **Invoices that fit in memory** | kv_tokens ÷ (input + output) |
| **Cost per document** | price ÷ documents per hour |
| **Cost per 1M output tokens** | price ÷ output tokens per hour × 1,000,000 |
| **Speedup** (Amdahl's law) | 1 ÷ ((1 - p) + p ÷ s): share p of the time gets s times faster |
| **Bandwidth really used** | bytes read per step ÷ TPOT, compared with `bandwidth` |

## 3. Roofline and batch size

`B` is the number of requests running at the same time.

```
speed
  ^            ridge point = peak ÷ bandwidth
  |               /------------------  compute limit (flat roof)
  |             /
  |           /   <- more requests move you to the right
  |         /
  |       /  memory limit (slope = bandwidth)
  +----------------------------------> arithmetic intensity
```

| Per decode step | Formula |
|---|---|
| Calculations | 2 × params × B |
| Bytes read | weights + B × kv_token × tokens per request |
| **Arithmetic intensity** | calculations ÷ bytes read |
| Time if memory is the limit | bytes read ÷ bandwidth |
| Time if compute is the limit | calculations ÷ peak |
| **Lowest possible TPOT** | the larger of the two times |
| **Highest possible throughput** | B ÷ lowest possible TPOT |

Intensity below the ridge point means memory-bound, above it compute-bound. The
weights are read once for the whole batch, the KV cache once for every request.
The formula gives a limit; attention calculations and overhead are left out.

## 4. Runs

### Run 1: first invoice (Sun 13 Dec)

Our test invoice, sent with `scripts/run_one.py` to an RTX 4090 ($0.89 per hour), one
request at a time.

**A. Prediction, before the GPU was started**

| Step | Calculation | Result |
|---|---|---|
| Memory vLLM may use | 24 GB × 0.9 | 21.6 GB |
| Left for invoices (KV cache) | 21.6 - 7 (guess: model and everything else) | 14.6 GB |
| Tokens that fit | 14.6 GB ÷ 56 KB per token | about 260,000 |
| Invoices at once | 260,000 ÷ 3,500 (estimated tokens per invoice) | 74 |

**B. Memory: prediction and measurement**

| | Predicted | Measured |
|---|---|---|
| Memory vLLM may use | 21.6 GB | 22.7 GB |
| Model and overhead | 7 GB | 10.4 GB (7.2 model + 2.7 workspace + 0.5 prepared programs) |
| Left for invoices | 14.6 GB | 12.4 GB |
| Tokens that fit | 260,000 | 215,728 |
| Tokens per invoice | 3,500 | 3,078 read + 364 written = 3,442 |
| **Invoices at once** | **74** | 215,728 ÷ 3,442 = 62.7, so **62** |

Check: vLLM showed 1.5% of the KV cache in use for one invoice. 100 ÷ 1.5 = about 67.

**How big are the notes for one token?** For every token, the model keeps notes (the KV
cache), so it doesn't have to work everything out again for each new word. The size is
exact, because it follows from how the model is built:

```
  28    layers
×  2    two kinds of notes, called key and value
×  4    sets of notes per layer (the "KV heads")
× 128   numbers in each set
×  2    bytes per number
= 57,344 bytes (about 56 KB)
```

One invoice: 3,442 tokens × 57,344 bytes = about 197 MB.

**How vLLM works out the KV cache size.** The same calculation as our prediction, but it
measures where we guessed:

| Step | What vLLM does when it starts | Result |
|---|---|---|
| 1. How much memory may I use? | takes 90% of the card's real size | about 22.7 GB |
| 2. How big is the model? | loads it and looks at the memory used | 7.2 GB |
| 3. How much workspace do I need? | does a test run with made-up input, takes the highest use | 2.7 GB |
| 4. How much do the prepared programs need? | prepares a few, estimates the rest | about 0.5 GB |
| 5. What is left over? | 22.7 - 7.2 - 2.7 - 0.5 | about 12.4 GB (rounded) |
| 6. How many tokens is that? | 12.4 GB ÷ 57,344 bytes | about 215,700 |

The log says exactly 215,728, because vLLM calculates with unrounded numbers.

**C. Cost, one invoice after the other**

| | Calculation | Result |
|---|---|---|
| Time for one invoice, first request | measured on the laptop | 4.48 s |
| Invoices per hour | 3,600 ÷ 4.48 | 803 |
| Cost of one invoice | $0.89 ÷ 803 | $0.0011 |
| **Cost of 1,000 invoices** | | **$1.11** |

**D. Where the time goes** (another request, 4.10 s in total)

| Part | Calculation | Result |
|---|---|---|
| Reading (prefill) | 0.85 - 0.48, vLLM's own clock | 0.37 s |
| Writing (decode) | 6.69 - 4.47, vLLM's own clock | 2.22 s |
| Rest, mostly the internet | 4.10 - 0.37 - 2.22 | 1.51 s |
| **Writing speed** | 364 tokens ÷ 2.22 s | **164 tokens/s** |

**Conclusions**

1. **Writing takes the longest:** 2.22 s for 364 tokens, against 0.37 s for reading 3,078.
   Reading happens all together, writing one token after another.
2. **We forgot the overhead.** The 7 GB only covered the model, not the memory the GPU
   needs to work. The guess was 3.4 GB too low.
3. **Two mistakes partly cancelled out.** The card gave us 1.1 GB more than assumed, so
   the space for invoices was only 2.2 GB smaller than predicted.
4. **That costs 12 invoices at once:** 62 instead of 74.
5. **1,000 invoices cost about $1.11** if they are sent one by one. Sending several at the
   same time should make it cheaper; Run 2 will show by how much.

**Limits:** one simple invoice, and each time comes from a single request. In part D, the
instructions were probably still in vLLM's cache, so 0.37 s is a little too low for a
completely new request.

**Not calculated yet:** TTFT, TPOT, and the roofline (how much of the memory bandwidth we use).

### Run 2: batch size (Wed 23 Dec, Experiment 3)

Fill in "Calculated" from Run 1 before starting.

| B | Intensity | Throughput, calculated | Throughput, measured | TPOT, measured | p95 latency | Why the gap? |
|---|---|---|---|---|---|---|
| 1 | | | | | | |
| 4 | | | | | | |
| 16 | | | | | | |
| 64 | | | | | | |

Question: where does the curve flatten, and which limit is it: compute, KV-cache
reads, or KV-cache memory?

### Later runs

- **Tue 15 Dec, baselines:** throughput and cost per document for A and B.
- **Tue 22 Dec, Experiments 1 and 2:** TTFT per resolution, prefix caching, speedup.
- **Wed 23 Dec, Experiment 4:** weights, TPOT and intensity for FP16, AWQ and FP8.
- **Sat 2 Jan, load test:** goodput, p99, cost per 1,000 documents.
