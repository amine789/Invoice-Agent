"""OCR: the words printed on a page and where they are. Runs on the CPU, no GPU needed.

The agent uses it only after a check found a problem: an empty field or a total that
doesn't add up. OCR does not understand the page; it gives the model text to choose from.
"""

import re
from dataclasses import dataclass
from functools import cache

from PIL import Image
from rapidocr import RapidOCR

from invoice_agent.checks import valid_iban


@dataclass
class Word:
    text: str
    box: list[list[float]]  # the four corners, in pixels: top left, top right, ...

    @property
    def top(self) -> float:
        return min(corner[1] for corner in self.box)

    @property
    def left(self) -> float:
        return min(corner[0] for corner in self.box)

    @property
    def height(self) -> float:
        return max(corner[1] for corner in self.box) - self.top


@cache
def engine() -> RapidOCR:
    """Load the OCR models once, the first time they are needed."""
    return RapidOCR()


def read_words(image: Image.Image) -> list[Word]:
    """Every piece of text on the page, with its position."""
    result = engine()(image.convert("RGB"))
    if result.txts is None:  # nothing readable on the page
        return []
    return [Word(text, box.tolist()) for text, box in zip(result.txts, result.boxes)]


def page_lines(words: list[Word]) -> list[str]:
    """Put the words back into printed lines, top to bottom, left to right."""
    lines: list[list[Word]] = []
    for word in sorted(words, key=lambda word: word.top):
        same_line = lines and abs(word.top - lines[-1][0].top) < word.height / 2
        if same_line:
            lines[-1].append(word)
        else:
            lines.append([word])
    return ["  ".join(w.text for w in sorted(line, key=lambda w: w.left)) for line in lines]


# Two letters, two check digits, then 11 to 30 letters or digits: GB80ESDN56327720432862.
IBAN_SHAPE = re.compile(r"[A-Z]{2}\d{2}[A-Z0-9]{11,30}")


def iban_printed(lines: list[str]) -> bool:
    """Is an IBAN printed? OCR may split it into groups: "GB80 ESDN 5632 ...".

    The shape alone also matches receipt numbers ("Invoice #: OR18061602170510") and
    till codes, so a match counts only if its line says IBAN or its check digits are right
    (18 Dec replay: 11 of 11 invoice IBANs kept, 12 of 12 receipt matches dropped).
    """
    for line in lines:
        for match in IBAN_SHAPE.finditer(line.replace(" ", "")):
            if "IBAN" in line.upper() or valid_iban(match.group()):
                return True
    return False
