"""The agent loop: read, check, and use OCR only where something is wrong.

1. The model reads the picture.
2. Our checks look for problems: a missing required field, a total that is not
   cash - change, an IBAN with wrong check digits. An invoice without an IBAN is
   suspicious: OCR looks for one, and if one is printed, it is a problem too.
3. No problem: done. Otherwise OCR reads the page, and the model fills only the
   problem fields from that text. A new value is kept only if it passes the check.
4. The checks run again. A problem that is left goes to human review.
"""

import time

from openai import OpenAI
from PIL import Image

from invoice_agent.checks import check_cash, missing_fields, valid_iban
from invoice_agent.ingest import cap_size, to_data_url
from invoice_agent.ocr import iban_printed, page_lines, read_words
from invoice_agent.schema import Document
from invoice_agent.vlm import ExtractionError, extract, fill_from_text


def find_problems(document: Document, lines: list[str] | None = None) -> dict[str, str]:
    """Each field with a problem, and the reason the model will be told.

    lines: the OCR text, once we have it. Only needed for the empty IBAN.
    """
    problems = {}
    for field in missing_fields(document):
        problems[field] = "missing"
    if not check_cash(document):
        problems["total"] = (
            f"the total {document.total} is not cash {document.cash} minus "
            f"change {document.change}. Find the amount due."
        )
    iban = getattr(document.vendor, "iban", None)
    if iban and not valid_iban(iban):
        problems["vendor.iban"] = f"{iban} has wrong check digits. Read it again."
    if needs_iban_search(document) and lines and iban_printed(lines):
        problems["vendor.iban"] = "missing, but an IBAN is printed on the page. Use the vendor's."
    return problems


def needs_iban_search(document: Document) -> bool:
    """An invoice without an IBAN: maybe none is printed, maybe the model missed it."""
    return document.document_type == "invoice" and not document.vendor.iban


def get_field(document: Document, field: str) -> str | None:
    """Read a value by its name: "total" or "vendor.iban"."""
    owner = document
    if "." in field:
        part, field = field.split(".")
        owner = getattr(document, part)
    return getattr(owner, field)


def set_field(document: Document, field: str, value: str | None) -> None:
    """Write a value by its name: "total" or "vendor.iban"."""
    owner = document
    if "." in field:
        part, field = field.split(".")
        owner = getattr(document, part)
    setattr(owner, field, value)


def step(name: str, seconds: float, input_tokens: int = 0, output_tokens: int = 0) -> dict:
    """One line of the log: what ran, how long it took, how many tokens it used."""
    return {"step": name, "seconds": seconds, "input_tokens": input_tokens, "output_tokens": output_tokens}


def run_agent(image: Image.Image, client: OpenAI, model: str, max_side: int = 1600) -> dict:
    """max_side: longest side of the picture the model sees, in pixels. OCR uses the original."""
    start = time.perf_counter()  # total latency: everything a user waits for
    url = to_data_url(cap_size(image, max_side))
    first = extract([url], client, model)
    document = first.document.model_copy(deep=True)
    log = {
        "first": first.document.model_dump(),
        "problems": find_problems(document),
        "input_tokens": first.input_tokens,
        "output_tokens": first.output_tokens,
        "seconds": first.seconds,
        "calls": 1,
        "ocr_seconds": 0.0,
        "filled": {},
        "rejected": {},
        "error": None,
        "steps": [step("read", first.seconds, first.input_tokens, first.output_tokens)],
    }

    lines = None
    if log["problems"] or needs_iban_search(document):
        ocr_start = time.perf_counter()
        lines = page_lines(read_words(image))  # the original picture, not the smaller one
        log["ocr_seconds"] = time.perf_counter() - ocr_start
        log["steps"].append(step("ocr", log["ocr_seconds"]))
        log["problems"] = find_problems(document, lines)

    if log["problems"]:
        try:
            filled = fill_from_text(log["problems"], lines, client, model)
        except ExtractionError as problem:
            log["error"] = str(problem)  # keep the first answer
        else:
            log["calls"] = 2
            log["input_tokens"] += filled.input_tokens
            log["output_tokens"] += filled.output_tokens
            log["seconds"] += filled.seconds
            log["filled"] = filled.values
            log["steps"].append(step("fill", filled.seconds, filled.input_tokens, filled.output_tokens))
            for field, value in filled.values.items():
                if value:  # null means "not in the text": keep what we had
                    old = get_field(document, field)
                    set_field(document, field, value)
                    if field in find_problems(document, lines):  # the fix doesn't pass the check
                        set_field(document, field, old)
                        log["rejected"][field] = value

    log["still_wrong"] = find_problems(document, lines)
    log["review"] = bool(log["still_wrong"])
    log["total_seconds"] = time.perf_counter() - start
    return {"document": document, "log": log}
