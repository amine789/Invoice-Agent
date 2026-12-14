"""Create an invented one-page invoice with known values: data/test_invoice.pdf."""

from pathlib import Path

import pymupdf

OUT = Path(__file__).resolve().parent.parent / "data" / "test_invoice.pdf"
COLUMNS = (60, 300, 380, 470)
ROWS = [
    ("Beschreibung", "Menge", "Einzelpreis", "Betrag"),
    ("Wartung Heizungsanlage", "2", "95,00 EUR", "190,00 EUR"),
    ("Schrauben M8x40, Packung", "12", "14,90 EUR", "178,80 EUR"),
    ("Anfahrt", "1", "49,00 EUR", "49,00 EUR"),
]
LINES = [
    (60, 70, 18, "Schulz GmbH"),
    (60, 90, 10, "Industriestraße 112, 70565 Stuttgart"),
    (60, 104, 10, "USt-IdNr.: DE123456789"),
    (60, 160, 10, "Müller AG"),
    (60, 174, 10, "Hauptstraße 5, 10115 Berlin"),
    (60, 230, 16, "Rechnung"),
    (60, 255, 10, "Rechnungsnummer: RE-2026-0457"),
    (60, 270, 10, "Rechnungsdatum: 12.11.2026"),
    (60, 285, 10, "Fällig am: 26.11.2026"),
    (380, 450, 10, "Nettobetrag"),
    (470, 450, 10, "417,80 EUR"),
    (380, 466, 10, "MwSt. 19 %"),
    (470, 466, 10, "79,38 EUR"),
    (380, 486, 12, "Gesamtbetrag"),
    (470, 486, 12, "497,18 EUR"),
    (60, 560, 10, "IBAN: DE89 3704 0044 0532 0130 00"),
]


def main() -> None:
    doc = pymupdf.open()
    page = doc.new_page(width=595, height=842)
    for x, y, size, text in LINES:
        page.insert_text((x, y), text, fontsize=size)
    for i, row in enumerate(ROWS):
        for x, text in zip(COLUMNS, row, strict=True):
            page.insert_text((x, 340 + i * 22), text, fontsize=10)
    page.draw_line((60, 346), (535, 346))
    OUT.parent.mkdir(exist_ok=True)
    doc.save(OUT)
    print(f"Wrote {OUT}")


if __name__ == "__main__":
    main()
