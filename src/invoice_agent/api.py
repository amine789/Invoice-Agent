import os
import secrets
import tempfile
import threading
from pathlib import Path

from fastapi import FastAPI, File, Header, HTTPException, UploadFile
from openai import APIConnectionError, APIError, APITimeoutError, OpenAI

from invoice_agent.agent import run_agent
from invoice_agent.ingest import load_pages
from invoice_agent.vlm import ExtractionError

# Settings come from environment variables: .env on the laptop, a Kubernetes Secret in
# production. A missing one stops the service at start, not at the first request.
SERVICE_KEY = os.environ["IA_SERVICE_API_KEY"]  # callers send it in the X-API-Key header
MODEL = os.environ["IA_VLM_MODEL"]
client = OpenAI(
    base_url=os.environ["IA_VLM_BASE_URL"],
    api_key=os.environ["IA_VLM_API_KEY"],  # the model's key: callers never see it
    timeout=90,  # same as agent_exam.py
    max_retries=0,  # retry at one layer only: the caller decides (handbook, ADR-010)
)

app = FastAPI(title="InvoiceAgent", version="0.1.0")

# Load shedding: at most this many /extract requests in progress; the next one gets 503 at
# once instead of waiting in memory. Without it, the container died in the load test at
# 6 requests/s (23 Dec), most likely out of memory (Docker had 8.3 GB; not proven). A guess
# from measured numbers, not measured:
# about 16 are in progress at the GPU's limit (3.2 docs/s x ~5 s, Little's law), and 2 x 16
# leaves room for slow documents and uneven arrivals while keeping the wait near 10 s.
MAX_IN_PROGRESS = 32
in_progress = threading.BoundedSemaphore(MAX_IN_PROGRESS)


@app.get("/health")
def health() -> dict:
    """The service is up and the model answers. 503 if the model doesn't."""
    try:
        # A guess, not measured: 5 s, so the check itself stays quick.
        client.with_options(timeout=5).models.list()
    except APIError as error:  # model down, too slow, or refusing
        raise HTTPException(503, f"the model is not reachable: {type(error).__name__}") from None
    return {"status": "ok", "model": MODEL}


# A plain `def`, not `async def`: FastAPI runs each request in its own thread, so several
# requests wait for the model at the same time and vLLM can batch them (Run 2).
@app.post("/extract")
def extract(file: UploadFile = File(...), x_api_key: str = Header(default="")) -> dict:
    """A picture (PNG, JPG) or a PDF in, the fields out. For a PDF, only page 1 for now."""
    # 1. The key first, before any work. compare_digest takes the same time for any
    #    wrong key, so the timing gives no hint about how much of the key was right.
    if not secrets.compare_digest(x_api_key.encode(), SERVICE_KEY.encode()):
        raise HTTPException(401, "missing or wrong X-API-Key")

    # 2. Room for one more? If not, 503 at once: no memory used, no waiting.
    if not in_progress.acquire(blocking=False):
        raise HTTPException(503, "busy: too many documents in progress, try again later")
    try:
        return process(file)
    finally:
        in_progress.release()  # always, also after an error


def process(file: UploadFile) -> dict:
    """The work behind /extract: the file to a picture, then the agent."""
    # 1. The file to a picture. load_pages opens files by path and checks the type,
    #    so the upload is saved for a moment in a folder that is deleted right after.
    name = file.filename or "upload"
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / f"upload{Path(name).suffix.lower()}"
        path.write_bytes(file.file.read())
        try:
            image = load_pages(str(path), max_pages=1)[0]
        except ValueError as error:
            reason = str(error).split(": ", 1)[-1]  # drop the temporary path from the message
            raise HTTPException(400, f"{name}: {reason}") from None

    # 2. The agent. APITimeoutError first: it is a kind of APIConnectionError.
    try:
        result = run_agent(image, client, MODEL)
    except APITimeoutError:
        raise HTTPException(504, "the model took too long") from None
    except APIConnectionError:
        raise HTTPException(503, "the model is not reachable") from None
    except (ExtractionError, APIError) as error:  # the model answered, but badly
        raise HTTPException(502, f"the model's answer was unusable: {error}") from None

    log = result["log"]
    return {
        "document": result["document"].model_dump(),
        "review": log["review"],
        "still_wrong": log["still_wrong"],
        "steps": log["steps"],
        "total_seconds": log["total_seconds"],
    }
