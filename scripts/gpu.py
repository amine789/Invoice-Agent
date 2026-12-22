"""Start, check and shut down the rented GPU that runs vLLM.

    .venv/bin/python scripts/gpu.py start     rent the GPU (asks first, costs money)
    .venv/bin/python scripts/gpu.py start --no-prefix-cache   the same, with vLLM's prefix cache off
    .venv/bin/python scripts/gpu.py status    is it running, is the model ready?
    .venv/bin/python scripts/gpu.py stop      delete it, so it costs nothing

Settings: scripts/pod_settings.json. Keys: RUNPOD_API_KEY and IA_VLM_API_KEY in .env.
Closing the laptop does NOT stop the GPU. Only `stop` does.
"""

import json
import re
import sys
import urllib.error
import urllib.request
from pathlib import Path

from dotenv import dotenv_values

ROOT = Path(__file__).resolve().parent.parent
ENV = ROOT / ".env"
SETTINGS = json.loads((ROOT / "scripts" / "pod_settings.json").read_text())
API = "https://api.runpod.io/v2"
LAST_KNOWN_PRICE = "$0.89 per hour plus disk (RTX 4090, 13 Dec 2026)"


def request(method: str, url: str, key: str, body: dict | None = None) -> dict:
    """Send one HTTP request and return the JSON reply (empty if there is none)."""
    call = urllib.request.Request(
        url,
        method=method,
        data=json.dumps(body).encode() if body else None,
        headers={
            "Authorization": f"Bearer {key}",
            "Content-Type": "application/json",
            "User-Agent": "gpu-script",
        },
    )
    with urllib.request.urlopen(call, timeout=60) as reply:
        text = reply.read()
    return json.loads(text) if text else {}


def runpod(method: str, path: str, body: dict | None = None) -> dict:
    key = dotenv_values(ENV).get("RUNPOD_API_KEY")
    if not key:
        sys.exit("RUNPOD_API_KEY is missing in .env")
    try:
        return request(method, API + path, key, body)
    except urllib.error.HTTPError as error:
        details = error.read().decode(errors="replace")[:500]
        sys.exit(f"Runpod refused {method} {path}: {error.code} {details}")


def our_pods() -> list[dict]:
    """Only Pods with our name: the script never touches anything else on the account."""
    pods = runpod("GET", "/pods?limit=100")["pods"]
    return [
        pod for pod in pods if pod["name"] == SETTINGS["name"] and pod["status"] != "TERMINATED"
    ]


def server_url(pod: dict) -> str:
    return f"https://{pod['id']}-8000.proxy.runpod.net/v1"


def price_text() -> str:
    """The current price, or the last known one if the key may not read the price list."""
    gpu = SETTINGS["gpu"]["id"]
    key = dotenv_values(ENV).get("RUNPOD_API_KEY", "")
    try:
        catalog = request("GET", f"{API}/catalog/gpus?limit=100", key)["gpus"]
        price = next(item["price"]["secure"] for item in catalog if item["id"] == gpu)
        return f"${price} per hour plus disk"
    except (urllib.error.HTTPError, StopIteration):
        return f"current price unknown, last known: {LAST_KNOWN_PRICE}"


def start(no_prefix_cache: bool = False) -> None:
    if our_pods():
        sys.exit("The GPU is already rented. Use `status` or `stop`.")
    settings = dict(SETTINGS)
    if no_prefix_cache:
        settings["cmd"] = SETTINGS["cmd"] + ["--no-enable-prefix-caching"]
    print(f"{SETTINGS['gpu']['id']}, {SETTINGS['image']}: {price_text()}")
    print("vLLM options: " + " ".join(settings["cmd"][1:]))
    if input("Rent it now? Type yes: ").strip().lower() != "yes":
        sys.exit("Nothing was started.")
    pod = runpod("POST", "/pods", settings)
    print(f"Started {pod['id']} for ${pod['cost']} per hour. It costs money until you run `stop`.")
    line = f"IA_VLM_BASE_URL={server_url(pod)}"
    ENV.write_text(re.sub(r"^IA_VLM_BASE_URL=.*$", line, ENV.read_text(), flags=re.MULTILINE))
    print("Saved the server's address in .env. The model still has to load: use `status`.")


def status() -> None:
    pods = our_pods()
    if not pods:
        print("No GPU is running.")
    for pod in pods:
        print(f"{pod['id']}: {pod['status']}, ${pod['cost']} per hour")
        try:
            request("GET", f"{server_url(pod)}/models", dotenv_values(ENV)["IA_VLM_API_KEY"])
            print("The model is ready.")
        except OSError as error:
            print(f"The model is not ready yet ({error}).")


def stop() -> None:
    for pod in our_pods():
        runpod("DELETE", f"/pods/{pod['id']}")
        print(f"Deleted {pod['id']}.")
    left = our_pods()
    if left:
        sys.exit(f"STILL THERE: {[pod['id'] for pod in left]}. Check console.runpod.io now!")
    print("No GPU is running.")


COMMANDS = {"start": start, "status": status, "stop": stop}

if __name__ == "__main__":
    if sys.argv[1:] == ["start", "--no-prefix-cache"]:
        start(no_prefix_cache=True)
    elif len(sys.argv) == 2 and sys.argv[1] in COMMANDS:
        COMMANDS[sys.argv[1]]()
    else:
        sys.exit(__doc__)
