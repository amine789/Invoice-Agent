"""Load test: send requests to the running service at fixed rates and measure what comes back.

Start the GPU and the service first (handbook: "Dockerfile", steps 2 and 3), then:
    .venv/bin/python scripts/load_test.py
    .venv/bin/python scripts/load_test.py --rates 1,2 --seconds 30     (a shorter try)

Requests arrive at a fixed rate whatever the answers do ("open loop"), like real users:
request i leaves at i ÷ rate seconds, even if earlier ones are still waiting. So when the
service can't keep up, a queue builds and the latency shows it.

Saved in runs/load_test.jsonl: one line per request (rate, status, seconds).
"""

import io
import json
import statistics
import sys
import time
from concurrent.futures import ThreadPoolExecutor

import requests
from datasets import load_dataset
from dotenv import dotenv_values

from invoice_agent.eval.sources import DATASETS

URL = "http://localhost:8001/extract"
RATES = [1, 2, 2.5, 3, 4]  # requests per second, agreed 23 Dec around the expected limit (~2.7)
SECONDS = 60  # how long each rate runs
TIMEOUT = 300  # the caller's own limit: long enough to see a queue, not to hang forever
COUNT = 100  # SROIE development documents 0-99, used again and again

if "--rates" in sys.argv:
    RATES = [float(rate) for rate in sys.argv[sys.argv.index("--rates") + 1].split(",")]
if "--seconds" in sys.argv:
    SECONDS = int(sys.argv[sys.argv.index("--seconds") + 1])

key = dotenv_values(".env")["IA_SERVICE_API_KEY"]

# Turn the pictures into PNG files once, so that preparing them doesn't count as waiting.
address, _ = DATASETS["sroie"]
files = []
for document in load_dataset(address, split="train", streaming=True).take(COUNT):
    buffer = io.BytesIO()
    document["image"].save(buffer, format="PNG")
    files.append(buffer.getvalue())
print(f"{len(files)} documents loaded")


def send(number: int, rate: float, start: float) -> dict:
    """One request. A failure is recorded (status 0 if no answer at all), never raised."""
    sent = time.perf_counter()
    try:
        reply = requests.post(
            URL,
            headers={"X-API-Key": key},
            files={"file": (f"{number}.png", files[number % len(files)])},
            timeout=TIMEOUT,
        )
        status = reply.status_code
    except requests.RequestException:
        status = 0
    done = time.perf_counter()
    return {"rate": rate, "number": number, "status": status,
            "sent": sent - start, "done": done - start, "seconds": done - sent}


def run(rate: float) -> list[dict]:
    """Send rate × SECONDS requests, one every 1 ÷ rate seconds, and wait for all answers."""
    count = round(rate * SECONDS)
    start = time.perf_counter()
    with ThreadPoolExecutor(max_workers=count) as pool:  # one thread per request: never blocks
        waiting = []
        for number in range(count):
            time.sleep(max(0.0, start + number / rate - time.perf_counter()))
            waiting.append(pool.submit(send, number, rate, start))
        return [future.result() for future in waiting]


def report(rate: float, results: list[dict]) -> None:
    ok = [result for result in results if result["status"] == 200]
    errors = {}
    for result in results:
        if result["status"] != 200:
            errors[result["status"]] = errors.get(result["status"], 0) + 1
    # Throughput: answers that worked, from the first request sent to the last answer.
    window = max(result["done"] for result in results) - min(result["sent"] for result in results)
    line = f"{rate:>4} req/s: sent {len(results)}, ok {len(ok)}, throughput {len(ok) / window:.2f}/s"
    if ok:
        seconds = sorted(result["seconds"] for result in ok)
        p95 = seconds[max(0, round(0.95 * len(seconds)) - 1)]
        line += f", latency average {statistics.mean(seconds):.2f} s, p95 {p95:.2f} s, max {seconds[-1]:.2f} s"
    print(line + (f", errors {errors}" if errors else ""))


send(0, 0, time.perf_counter())  # warm-up, not counted
with open("runs/load_test.jsonl", "w") as file:
    for rate in RATES:
        results = run(rate)
        report(rate, results)
        for result in results:
            file.write(json.dumps(result) + "\n")
