"""Convert values as printed on a document into typed values for the agent's checks."""

import re


def parse_amount(text: str | None) -> float | None:
    """Convert an amount as printed ("1.234,56 €") into a number (1234.56).

    Return None if it cannot be parsed.
    """
    # Step 1: the field was not found on the page.
    if text is None:
        return None

    # Step 2: keep only digits, separators and the minus sign.
    # "148,51 €" -> "148,51"    "$ 25.50" -> "25.50"
    cleaned = re.sub(r"[^0-9.,-]", "", text)

    # Step 3: decide which separator is the decimal one.
    last_comma = cleaned.rfind(",")
    last_dot = cleaned.rfind(".")

    if last_comma != -1 and last_dot != -1:
        # Both appear: the one that comes last is the decimal separator.
        if last_comma > last_dot:  # German: "1.234,56"
            cleaned = cleaned.replace(".", "").replace(",", ".")
        else:  # English: "1,234.56"
            cleaned = cleaned.replace(",", "")
   
    elif last_comma != -1 or last_dot != -1:
        # Only one kind of separator: three digits after it mean thousands.
        sign = "," if last_comma != -1 else "."
        groups = cleaned.split(sign)
        if groups[0] != "0" and all(len(group) == 3 for group in groups[1:]):
            cleaned = cleaned.replace(sign, "")  # "1,591,600" -> "1591600"
        elif all(len(group) == 3 for group in groups[1:-1]):
            cleaned = "".join(groups[:-1]) + "." + groups[-1]  # "36,946,22" -> "36946.22"
    # Only a dot (or no separator): already in Python's format.

    # Step 4: convert; anything still invalid ("", "-", "1.2.3") becomes None.
    try:
        return float(cleaned)
    except ValueError:
        return None
