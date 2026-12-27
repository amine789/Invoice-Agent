# Proofs: where our numbers come from

Every number we choose is listed here with its evidence. A number without evidence
is a guess, and this file says so.

| Status | Meaning |
|---|---|
| **Guess** | a common default or a feeling; no evidence yet |
| **Derived** | calculated from other values; only as good as those values |
| **Proven** | measured on real documents, with the result linked here |

## The method

1. **Write down the decision rule before the run,** for example "the cheapest value
   whose accuracy is not measurably worse". Choosing the rule afterwards makes it
   easy to pick the result we like.
2. **Change one number at a time,** everything else stays the same.
3. **Compare on the same documents.** Every value sees the same invoices.
4. **Tune on one set, report on another.** Values are chosen on a *development set*;
   the final scores come from a *test set* that was never used for choosing.
5. **Report the uncertainty.** Resample the documents many times (*bootstrap*) and
   give the range. If two ranges overlap widely, we can't claim a difference.
6. **Record the result here,** even if it shows that the guess was wrong.

## All numbers at a glance

| # | Number | Now | Status | Settled by | When |
|---|---|---|---|---|---|
| P1 | `max_pages` | 4 | Guess | page counts in DocILE | Mon 14 Dec |
| P2 | `max_tokens` | 512 | Measured + guessed margin | longest of 1,998 replies: 264 tokens | Sat 26 Dec |
| P3 | `max_side` and `dpi` | 1600 px, 150 | Guess | Experiment 1 | Tue 22 Dec |
| P4 | `--max-model-len` | 16,384 | Derived from P1, P2, P3 | recalculated when they change | |
| P5 | Model calls per document | 3 | Guess | which call fixes what | after Thu 17 Dec |
| P6 | Request timeout | 90 s | Guess | p99 latency under load | Wed 23 Dec |
| P7 | `--gpu-memory-utilization` | 0.9 | Guess | stress test | Wed 23 Dec |
| P8 | Requests at the same time | not set | open | Experiment 3 | Wed 23 Dec |
| P9 | `temperature` | 0 | Guess | repeated runs | with the evaluation |
| P10 | Model format | AWQ | Guess | Experiment 4 | Wed 23 Dec |
| P11 | Review thresholds | not set | open | automation-accuracy curve | Sat 19 Dec |
| P12 | Number of test documents | not set | open | width of the uncertainty range | Mon 14 Dec |
| P13 | `repetition_penalty` | 1.05 | Guess (the model's default, not ours) | accuracy at 1.0 and 1.05 | with the evaluation |

## How each one gets settled

### P1. `max_pages`

- **Measure:** the number of pages of every DocILE document, and on which page the
  total is printed.
- **Rule:** the smallest limit that covers the share of documents we decide on.
- **Your decision:** which share, for example 95% or 99%?
- **Result:**

### P2. `max_tokens`

- **Known:** 2,048 tokens fit about 28 line items, counted with the model's tokenizer
  on an invented invoice (`scripts/count_tokens.py`).
- **Measure:** build the correct answer for every DocILE invoice as JSON and count its
  tokens.
- **Rule:** the length that covers the chosen share, plus a margin for the spaces the
  model adds. Afterwards, count how many real answers were cut off.
- **Your decision:** the same share as in P1?
- **Result (26 Dec):** the schema no longer has line items, so the DocILE count isn't needed.
  The longest of 1,998 first replies saved in `runs/` was 264 tokens. Set to 512, about twice
  that; the margin is a guess. A runaway reply now stops after 512 tokens instead of 2,048.

### P3. `max_side` and `dpi`

- **Important:** they must be tested together. `max_side` shrinks the page after `dpi`
  has rendered it: with 1600 px, an A4 page has the same final size at 150 and at
  300 DPI.
- **Measure:** field accuracy, visual tokens and latency at several final sizes, for
  example 1000, 1300, 1600, 2000 and 2400 px, with `dpi` high enough for each.
- **Rule:** the smallest size whose accuracy is not measurably worse than the best.
- **Look separately at** small print and long numbers (IBAN, VAT ID): they suffer
  first.
- **Result:**

### P4. `--max-model-len`

- **Formula:** pages × tokens of the largest page + instructions and schema + answer.
- **Now:** 4 × 3,249 + 783 + 512 = 14,291, still within 16,384 (unchanged).
- **Measured part:** 783 tokens, counted with the model's tokenizer.
- **Result:**

### P5. Model calls per document

- **Measure:** for every document, which call produced the accepted answer, and whether
  that answer was really correct.
- **Rule:** keep a further call only if the errors it fixes are worth more than it costs.
- **Your decision:** what does one manual review cost compared with one model call?
- **Result:**

### P6. Request timeout

- **Fixed limit:** Runpod's address cuts off requests after 100 seconds.
- **Measure:** latency of successful requests at the chosen load (P8).
- **Rule:** above the p99 latency with a margin, below 100 seconds.
- **Result:** not settled. First sign (13 Dec): about 4 s from the laptop for one simple
  invoice on an empty server.

### P7. `--gpu-memory-utilization`

- **Measure:** start vLLM with 0.85, 0.90 and 0.95, then send the largest allowed
  requests at the chosen load.
- **Rule:** the highest value that never runs out of memory.
- **Result:**

### P8. Requests at the same time

- **Measure:** throughput and p95 latency at 1, 2, 4, 8, 16, 32 and 64 requests.
- **Rule:** the highest throughput that still meets the latency target.
- **Your decision:** how long may one invoice take?
- **Result:**

### P9. `temperature`

- **Reason for 0:** always the most likely token, so runs can be compared.
- **Measure:** run the same documents 3 times at 0 and count different answers. Even at
  0, batching can cause small differences.
- **Result:** not settled. First sign (13 Dec): 20 requests with the same invoice, one at
  a time, gave exactly the same answer. Batching is not tested yet.

### P10. Model format

- **Measure:** accuracy, decode speed, memory and cost for FP16, AWQ and FP8.
- **Rule:** the cheapest format whose accuracy is not measurably worse than FP16.
- **Result:**

### P11. Review thresholds

- **Measure:** for every possible threshold, the share of documents accepted
  automatically and how many of those are correct.
- **Rule:** the threshold with the most automation at the accuracy we require.
- **Your decision:** which accuracy must accepted invoices have?
- **Result:**

### P12. Number of test documents

- **Measure:** the uncertainty range of the score with 50, 100 and 200 documents.
- **Rule:** enough documents that the range is smaller than the differences we want to
  detect.
- **Result:**

### P13. `repetition_penalty`

- **Found:** in vLLM's startup log on 13 Dec. The model's `generation_config.json` sets
  1.05, and our request doesn't change it.
- **Why it could matter:** it makes tokens that already appeared less likely, but invoices
  repeat amounts and numbers for good reasons.
- **Measure:** field accuracy on the same documents at 1.0 (off) and 1.05.
- **Rule:** use 1.0 unless 1.05 is measurably better.
- **Result:**
