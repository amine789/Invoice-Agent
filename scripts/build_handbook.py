"""Build docs/InvoiceAgent_Handbook.pdf from docs/handbook.md.

Usage: .venv/bin/python scripts/build_handbook.py
"""

from pathlib import Path

from markdown_pdf import MarkdownPdf, Section

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "docs" / "handbook.md"
OUT = ROOT / "docs" / "InvoiceAgent_Handbook.pdf"

CSS = """
body { font-family: sans-serif; font-size: 11pt; line-height: 1.4; }
h1 { font-size: 20pt; margin-top: 18pt; }
h2 { font-size: 15pt; margin-top: 14pt; }
code, pre { font-family: monospace; font-size: 9pt; }
pre { background-color: #f4f4f4; padding: 6pt; }
table { border-collapse: collapse; }
th, td { border: 1px solid #999; padding: 4pt; font-size: 9.5pt; }
"""


MAX_CODE_LINE = 85  # longer lines in code blocks are cut off at the page edge


def warn_long_code_lines(text: str) -> None:
    inside = False
    for n, line in enumerate(text.splitlines(), 1):
        if line.startswith("```"):
            inside = not inside
        elif inside and len(line) > MAX_CODE_LINE:
            print(f"WARNING line {n}: code line is {len(line)} chars, will be cut off")


def main() -> None:
    warn_long_code_lines(SRC.read_text(encoding="utf-8"))
    pdf = MarkdownPdf(toc_level=2)
    pdf.meta["title"] = "InvoiceAgent Engineering Handbook"
    text = SRC.read_text(encoding="utf-8")
    section = Section(text, root=str(SRC.parent), paper_size="A4")  # root: where images are
    pdf.add_section(section, user_css=CSS)
    pdf.save(OUT)
    print(f"Wrote {OUT}")


if __name__ == "__main__":
    main()
