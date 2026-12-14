"""Send one document to the model and print the result.

Usage: .venv/bin/python scripts/extract_one.py data/test_invoice.pdf
Reads IA_VLM_BASE_URL, IA_VLM_API_KEY and IA_VLM_MODEL from .env.
"""

import sys
from pathlib import Path

from dotenv import dotenv_values
from openai import OpenAI

from invoice_agent.ingest import cap_size, load_pages, to_data_url
from invoice_agent.vlm import extract

ENV = Path(__file__).resolve().parent.parent / ".env"


def main() -> None:
    env = dotenv_values(ENV)
    client = OpenAI(base_url=env["IA_VLM_BASE_URL"], api_key=env["IA_VLM_API_KEY"], timeout=90)
    urls = [to_data_url(cap_size(page)) for page in load_pages(sys.argv[1])]
    result = extract(urls, client, env["IA_VLM_MODEL"])
    print(result.invoice.model_dump_json(indent=2))
    print(f"input tokens:  {result.input_tokens}")
    print(f"output tokens: {result.output_tokens}")
    print(f"seconds:       {result.seconds:.2f}")


if __name__ == "__main__":
    main()
