# Checks: spec

Roadmap row 7: plain code looks at an `Invoice` and reports what looks wrong.
**Status:** draft, 2026-12-14. Check 1 is specified. Checks 2 and 3 are only planned.

## Goal

We can't see why the model gives an answer, so we check the answer itself. A check
only reports a problem. It never changes the invoice and never calls the model:
what happens next is decided by the agent loop (row 8).

## The checks

| # | Question | Why we need it (SROIE baseline, 100 receipts) | State |
|---|---|---|---|
| 1 | Is a required field missing? | 11 dates were missing | specified below |
| 2 | Do the items and the tax add up to the total? | 1 total was a subtotal | planned |
| 2b | Is the IBAN's check number valid? | 3 IBANs were misread (`O` read as `0`, `I` as `l`) | coded, 2026-12-15 |
| 3 | Is the total printed on the document? | 2 totals were "total + tax", although the tax was already included | planned |

Check 2 can't replace check 3: in those two cases "items + tax" gives exactly the
wrong total.

## Check 1: missing fields

- **In:** an `Invoice` from `vlm` (row 4).
- **Out:** a list with the names of the missing fields, empty if nothing is missing.

```python
REQUIRED_FIELDS: dict[str, list[str]]

def missing_fields(invoice: Invoice) -> list[str]
```

Code: `src/invoice_agent/checks.py`. Tests: `tests/test_checks.py`.

| Document type | Required fields |
|---|---|
| `invoice` | vendor name, invoice number, date, total |
| `credit_note` | vendor name, invoice number, date, total |
| `receipt` | vendor name, date, total |
| `other` | total |

### Rules

| Case | Rule |
|---|---|
| Value is `None`, empty or only spaces | missing |
| Value is there but wrong | not found by this check |
| Field is empty but not required for this type | not reported |

### Choices

1. **A receipt needs a date** (accepted 2026-12-14, changes ADR-004). All 11 receipts
   without a date have one in the right answers, and an expense can't be booked without
   a day. The cost: a receipt that really has no date is asked again for nothing and then
   goes to review. Look at this again once CORD is scored.

### Acceptance criteria

**CH-1: a complete receipt has no missing fields.**
- **Given** a receipt with vendor name, date and total.
- **Then** the result is `[]`.

**CH-2: a receipt without a date is reported.**
- **Given** the same receipt with `issue_date` `None`.
- **Then** the result is `["issue_date"]`.
- **Why:** this is the most common mistake in the date field.

**CH-3: the required fields depend on the document type.**
- **Given** a receipt and an invoice, both without an invoice number.
- **Then** only the invoice reports `"invoice_number"`.

**CH-4: empty text counts as missing.**
- **Given** a receipt whose total is `""` or `"  "`.
- **Then** the result is `["total"]`.

**CH-5: several missing fields are all reported.**
- **Given** a receipt without vendor name and without total.
- **Then** the result is `["vendor.name", "total"]`.
- **Why:** the agent can then ask for everything in one call.

## Check 2b: IBAN check number

```python
def valid_iban(iban: str) -> bool
```

Spaces don't count, small letters count as capitals. Valid means: 2 letters, 2 digits, then
11 to 30 letters or digits, and the remainder of the official calculation (ISO 13616) is 1.
Also used by `score.py`, because 29 of the 99 IBANs in the invoice dataset are invalid.

A valid IBAN was almost certainly read correctly. It doesn't show that it belongs to the
vendor: that is the vendor database's job (row 7).

**CH-6: a valid IBAN passes.** `DE89 3704 0044 0532 0130 00` gives `True`.

**CH-7: one changed character fails.** `DE89370400440532013001` and `GB24EIHl61175775509020`
give `False`.

## Out of scope

- Asking the model again (`agent`, row 8).
- Sending a document to a person (`routing`, row 9).
