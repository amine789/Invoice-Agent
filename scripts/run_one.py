import sys
from pathlib import Path

from dotenv import dotenv_values
from openai import OpenAI

from invoice_agent.ingest import cap_size, load_pages, to_data_url
from invoice_agent.vlm import extract

pages = load_pages("data/receipt1.jpg")
print(len(pages))
print(pages[0].size)
small = cap_size(pages[0], max_side=1600)
print(small.size)
url = to_data_url(small)
env = dotenv_values(".env")
client = OpenAI(
    base_url=env["IA_VLM_BASE_URL"],
    api_key=env["IA_VLM_API_KEY"],
    timeout=90,
)
result = extract([url], client, env["IA_VLM_MODEL"])
print(result.invoice.total)
print(result.invoice.vendor.name)
print(result.invoice.issue_date)
print(result.invoice.vendor.address)


