"""The web service with a fake model and fake OCR: no GPU, no OCR models, no real keys."""

import io
import json
import os
import threading
from types import SimpleNamespace

import httpx2  # the OpenAI library builds its errors with httpx2 requests
import pymupdf
import pytest
from fastapi.testclient import TestClient
from openai import APIConnectionError, APITimeoutError
from PIL import Image

# api.py reads these when it is imported. Dummy values: the tests never use real keys.
for name, value in {
    "IA_SERVICE_API_KEY": "test-key",
    "IA_VLM_MODEL": "fake-model",
    "IA_VLM_BASE_URL": "http://localhost:1/v1",
    "IA_VLM_API_KEY": "fake-model-key",
}.items():
    os.environ.setdefault(name, value)

from invoice_agent import agent, api  # noqa: E402  (after the settings above)

REAL_CLIENT = api.client  # kept before the fake model replaces it

RECEIPT = {"document_type": "receipt", "vendor": {"name": "Shop"}, "issue_date": "11/04/18", "total": "12.40"}
KEY = {"X-API-Key": "test-key"}
REQUEST = httpx2.Request("POST", "http://localhost:1/v1/chat/completions")


class FakeModel:
    """Answers with `reply`, or raises `error`. Also answers /health's model list."""

    def __init__(self, reply=RECEIPT, error=None, finish_reason="stop"):
        self.reply, self.error, self.finish_reason = reply, error, finish_reason
        self.chat = SimpleNamespace(completions=SimpleNamespace(create=self.create))
        self.models = SimpleNamespace(list=self.list_models)

    def with_options(self, **options):
        return self

    def raise_if_broken(self):
        if self.error:
            raise self.error

    def list_models(self):
        self.raise_if_broken()
        return []

    def create(self, **request):
        self.raise_if_broken()
        message = SimpleNamespace(content=json.dumps(self.reply))
        return SimpleNamespace(
            choices=[SimpleNamespace(finish_reason=self.finish_reason, message=message)],
            usage=SimpleNamespace(prompt_tokens=100, completion_tokens=10),
        )


@pytest.fixture(autouse=True)
def setup(monkeypatch):
    monkeypatch.setattr(api, "SERVICE_KEY", "test-key")
    monkeypatch.setattr(api, "client", FakeModel())
    monkeypatch.setattr(agent, "read_words", lambda image: [])
    monkeypatch.setattr(agent, "page_lines", lambda words: [])


@pytest.fixture
def service():
    return TestClient(api.app)


def png() -> bytes:
    buffer = io.BytesIO()
    Image.new("RGB", (40, 40), "white").save(buffer, format="PNG")
    return buffer.getvalue()


def pdf() -> bytes:
    document = pymupdf.open()
    document.new_page()
    return document.tobytes()


def send(service, name, data, headers=KEY):
    return service.post("/extract", files={"file": (name, data)}, headers=headers)


def test_no_key_is_refused(service):
    assert send(service, "r.png", png(), headers={}).status_code == 401


def test_a_wrong_key_is_refused_before_the_model_is_called(service, monkeypatch):
    model = FakeModel(error=AssertionError("the model must not be called"))
    monkeypatch.setattr(api, "client", model)
    assert send(service, "r.png", png(), headers={"X-API-Key": "wrong"}).status_code == 401


def test_a_text_file_is_refused(service):
    reply = send(service, "notes.txt", b"hello")
    assert reply.status_code == 400
    assert reply.json()["detail"] == "notes.txt: unsupported file type .txt"


def test_a_broken_picture_is_refused_without_the_temporary_path(service):
    reply = send(service, "bad.png", b"not a picture")
    assert reply.status_code == 400
    assert reply.json()["detail"] == "bad.png: can't open the image"


def test_a_picture_gives_the_fields(service):
    reply = send(service, "r.png", png())
    assert reply.status_code == 200
    body = reply.json()
    assert body["document"]["total"] == "12.40"
    assert body["review"] is False and body["still_wrong"] == {}
    assert [step["step"] for step in body["steps"]] == ["read"]
    assert body["total_seconds"] >= 0


def test_a_pdf_gives_the_fields(service):
    reply = send(service, "invoice.pdf", pdf())
    assert reply.status_code == 200
    assert reply.json()["document"]["total"] == "12.40"


def test_model_down_is_503(service, monkeypatch):
    monkeypatch.setattr(api, "client", FakeModel(error=APIConnectionError(request=REQUEST)))
    assert send(service, "r.png", png()).status_code == 503


def test_model_too_slow_is_504(service, monkeypatch):
    monkeypatch.setattr(api, "client", FakeModel(error=APITimeoutError(request=REQUEST)))
    assert send(service, "r.png", png()).status_code == 504


def test_an_unusable_answer_is_502(service, monkeypatch):
    monkeypatch.setattr(api, "client", FakeModel(finish_reason="length"))  # cut off
    assert send(service, "r.png", png()).status_code == 502


def test_health_ok_when_the_model_answers(service):
    reply = service.get("/health")
    assert reply.status_code == 200 and reply.json()["status"] == "ok"


def test_health_503_when_the_model_is_down(service, monkeypatch):
    monkeypatch.setattr(api, "client", FakeModel(error=APIConnectionError(request=REQUEST)))
    assert service.get("/health").status_code == 503


def test_the_service_never_retries():
    assert REAL_CLIENT.max_retries == 0
    assert REAL_CLIENT.timeout == 90


def test_a_full_service_answers_503_at_once_without_calling_the_model(service, monkeypatch):
    monkeypatch.setattr(api, "in_progress", threading.BoundedSemaphore(1))
    api.in_progress.acquire()  # one request already in progress: no room left
    monkeypatch.setattr(api, "client", FakeModel(error=AssertionError("the model must not be called")))
    reply = send(service, "r.png", png())
    assert reply.status_code == 503 and reply.json()["detail"].startswith("busy")


def test_the_room_is_given_back_after_each_request_even_after_an_error(service, monkeypatch):
    monkeypatch.setattr(api, "in_progress", threading.BoundedSemaphore(1))
    assert send(service, "bad.png", b"not a picture").status_code == 400  # an error
    assert send(service, "r.png", png()).status_code == 200  # room again
    assert send(service, "r.png", png()).status_code == 200


def test_health_is_never_refused_when_full(service, monkeypatch):
    monkeypatch.setattr(api, "in_progress", threading.BoundedSemaphore(1))
    api.in_progress.acquire()
    assert service.get("/health").status_code == 200


def test_the_limit_is_32():
    assert api.MAX_IN_PROGRESS == 32
