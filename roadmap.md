# InvoiceAgent: roadmap

A module is ticked only when every acceptance criterion in its spec has a
passing test. Dates are in [docs/schedule.md](docs/schedule.md).

| Row | Module | What it does | Spec | Done |
|---|---|---|---|---|
| 1 | `schema` | the shape of the output | – | [ ] |
| 2 | `normalize` | printed values to typed values (amounts done, dates to come) | – | [ ] |
| 3 | `ingest` | document to page pictures to base64 | [ingest](specs/ingest.md) | [x] 2026-12-12 |
| 4 | `vlm` | pictures to the model to a checked `Invoice` | [vlm](specs/vlm.md) | [x] 2026-12-13 |
| 5 | `eval` | scores on SROIE, DocILE and CORD | – | [ ] |
| 6 | `baselines` | OCR + text model against single-pass VLM | – | [ ] |
| 7 | `checks` | arithmetic, dates, VAT ID, vendor, duplicates | – | [ ] |
| 8 | `agent` | extract, check, repair loop | – | [ ] |
| 9 | `routing` | accept or send to review; includes flagging documents over 4 pages | – | [ ] |
| 10 | `api` | receive and queue documents | – | [ ] |
| 11 | `mcp` | let other AI agents use InvoiceAgent | – | [ ] |
| 12 | `deployment` | Docker, k3s, GPU | – | [ ] |

## Rules for every module

- **One bad document never stops the batch** (2026-12-13). `ingest` and `vlm` raise
  errors; the code that loops over documents (`eval`, `baselines`, `agent`, `api`)
  catches them, records the reason and continues with the next document.
- **A server that is down is not a bad document.** After several server errors in a
  row, the run pauses instead of marking every document as failed.

## Ideas for later

Not in the fixed plan. The project is complete without them.

- **Agent that learns from corrections** (2026-12-14, after `routing`, 19 Dec at the
  earliest). When a person corrects an invoice during review, the agent saves a hint for
  that vendor and gives it to the model next time. The model itself doesn't change.
  - **Proof:** the score on the same invoices with and without the hints.
  - **Risks:** a wrong correction is repeated on later invoices, and learning from the
    invoices we test with would make the score look too good.
