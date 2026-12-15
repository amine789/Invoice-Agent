from invoice_agent.normalize import parse_amount
from datetime import datetime
from invoice_agent.checks import valid_iban

FORMATS = ["%d/%m/%Y", "%d/%m/%y", "%d %b %Y", "%d %b %y", "%Y/%m/%d", "%d/%b/%Y", "%Y%m%d", "%m/%d/%Y"]
def parse_day(text):
    if text is None:
        return None
    text = text.strip().replace("-", "/").replace(".", "/")
    words = text.split()
    for part in [" ".join(words[:1]), " ".join(words[:3])]:
        for form in FORMATS:
            try:
                return datetime.strptime(part, form).date()
            except ValueError:
                pass
    return None


def clean(text):
    text = text.lower()
    for sign in " .,\n":
        text = text.replace(sign, "")
    return text


def same_text(answer, right):
    return answer is not None and clean(answer) == clean(right)


def same_date(answer, right):
    answer_day = parse_day(answer)
    return answer_day is not None and answer_day == parse_day(right)


def same_total(answer, right):
    answer_number = parse_amount(answer)
    right_number = parse_amount(right)
    return answer_number is not None and answer_number == right_number

def valid_answer(answer, right):
    return answer is not None and valid_iban(answer)