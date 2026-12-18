"""Draw docs/images/agent_loop.png, the planned agent loop.

Usage: .venv/bin/python scripts/draw_agent.py
"""

from pathlib import Path

import pymupdf

OUT = Path(__file__).resolve().parent.parent / "docs" / "images" / "agent_loop.png"

MODEL = (0.12, 0.36, 0.65)
CODE = (0.36, 0.40, 0.47)
TOOL = (0.78, 0.36, 0.08)
GOOD = (0.10, 0.48, 0.34)
HUMAN = (0.62, 0.16, 0.20)
WHITE = (1, 1, 1)


def box(x, y, width, title, note, color):
    page.draw_rect(pymupdf.Rect(x, y, x + width, y + 42), color=color, fill=color)
    page.insert_text((x + 12, y + 18), title, fontname="hebo", fontsize=11.5, color=WHITE)
    page.insert_text((x + 12, y + 33), note, fontname="helv", fontsize=9, color=WHITE)


def path(points, label="", label_at=None):
    for start, end in zip(points, points[1:]):
        page.draw_line(start, end, color=CODE, width=1.3)
    (x0, y0), (x, y) = points[-2:]
    if x == x0:
        back = -7 if y > y0 else 7
        tip = [(x - 4, y + back), (x, y), (x + 4, y + back)]
    else:
        back = -7 if x > x0 else 7
        tip = [(x + back, y - 4), (x, y), (x + back, y + 4)]
    page.draw_polyline(tip, color=CODE, width=1.3)
    if label:
        page.insert_text(label_at, label, fontname="helv", fontsize=9.5)


page = pymupdf.open().new_page(width=620, height=430)

box(70, 10, 240, "1. Read", "the model reads the whole page", MODEL)
box(70, 92, 240, "2. Check", "our code looks for gaps and contradictions", CODE)
box(70, 194, 240, "3. Locate", "OCR finds the words and their positions", TOOL)
box(70, 276, 240, "4. Zoom", "cut that part out of the original picture", TOOL)
box(70, 358, 240, "5. Read again", "the model reads only the zoomed part", MODEL)
box(430, 92, 175, "Accept", "all checks pass", GOOD)
box(430, 194, 175, "Human review", "with the reason", HUMAN)

path([(190, 52), (190, 92)])
path([(190, 134), (190, 194)], "problem found", (198, 168))
path([(190, 236), (190, 276)])
path([(190, 318), (190, 358)])
path([(70, 379), (30, 379), (30, 113), (70, 113)])
page.insert_text((36, 258), "fill the gap,", fontname="helv", fontsize=8, rotate=90)
page.insert_text((46, 258), "check again", fontname="helv", fontsize=8, rotate=90)
path([(310, 106), (430, 106)], "no problem", (340, 101))
path([(310, 124), (370, 124), (370, 215), (430, 215)], "no steps left", (376, 170))

for row, (name, color) in enumerate([("model (GPU)", MODEL), ("our code", CODE), ("tool", TOOL)]):
    y = 300 + 20 * row
    page.draw_rect(pymupdf.Rect(430, y, 442, y + 12), color=color, fill=color)
    page.insert_text((450, y + 10), name, fontname="helv", fontsize=9.5)

OUT.parent.mkdir(exist_ok=True)
page.get_pixmap(dpi=200).save(OUT)
print(f"Wrote {OUT}")
