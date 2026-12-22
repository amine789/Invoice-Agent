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

### Run 2: batch size (Sun 20 Dec, Experiment 3)

100 SROIE receipts sent with `scripts/agent_exam.py sroie --parallel B`, after one
warm-up request. B = how many documents are sent at the same time.

| B | Intensity | Throughput, calculated | Throughput, measured | Compute utilization (MFU) | TPOT, measured | p95 latency | Why the gap? |
|---|---|---|---|---|---|---|---|
| 1 | 2 | 0.74 | 0.53 | 14% | not measured | 2.98 s | lower: GPU below spec speed, internet, OCR on 24 documents |
| 4 | 8 | 1.8 | 2.02 | 53% | not measured | 3.45 s | higher: outside work overlaps, prefix cache |
| 16 | 25 | 2.9 | 4.39 | 115% | not measured | 5.70 s | above the ceiling: prefix cache, prefill and decode mixed, peak maybe higher |
| 64 | 56 | 3.4 | 3.96 | 104% | not measured | 16.83 s | below B = 16: run too short (tail), OCR competes for the CPU, slower decode steps |

Throughput in documents per second. TPOT needs the time of the first token, which we
don't record (no streaming).

Question: where does the curve flatten, and which limit is it: compute, KV-cache
reads, or KV-cache memory?

**A. Intensity: how much arithmetic per byte loaded**

Intensity = calculations ÷ bytes read from memory, for one writing (decode) step. It is
worked out from the model, before running anything.

Inputs:
- `params` = 7.6 billion weights in the language model (Qwen2.5-7B; the "7B" is rounded).
  The image encoder is left out: it runs once, while reading the picture.
- 2 calculations per weight per token: one multiply, one add (`w1·x1 + w2·x2 + ...`).
  So one token costs 2 × 7.6 billion = 15.2 billion calculations.
- `weights` = 7.2 GB, read once per step and shared by all B documents.
- KV cache of one document: 57,344 bytes per token × about 2,775 tokens (2,700 read,
  growing to 2,850 while writing) = about 0.16 GB. Each document's cache is read at every
  step, because attention looks back at all earlier tokens. It is not shared.
- Crossover of the RTX 4090: 165 trillion calculations per second ÷ 1,008 GB per second
  = about **164 calculations per byte**.

| B | Calculations per step | Bytes read per step | Intensity |
|---|---|---|---|
| 1 | 1 × 15.2 = 15.2 billion | 7.2 + 1 × 0.16 = 7.4 GB | 2 |
| 4 | 4 × 15.2 = 61 billion | 7.2 + 4 × 0.16 = 7.8 GB | 8 |
| 16 | 16 × 15.2 = 243 billion | 7.2 + 16 × 0.16 = 9.8 GB | 25 |
| 32 | 32 × 15.2 = 486 billion | 7.2 + 32 × 0.16 = 12.3 GB | 39.5 |
| 64 | 64 × 15.2 = 973 billion | 7.2 + 64 × 0.16 = 17.4 GB | 56 |

**What it means**
- **Picture it as a kitchen.** The calculators are a fast cook, and memory is the delivery
  truck. Intensity is how much cooking is done per kilo delivered. Below 164, the cook
  waits for the truck (memory-bound). Above 164, the truck waits for the cook
  (compute-bound).
- **Writing is memory-bound at every B we test,** even 64 (56 is far below 164).
- **Batching raises intensity, but less and less.** The weights are shared, but each
  document brings its own 0.16 GB of cache. From 32 to 64 documents, intensity only goes
  from 39.5 to 56. At 64, the caches (10 GB) weigh more than the weights (7.2 GB).
- **For long documents like ours, writing never reaches the compute limit.** If B grows
  without end, intensity approaches 15.2 billion ÷ 0.16 GB = about 95, still below 164.
- **What helps writing:** less to load per step. Smaller weights (AWQ), a smaller KV cache
  (fewer image tokens, FP8 cache), or faster memory. A faster cook with the same memory
  would not help.
- **Reading the picture (prefill) is different:** thousands of tokens use the same weights
  in one go, so its intensity is in the thousands. Reading is compute-bound.

**B. Throughput, calculated with the roofline**

*What throughput is*

```
throughput = documents finished ÷ time taken
time taken = prefill time + decode time
```

*How each part grows with B*
- **Prefill** (reading the picture and prompt) is done for each document separately:
  B × prefill per document.
- **Decode** (writing the answer) is done by all B documents together, one token per step:
  output tokens × time per step.

```
throughput = B ÷ (B × prefill per document  +  output tokens × time per step)
```

*The roofline: each part has its own limit*

| Part | Limit | Formula |
|---|---|---|
| Prefill per document | compute | 2 × params × input tokens ÷ peak |
| Time per decode step | memory | (weights + B × KV cache per document) ÷ bandwidth |

The GPU's peak: cores × clock × calculations per core per tick. For the tensor cores of
the RTX 4090, the spec sheet gives about 165 trillion per second (the ordinary cores:
16,384 × 2.52 billion ticks × 2 = 82.6 trillion).

*Inputs*

| Input | Value | Where it comes from |
|---|---|---|
| params | 7.6 billion | the model's description |
| weights | 7.2 GB | vLLM startup log |
| KV cache per document | 0.16 GB (57,344 bytes × 2,775 tokens) | model build, token counts |
| input tokens | 2,700 | counted by vLLM, 18 Dec runs |
| output tokens | 150 | counted by vLLM, 18 Dec runs |
| peak | 165 trillion per second | spec sheet |
| bandwidth | 1008 GB per second | spec sheet |

Token counts come from earlier runs: how much the model writes depends on the receipt, so
it can't come from theory. The workload is counted, the time is calculated.

*Step 1: prefill per document*

```
2 × 7.6 billion × 2,700 tokens ≈ 41 trillion calculations
41 trillion ÷ 165 trillion per second ≈ 0.25 s
```

*Step 2: decode, per step and for 150 steps*

GB ÷ (GB per second) = seconds; × 1,000 = milliseconds.

| B | Bytes per step | Time per step | 150 steps |
|---|---|---|---|
| 1 | 7.2 + 0.16 = 7.4 GB | 7.4 ÷ 1008 = 7.3 ms | 1.1 s |
| 4 | 7.2 + 0.64 = 7.8 GB | 7.7 ms | 1.2 s |
| 16 | 7.2 + 2.56 = 9.8 GB | 9.7 ms | 1.45 s |
| 64 | 7.2 + 10.24 = 17.4 GB | 17.3 ms | 2.6 s |

*Step 3: throughput*

| B | Prefill (B × 0.25 s) | Decode | Throughput | Longest part |
|---|---|---|---|---|
| 1 | 0.25 s | 1.1 s | 1 ÷ 1.35 = **0.74** | decode |
| 4 | 1.0 s | 1.2 s | 4 ÷ 2.2 = **1.8** | about equal |
| 16 | 4.0 s | 1.45 s | 16 ÷ 5.45 = **2.94** | prefill |
| 64 | 16 s | 2.6 s | 64 ÷ 18.6 = **3.45** | prefill |

*The ceilings*

1. **Compute ceiling: about 4 documents per second.** As B grows, B × 0.25 s gets huge and
   the decode time barely matters:
   ```
   throughput ≈ B ÷ (B × 0.25 s) = 1 ÷ 0.25 s = 4 documents per second
   ```
   B cancels out: each picture needs 0.25 s of full compute, and no batch size changes that.
2. **Memory ceiling on B: about 75 documents.** vLLM's KV cache holds 215,728 tokens, and
   each SROIE document needs up to 2,850, so 215,728 ÷ 2,850 ≈ 75 fit at once (invoices:
   about 56). Beyond that, documents wait in a queue.
3. **KV-cache reads slow decode:** at B = 64, each step reads 10 GB of caches against
   7.2 GB of weights.

| Limit | Comes from | What it caps |
|---|---|---|
| about 4 docs/s | prefill compute (0.25 s per picture) | throughput |
| about 75 documents | KV cache memory | B, documents in progress at once |
| slower decode steps | KV cache reads | the decode part of the time |

**What it means:** small B, decode dominates, and batching gives a big gain (shared weight
reads). Large B, prefill dominates, and throughput flattens near 4 documents per second.
Above about 75 at once, there is no gain at all: compute and memory are both full, and
documents only wait longer.

**Limits of this calculation:** it assumes the full spec-sheet speed for both parts (real
runs reach less), counts the shared prompt for every document (vLLM's prefix cache
computes it once), and leaves out the image encoder, the internet and OCR.

**C. Compute utilization (MFU): how busy the calculators were**

```
MFU = calculations actually done per second ÷ peak calculations per second
```

*Step 1: calculations per document* (all tokens, read and written)

```
2 × 7.6 billion × (2,700 + 150) = 2 × 7.6 billion × 2,850 ≈ 43.3 trillion
```

*Step 2: calculations actually done per second*

```
measured documents per second × calculations per document
```

The units cancel: (documents / second) × (calculations / document) = calculations / second.
Like a bakery: 2 cakes per hour × 10 minutes of oven each = 20 minutes of oven per hour,
so the oven is busy 20 ÷ 60 = 33% of the time.

*Step 3: divide by the peak (165 trillion per second)*

| B | Measured throughput | Calculations per second | MFU |
|---|---|---|---|
| 1 | 0.53 docs/s | 0.53 × 43.3 = 23 trillion | 23 ÷ 165 = **14%** |
| 4 | 2.02 docs/s | 2.02 × 43.3 = 87.5 trillion | 87.5 ÷ 165 = **53%** |
| 16 | 4.39 docs/s | 4.39 × 43.3 = 190 trillion | 190 ÷ 165 = **115%** |
| 64 | 3.96 docs/s | 3.96 × 43.3 = 171 trillion | 171 ÷ 165 = **104%** |

*What it means*
- **B = 1, 14%:** the calculators mostly wait. Decode loads all the weights for one token
  of one document.
- **B = 4, 53%:** the same weight loads serve 4 documents, so the calculators are busy
  half the time.
- **B = 16 and 64, above 100%:** impossible, so our count is off. Either the GPU did less
  work per document than we counted (most likely the prefix cache: the shared prompt and
  schema are computed once, not for each document), or the peak is higher than 165
  trillion (the card does about twice that with lower-precision sums).
- **From about B = 16 the GPU is saturated:** throughput stops growing (4.39 at 16, 3.96
  at 64), and more documents only add waiting.
- **MFU says nothing about how many documents fit.** That is a memory limit (about 75
  SROIE documents), and this run didn't go above it.

**D. What limits what**

| | Limited by | Grows with |
|---|---|---|
| prefill | arithmetic (compute) | number of documents × input tokens |
| decode | memory reads (weights + caches) | the KV cache, which grows with B |
| how many fit | memory space | the KV cache |

- **Prefill fills the calculators** because of the sheer amount of arithmetic: about 41
  trillion calculations per document, and 16 documents need 16 times that. It never waits
  for memory, because each weight is used for thousands of tokens at once.
- **The growing KV cache does two other things:** it takes memory space (0.16 GB per
  document, so about 75 fit), and it slows each decode step (every step reads every
  document's cache: 7.3 ms at B = 1, 17.3 ms at B = 64).
- **Both are true at once at large B:** prefill fills the calculators, decode waits for
  memory. The GPU as a whole is saturated, because prefill takes most of the time.

**E. Why the gaps**

*B = 1: measured lower (0.53 vs 0.74).* The calculation is a best case. The GPU's memory
reaches maybe 70–80% of its spec speed, so each decode step takes longer than 7.3 ms. And
time outside the GPU adds directly: the internet trip, preparing the picture, and OCR plus
a second call on 24 of the 100 documents (OCR about 0.85 s each).

*B = 4: measured higher (2.02 vs 1.8).* Two things the formula ignores start to help:
1. **Overlap:** while one document is on the internet or in OCR, the GPU works on the
   other three. The formula adds that time; in reality it is hidden.
2. **The prefix cache:** every request starts with the same instructions, examples and
   schema. vLLM computes their KV cache once and reuses it, so only the picture is new
   work. The formula counts all 2,700 input tokens for every document.

*B = 16: measured much higher (4.39 vs 2.9), above the ceiling of 4.* The ceiling is
1 ÷ 0.25 s, so passing it means prefill really takes less than 0.25 s per document:
1. the prefix cache (fewer tokens computed per document)
2. **prefill and decode run at the same time:** the formula adds them as if they took
   turns, but vLLM mixes them in the same GPU step (new documents are read while others
   write), so part of the decode time disappears
3. the peak may be higher than 165 trillion (about twice that with lower-precision sums)

*B = 64: higher than calculated, but lower than B = 16 (3.96 vs 4.39).*
- **The run was too short:** only 100 documents. The GPU runs full briefly, then empties
  while the last ones finish. The total time (25.2 s) is almost the slowest document's
  latency (25.06 s), so the tail decides the result. A fair test needs about 300.
- OCR competes for the Mac's CPU when many documents need it at once.
- Decode steps are slower: 10 GB of caches plus 7.2 GB of weights per step.

**Answer to the question**
- **The curve flattens around B = 16** (8× the throughput of B = 1, p95 latency 5.7 s).
- **The limit is compute:** prefill fills the calculators.
- **Not KV-cache memory:** 64 documents fit (the limit is about 75).
- **KV-cache reads** slow decode at 64, but decode is a small part of the time there.

**Lesson:** the roofline gets the shape right (fast growth, then a flat top, compute as the
limit), but not the exact numbers. It ignores the prefix cache and the overlap of prefill,
decode and work outside the GPU. To be checked next: prefix cache on vs off, and how many
of the 2,700 input tokens are shared.

### Run 3: picture size (Mon 21 Dec)

Question: how small can the picture get before accuracy drops, and what does that buy in
throughput? Three sizes: longest side 1,600 px (full, used so far), 800 px (half), 400 px
(quarter). Development documents 0–99, 16 at once.

**A. Tokens, counted without a GPU**

- **Prompt** (instructions + examples + schema): **1,209 tokens**, counted with Qwen's own
  tokenizer (the earlier estimate, 4 characters per token, gave about 1,000).
- **Image:** the model cuts the picture into 28 × 28 pixel squares, one token each
  (each side first rounded to a multiple of 28):
  ```
  image tokens = (width ÷ 28) × (height ÷ 28)
  ```
  Halving width and height leaves a quarter of the squares.
- **Check:** for every one of the 100 SROIE documents of Run 2,
  `vLLM's input tokens = 1,209 + image tokens + 15` (15 = fixed chat-format tokens).
  The rule is exact.

| Size | SROIE image tokens (median) | Invoice image tokens (median) |
|---|---|---|
| full | 1,319 | 2,280 |
| half | 421 | 580 |
| quarter | 98 | 140 |

Half is not exactly a quarter on SROIE: many receipts are already under 1,600 px, so
"full" doesn't shrink them and "half" shrinks them less than 2×.

**B. Throughput, calculated (B = 16)**

Same roofline as Run 2, with one correction: the prompt is the same for every document, so
the prefix cache computes it once. New prefill work per document = image tokens + 15.

```
prefill per document = 2 × 7.6 billion × (image tokens + 15) ÷ 165 trillion per second
decode per step      = (7.2 GB + 16 × KV cache per document) ÷ 1008 GB per second
KV cache per document = 57,344 bytes × (1,209 + image tokens + half the output)
throughput           = 16 ÷ (16 × prefill per document + output tokens × decode per step)
```

*SROIE (150 output tokens)*

| Size | Prefill per doc | Prefill for 16 | KV per doc | Decode step | Decode (150) | Throughput |
|---|---|---|---|---|---|---|
| full | 0.12 s | 1.97 s | 0.149 GB | 9.5 ms | 1.43 s | **4.7** |
| half | 0.040 s | 0.64 s | 0.098 GB | 8.7 ms | 1.30 s | **8.2** |
| quarter | 0.010 s | 0.17 s | 0.079 GB | 8.4 ms | 1.26 s | **11.2** |

*Invoices (230 output tokens)*

| Size | Prefill for 16 | Decode (230) | Throughput |
|---|---|---|---|
| full | 3.38 s | 2.40 s | **2.8** |
| half | 0.88 s | 2.04 s | **5.5** |
| quarter | 0.23 s | 1.95 s | **7.3** |

**What it means**
- **Throughput rises less than the image shrinks.** SROIE half: prefill 3× smaller, but
  throughput only 1.75× higher. Decode (writing about 150 tokens) doesn't shrink, and at
  half size it becomes the bigger part. That is **Amdahl's law**: speeding up one part
  helps only as much as that part's share of the time.
- **At quarter size, decode is almost everything** (1.26 of 1.43 s), so going smaller buys
  little more.
- **This also explains Run 2's gap.** Counting only the new tokens, full size gives 4.7
  docs/s, close to the measured 4.39. Run 2's formula counted the shared prompt for every
  document (2.9 docs/s), which is why its MFU came out above 100%.

**Prediction to test:** SROIE at half size about **8 docs/s** (full: 4.7), invoices about
**5.5** (full: 2.8). Unknown until measured: at which size accuracy drops.

**C. Measured** (21 Dec, 16 at once, development documents 0–99)

| Dataset | Size | Input tokens (median) | Throughput, calculated | Throughput, measured | p95 latency | Docs needing OCR | Accuracy (key fields) |
|---|---|---|---|---|---|---|---|
| SROIE | full | 2,543 | 4.7 | 2.89 | 7.89 s | 23 | total 96, date 99, company 97, address 87 |
| SROIE | half | 1,645 | 8.2 | 4.83 | 5.02 s | 24 | total 95, date 98, company 92, address 60 |
| SROIE | quarter | 1,322 | 11.2 | 3.06 | 7.47 s | 51 | total 62, date 51, company 43, address 4 |
| Invoices | full | 3,504 | 2.8 | 1.95 | 10.37 s | 7 | amounts and dates 98–99, seller 94, tax ID 98, IBAN 99 |
| Invoices | half | 1,804 | 5.5 | 1.45 | 16.44 s | 89 | amounts and dates 97–99, seller 91, tax ID 93, IBAN 99 |
| Invoices | quarter | 1,364 | 7.3 | 1.42 | 14.57 s | 100 | total 21, net 26, date 86, seller 0, tax ID 0, IBAN 99 |

Throughput in documents per second. SROIE quarter: 2 of 100 answers hit the token limit.

**D. Why the gaps**

1. **Every run is below the calculation.** The calculation counts only the GPU doing the
   first call. The measured time also has OCR on the laptop's CPU plus a second call, the
   vision encoder, the trip over the internet, and a GPU below its peak (see Run 4).
2. **SROIE half is the only run close to the predicted gain** (1.67× vs 1.75×): OCR stays
   at 24 documents, so the time outside the GPU stays about the same.
3. **Smaller pictures make the model miss more, so OCR runs more.** OCR reads the
   original picture on the CPU, so its time doesn't shrink with the picture:
   - SROIE quarter: OCR on 51 documents instead of 23, so throughput falls back to 3.06.
     2 answers also hit the token limit, and a batch waits for its longest answer.
   - Invoices half and quarter: the model misses the IBAN, OCR runs on 89–100 invoices,
     and invoices get **slower** as the picture shrinks. The bottleneck moved from the GPU
     to the CPU.
4. **All runs are slower than Sunday's** (SROIE full 2.89 vs 4.39, same setting): another
   pod or a busier laptop. Not measured; compare only runs from the same day.

**Lesson:** a smaller picture saves GPU time only while accuracy holds. When the model
misses more, the fix-up work on the CPU eats the gain.

### Run 4: prefix cache on vs off (Tue 22 Dec)

**What the prefix cache does.** Every request starts with the same 1,209 prompt tokens
(instructions, examples, schema). With the cache on, vLLM computes their KV once and the
next requests point to it. With the cache off, every document computes them again. It
changes **prefill** only: decode still reads the KV of every token (prompt included) at
each step, cache on or off.

**A. Calculated** (SROIE, full size, 16 at once)

| | Tokens to prefill per doc | Prefill per doc | 16 × prefill + decode | Throughput |
|---|---|---|---|---|
| Cache on | 1,319 + 15 = 1,334 | 0.123 s | 1.97 + 1.43 = 3.40 s | **4.73** |
| Cache off | 1,209 + 1,319 + 15 = 2,543 | 0.234 s | 3.75 + 1.43 = 5.18 s | **3.09** |

Prefill per doc = 2 × 7.6 billion × tokens ÷ 165 trillion. The prompt is 48% of the input,
so the prediction is **35% lower throughput with the cache off**.

**B. Measured** (22 Dec, 16 at once, development documents 0–99, two pods on the same day)

| | Calculated | Measured | Time for 100 docs | p95 latency |
|---|---|---|---|---|
| Cache on | 4.73 | 2.69 | 37.2 s | 8.34 s |
| Cache off | 3.09 | 2.14 | 46.7 s | 11.02 s |
| Drop with the cache off | 35% | 20% | | |

Throughput in documents per second. The cache-on run needed OCR on 26 documents (the
cache-off file was overwritten by the cache-on run, so its count is unknown).

**C. Why the gaps**

1. **Both are below the calculation.** The calculation counts only the GPU doing the
   first call. The measured time also includes: OCR on the laptop's CPU plus a second call
   (26 documents), the vision encoder (about 0.7B parameters on 4× more patches, about 4 s
   per 100 documents, not in the formula), the trip over the internet, and a GPU below its
   165 TFLOPS peak. How much each costs is not measured.
2. **20% instead of 35%: count seconds, not percentages.**
   - Measured extra time with the cache off: 46.7 − 37.2 = **9.5 s**
   - Calculated extra: 100 × 2 × 7.6 billion × 1,209 ÷ 165 trillion = **11.1 s**
   - The cache saves about the seconds predicted. The percentage is smaller because the
     total is bigger than calculated: 9.5 s out of 46.7 s, not out of 32 s.
   - **Amdahl's law** again: the cache speeds up only prompt prefill; the other parts stay.

**Lesson:** the prefix cache works as predicted in seconds. With a shared prompt of 1,209
tokens, it saves about 0.1 s of GPU time per document.

### Later runs

- **Tue 15 Dec, baselines:** throughput and cost per document for A and B.
- **Tue 22 Dec, Experiments 1 and 2:** TTFT per resolution, prefix caching, speedup.
- **Wed 23 Dec, Experiment 4:** weights, TPOT and intensity for FP16, AWQ and FP8.
- **Sat 2 Jan, load test:** goodput, p99, cost per 1,000 documents.
