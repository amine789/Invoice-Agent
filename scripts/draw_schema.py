"""Draw docs/images/data_schema.png. The fields are read from schema.py, so it can't go stale.

Usage: .venv/bin/python scripts/draw_schema.py
"""

from pathlib import Path

import pymupdf

from invoice_agent.schema import Document, Invoice, Party, Receipt, Shop, Vendor

OUT = Path(__file__).resolve().parent.parent / "docs" / "images" / "data_schema.png"

SHARED = (0.36, 0.40, 0.47)
INVOICE = (0.12, 0.36, 0.65)
RECEIPT = (0.10, 0.48, 0.34)
INK = (0.13, 0.15, 0.18)
HOLDS = (0.78, 0.36, 0.08)
LINE = 17  # height of one field


def box(page, x, y, width, title, note, fields, color):
    """Draw one class: a coloured title, then its fields. Return the bottom edge."""
    bottom = y + 40 + LINE * len(fields) + 8
    page.draw_rect(pymupdf.Rect(x, y, x + width, bottom), color=color, fill=(1, 1, 1), width=1.2)
    page.draw_rect(pymupdf.Rect(x, y, x + width, y + 34), color=color, fill=color)
    page.insert_text((x + 10, y + 15), title, fontname="hebo", fontsize=12, color=(1, 1, 1))
    page.insert_text((x + 10, y + 28), note, fontname="helv", fontsize=8.5, color=(1, 1, 1))
    for row, field in enumerate(fields):
        place = (x + 12, y + 52 + LINE * row)
        page.insert_text(place, field, fontname="cour", fontsize=10.5, color=INK)
    return bottom


def arrow(page, start, end, color):
    page.draw_line(start, end, color=color, width=1.3)
    x, y = end
    page.draw_polyline([(x - 4, y - 7), (x, y), (x + 4, y - 7)], color=color, width=1.3)


def own_fields(cls):
    """The fields written in this class itself, not the inherited ones."""
    fields = []
    for name, kind in cls.__annotations__.items():
        if name == "document_type" and cls is not Document:
            continue
        for part in (Shop, Party, Vendor):
            if kind in (part, part | None):
                name = f"{name}: {part.__name__}"
        fields.append(name)
    if cls is Invoice:  # customer and vendor last, so that their lines don't cross
        fields.sort(key=lambda name: (":" in name, name if ":" in name else ""))
    return fields


def contains(page, cls, field, right_edge, top, target_x, target_y):
    """Dashed line from a field to the class it holds."""
    y = top + 49 + LINE * own_fields(cls).index(field)
    lane = target_x - 45
    points = [(right_edge, y), (lane, y), (lane, target_y), (target_x, target_y)]
    for start, end in zip(points, points[1:]):
        page.draw_line(start, end, color=HOLDS, width=1.4, dashes="[4 3]")
    tip = [(target_x - 7, target_y - 4), (target_x, target_y), (target_x - 7, target_y + 4)]
    page.draw_polyline(tip, color=HOLDS, width=1.4)


page = pymupdf.open().new_page(width=650, height=470)

# Left: the documents. Right: the classes their vendor and customer fields hold.
bottom = box(page, 95, 10, 185, "Document", "what both types have", own_fields(Document), SHARED)
page.draw_line((187, bottom), (187, bottom + 14), color=SHARED, width=1.3)
page.draw_line((85, bottom + 14), (277, bottom + 14), color=SHARED, width=1.3)
arrow(page, (85, bottom + 14), (85, 180), SHARED)
arrow(page, (277, bottom + 14), (277, 180), SHARED)
receipt_bottom = box(page, 10, 180, 150, "Receipt", "Document, plus:", own_fields(Receipt), RECEIPT)
invoice_bottom = box(page, 185, 180, 185, "Invoice", "Document, plus:", own_fields(Invoice), INVOICE)

bottom = box(page, 470, 10, 155, "Shop", "a name and address", own_fields(Shop), SHARED)
arrow(page, (547, bottom), (547, 215), SHARED)
bottom = box(page, 470, 215, 155, "Party", "Shop, plus:", own_fields(Party), INVOICE)
arrow(page, (547, bottom), (547, 320), SHARED)
vendor_bottom = box(page, 470, 320, 155, "Vendor", "Party, plus:", own_fields(Vendor), INVOICE)

contains(page, Document, "vendor: Shop", 280, 10, 470, 76)
contains(page, Invoice, "customer: Party", 370, 180, 470, 263)
contains(page, Invoice, "vendor: Vendor", 370, 180, 470, 352)

# Receipt's vendor: under everything, into Party from the right, so no line is crossed.
y = 180 + 49 + LINE * own_fields(Receipt).index("vendor: Party")
low = max(invoice_bottom, vendor_bottom) + 14
points = [(160, y), (172, y), (172, low), (640, low), (640, 248), (625, 248)]
for start, end in zip(points, points[1:]):
    page.draw_line(start, end, color=HOLDS, width=1.4, dashes="[4 3]")
page.draw_polyline([(632, 244), (625, 248), (632, 252)], color=HOLDS, width=1.4)

# What the two kinds of line mean.
key = low + 22
arrow(page, (22, key), (22, key + 22), SHARED)
page.insert_text((40, key + 15), "inherits: gets all its fields, adds more", fontname="helv", fontsize=9.5)
page.draw_line((252, key + 11), (272, key + 11), color=HOLDS, width=1.4, dashes="[4 3]")
page.draw_polyline([(265, key + 7), (272, key + 11), (265, key + 15)], color=HOLDS, width=1.4)
page.insert_text((280, key + 15), "contains: this field holds that class", fontname="helv", fontsize=9.5)

OUT.parent.mkdir(exist_ok=True)
page.get_pixmap(dpi=200).save(OUT)
print(f"Wrote {OUT}")
