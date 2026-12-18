"""One test per acceptance criterion in specs/vlm.md (VL-1 to VL-9), with a fake client.

VL-10 needs vLLM on a GPU and is not covered here.
"""

import json
import time
from types import SimpleNamespace

import openai
import pytest

from invoice_agent.schema import DOCUMENT, Invoice
from invoice_agent.vlm import ANSWER_FORMAT, EXAMPLES, INSTRUCTIONS, ExtractionError, extract

MODEL = "test-model"
URL = "data:image/png;base64,AAAA"
GOOD = {
    "document_type": "invoice",
    "vendor": {"name": "Schulz GmbH"},
    "vat_amount": None,
    "total": "119,00 €",
}


class FakeClient:
    """Stands in for the OpenAI client: records each request and returns a prepared reply."""

    def __init__(self, content=None, finish_reason="stop", delay=0.0):
        self.requests = []
        self.content = content
        self.finish_reason = finish_reason
        self.delay = delay
        self.chat = SimpleNamespace(completions=SimpleNamespace(create=self.create))

    def create(self, **request):
        self.requests.append(request)
        time.sleep(self.delay)
        message = SimpleNamespace(content=self.content)
        return SimpleNamespace(
            choices=[SimpleNamespace(finish_reason=self.finish_reason, message=message)],
            usage=SimpleNamespace(prompt_tokens=2700, completion_tokens=400),
        )


def test_vl_1_valid_reply_becomes_an_invoice():
    result = extract([URL], FakeClient(json.dumps(GOOD)), MODEL)
    assert isinstance(result.document, Invoice)
    assert result.document.vendor.name == "Schulz GmbH"
    assert result.document.total == "119,00 €"


def test_vl_2_instructions_first_then_pages_in_order():
    client = FakeClient(json.dumps(GOOD))
    urls = [URL + "1", URL + "2", URL + "3"]
    extract(urls, client, MODEL)
    system, user = client.requests[0]["messages"]
    assert system["role"] == "system"
    assert system["content"].startswith(INSTRUCTIONS)
    assert user["role"] == "user"
    assert [part["image_url"]["url"] for part in user["content"]] == urls


def test_vl_3_request_carries_schema_and_settings():
    client = FakeClient(json.dumps(GOOD))
    extract([URL], client, MODEL)
    request = client.requests[0]
    schema = DOCUMENT.json_schema()
    assert request["response_format"]["type"] == "json_schema"
    assert request["response_format"]["json_schema"]["schema"] == schema
    system_text = request["messages"][0]["content"]
    assert json.loads(system_text.removeprefix(INSTRUCTIONS + EXAMPLES + ANSWER_FORMAT)) == schema
    assert request["model"] == MODEL
    assert request["temperature"] == 0
    assert request["max_tokens"] == 2048


def test_vl_4_missing_value_stays_none():
    assert extract([URL], FakeClient(json.dumps(GOOD)), MODEL).document.vat_amount is None


def test_vl_5_cut_off_reply_raises():
    client = FakeClient('{"document_type": "invoi', finish_reason="length")
    with pytest.raises(ExtractionError, match="cut off"):
        extract([URL], client, MODEL)


@pytest.mark.parametrize(
    "content",
    [
        None,
        "Sorry, I can't",
        json.dumps({"document_type": "invoice"}),
        json.dumps({"document_type": "SECRET-123", "vendor": {}}),
    ],
    ids=["empty", "not-json", "no-vendor", "wrong-type"],
)
def test_vl_6_invalid_reply_raises_without_leaking(content):
    with pytest.raises(ExtractionError) as caught:
        extract([URL], FakeClient(content), MODEL)
    assert "SECRET-123" not in str(caught.value)


def test_vl_7_tokens_and_time_are_returned():
    result = extract([URL], FakeClient(json.dumps(GOOD), delay=0.05), MODEL)
    assert (result.input_tokens, result.output_tokens) == (2700, 400)
    assert result.seconds >= 0.05


def test_vl_8_no_pages_no_request():
    client = FakeClient(json.dumps(GOOD))
    with pytest.raises(ValueError):
        extract([], client, MODEL)
    assert client.requests == []


def test_vl_9_server_failure_is_not_a_bad_reply():
    # A real client, but nothing listens on this local port.
    client = openai.OpenAI(base_url="http://127.0.0.1:1/v1", api_key="EMPTY", max_retries=0)
    with pytest.raises(openai.APIConnectionError):
        extract([URL], client, MODEL)
