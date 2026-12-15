# Eval: spec

Roadmap row 5: compare the model's answers with the right answers and count.
**Status:** draft, 2026-12-14. The scoring rules and all three datasets are coded. Still
open: the currency, the items, and the final score on documents we have never looked at.

## Goal

One number per field: how many documents out of all are right. The same documents and
the same rules are used with and without the agent, so the difference comes from the
agent.

## Scoring rules

| Field | Right when | Example |
|---|---|---|
| Total | same amount as a number | `RM29.30` = `29.30` |
| Date | same day; day comes before month, month first only if day first is impossible; time and weekday don't count | `03/07/2018 5:22:43 PM` = `03-07-18` |
| Shop name, address | every letter and digit is the same; capitals, spaces, line breaks, full stops and commas don't count | `KING'S S/B.` = `King's s/b` |

For every field: **a missing answer counts as wrong.** If the dataset has no right answer,
the field is not counted for this document, and the result says out of how many.

```python
def same_total(answer, right) -> bool
def same_date(answer, right) -> bool
def same_text(answer, right) -> bool
```

Code: `src/invoice_agent/eval/metrics.py`. Tests: `tests/test_metrics.py`.

## Choices

1. **Mistakes in the dataset stay as they are** (2026-12-14). Correcting only the
   answers where the model lost a point would favour the model. We report the score and
   mention known dataset mistakes.
2. **Answers are saved, then scored.** A rule can be changed and counted again without
   a GPU.
3. **Currency** is checked when the right answer contains it. SROIE's right answers
   mostly don't, so it isn't checked there. Not coded yet.
4. **The IBAN is not compared with the dataset's answers** (2026-12-14). 29 of the 99
   right answers have an invalid check number, so they can't be right. Instead, we count
   how many of the model's IBANs have a valid one: 96 of 99.
5. **Extra text in an address is a mistake** (2026-12-15). On 6 of the 14 wrong SROIE
   addresses, the model added a shop name, a company number or a phone number. The fix
   belongs in the instructions, not in a friendlier rule: the vendor database compares
   addresses later.
6. **The final score uses documents we have never looked at.** The date rule and the
   agent are designed around the mistakes in the first 100 receipts.

## Fields per dataset

| Dataset | Fields | Documents |
|---|---|---|
| SROIE receipts | total, date, company, address | first 100 of `train` |
| Invoices (`katanaml-org/invoices-donut-data-v1`) | total, net amount, tax, date, invoice number, seller (name and address together), seller's tax ID (`vat_id`), IBAN | first 100 of `train`; `validation` and `test` are kept for the final score |
| CORD receipts (`naver-clova-ix/cord-v2`) | total (shop name and date are blurred) | first 100 of `train` |

The invoices look computer-generated, so their score will probably be higher than on
real invoices. Items and client are not scored yet.

## How to run

```
.venv/bin/python scripts/exam.py sroie      # needs the GPU, saves to runs/sroie.jsonl
.venv/bin/python scripts/score.py sroie     # no GPU
```

The other names are `invoices` and `cord`. They are defined in
`src/invoice_agent/eval/sources.py`.

## Results

Model alone, 2026-12-14, evening:

| Dataset | Result |
|---|---|
| Invoices | total 98/98, net amount 99/99, tax 99/99, date 99/99, invoice number 98/98, seller 94/99, tax ID 64/98, IBAN valid 96/99 (compared with the dataset: 69/99) |
| SROIE | total 97/100, date 90/100, company 96/100, address 85/99 |
| CORD | total 87/98 |

Better baseline, 2026-12-15 (four new lines in the instructions; old answers in
`runs/baseline/`): invoices tax ID 98/98, IBAN valid 97/99, total 97/98; SROIE total 92/100,
date 89/100, company 96/100, address 89/99; CORD total 86/98. The 6 extra wrong SROIE totals
are all empty answers.

- **IBAN:** in 27 of the 30 mistakes, the dataset's IBAN is invalid and the model's is valid
  (check number). 96 of 99 of the model's IBANs are valid.
- **Noise:** two runs on SROIE gave 3 different answers out of 400. A difference of one
  point is not an improvement.

## Acceptance criteria

**EV-1: totals are compared as numbers.**
- `RM29.30` and `29.30` are the same; `7.92` and `7.50` are not.

**EV-2: dates are compared as days.**
- `03/07/2018 5:22:43 PM`, `03-07-18`, `03 Jul 2018 18:29`, `2018-07-03`,
  `03-Jul-2018` and `20180703` are all the same day as `03/07/2018`.
- `04/07/2018` is not.

**EV-3: the day comes before the month.**
- `07/03/2018` is 7 March, not 3 July.
- `10/15/2012` is 15 October, because there is no month 15.

**EV-4: texts are compared by letters and digits.**
- Capitals, spaces, line breaks, full stops and commas don't count.
- One different letter makes it wrong: `Tampol` is not `TAMPOI`.

**EV-5: a missing answer is wrong.**
- `None` is wrong for the total, the date and the text.

**EV-6: every day is read correctly.**
- Every day from 2000 to 2068, in every format, gives the same day again. Only with the
  month first and a day up to 12 are day and month swapped, because of EV-3.
