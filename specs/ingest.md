# Ingest: spec

Roadmap row 3: a document becomes page pictures the model can read.
**Status:** all 16 criteria met and tested (IN-15, IN-16 added 2026-12-26 after the code review). Known gap: choice 3.

## Goal

Turn a document into pictures that Qwen2.5-VL can read, encoded as text that
fits in a JSON request. Digital PDFs and scans follow the same path. Page count
and picture size are limited, because they drive the visual tokens and the cost.

## In and out

- **In:** the path of a PDF, PNG or JPEG file.
- **Out:** one string per page: `data:image/png;base64,<the page as PNG>`.

```
invoice.pdf ─► load_pages ─► cap_size ─► to_data_url ─► vlm (row 4)
```

```python
def load_pages(path: str, max_pages: int = 4, dpi: int = 150) -> list[Image.Image]
def cap_size(image: Image.Image, max_side: int = 1600) -> Image.Image
def to_data_url(image: Image.Image) -> str
```

Code: `src/invoice_agent/ingest.py`. Tests: `tests/test_ingest.py`.

## Settings

| Setting | Value | Why |
|---|---|---|
| `max_pages` | 4 | limits cost per document (choice 3) |
| `dpi` | 150 | about 2,800 visual tokens per A4 page; 300 DPI costs 4 times as much |
| `max_side` | 1600 px | cuts a 4000×3000 photo from about 15,300 tokens to 2,400, and A4 at 150 DPI to 2,300 |

## Rules and edge cases

Accepted 2026-12-12:

| Case | Rule |
|---|---|
| File types | `.pdf`, `.png`, `.jpg` and `.jpeg`, in upper or lower case; anything else raises |
| Errors | always `ValueError`, and the message contains the file name |
| `max_pages` below 1 | raises `ValueError` |
| Document with 0 pages | raises `ValueError` |
| Image file | 1 picture with the file's own pixels; `dpi` applies to PDFs only |
| Photo stored sideways | turned upright using the rotation stored in the file (EXIF) |
| Transparent image | placed on a white background |
| Output of `load_pages` | always RGB pictures |

If something isn't covered here, ask; don't guess.

## Choices

Accepted 2026-12-12:

1. **Pictures, not extracted text.** A PDF library returns text, not fields, and
   finds nothing on a scan without a text layer. Baseline A tests this choice.
2. **Base64 inside the JSON request.** 33% more data, but no separate upload and
   no invoice hosted at a link.
3. **At most 4 pages; longer documents go to review.** The first 4 are read and the
   document is flagged, because the total is often on the last page. Known gap:
   `load_pages` doesn't report the real page count yet, so the rest is still
   dropped without a warning. Comes with `routing` (row 9).

Accepted 2026-12-13:

4. **PNG, not JPEG.** JPEG is smaller but can blur small digits.
5. **Never enlarge a picture.** It costs tokens and adds no detail.
6. **No temporary files,** so no customer document is left on disk.
7. **Errors are raised, not hidden.** The caller decides what to tell the user.

## Acceptance criteria

Each criterion gets a test with its number in the name: `test_in_1_...`.

**IN-1: a short document returns all its pages.**
- **Given** a 1-page PDF. **When** `load_pages(path)` runs.
- **Then** it returns 1 picture.
- **Why:** asking for page 2 of a 1-page PDF would crash.

**IN-2: a long document stops at the limit, in page order.**
- **Given** a 10-page PDF in which every page looks different.
- **When** `load_pages(path, max_pages=4)` runs.
- **Then** it returns pages 1, 2, 3 and 4, in that order.
- **Why:** the limit controls cost; a wrong order would split a long table.

**IN-3: `dpi` sets the sharpness.**
- **Given** a 1-page A4 PDF. **When** `load_pages` runs at 150 and at 300 DPI.
- **Then** both pictures are RGB, the first is 1240×1755 px, and the second is
  twice as wide and high, within 1 px.
- **Why:** Experiment 1 compares resolutions, so the setting must really work.

**IN-4: a file we can't read raises a clear error.**
- **Given** a `.pdf` and a `.jpg` path that don't exist, a `.pdf` and a `.jpg`
  containing only plain text, and a password-protected PDF.
- **When** `load_pages(path)` runs on each.
- **Then** each raises `ValueError` with the file name in the message.
- **Why:** `vlm` and `api` can handle one known error; an empty list would look
  like an invoice without pages.

**IN-5: a big picture shrinks and keeps its shape.**
- **Given** pictures of 4000×3000 and 3000×4000 px. **When** `cap_size` runs.
- **Then** the results are 1600×1200 and 1200×1600.
- **Why:** swapped sides don't crash; they silently distort the text.

**IN-6: a picture within the limit is unchanged.**
- **Given** pictures of 800×600 and 1600×1600 px. **When** `cap_size` runs.
- **Then** the sizes stay the same.
- **Why:** a picture exactly at the limit is allowed, and small ones never grow.

**IN-7: the result is one string with the right label.**
- **Given** any RGB picture. **When** `to_data_url(image)` runs.
- **Then** it returns a `str` starting with `data:image/png;base64,`.
- **Why:** without the label, the server can't tell what the letters are.

**IN-8: nothing is lost in the encoding.**
- **Given** an RGB picture. **When** its data URL is decoded again.
- **Then** the result is a PNG of the same size with identical pixels.
- **Why:** the model must see exactly the picture we prepared.

**IN-9: an image file keeps its own pixels.**
- **Given** an 800×1200 px JPEG whose metadata says 300 DPI.
- **When** `load_pages(path)` runs. **Then** it returns 1 picture of 800×1200 px.
- **Why:** rendering it like a PDF would return 400×600. The SROIE and CORD receipts are image
  files, and blurred digits would lower the scores without any error.

**IN-10: the three functions fit together.**
- **Given** a 2-page A4 PDF.
- **When** `[to_data_url(cap_size(p)) for p in load_pages(path)]` runs.
- **Then** it returns 2 strings that decode to PNGs with a longest side of 1600 px.
- **Why:** this is exactly how `vlm` will call them.

**IN-11: other file types are refused.**
- **Given** `notes.txt` containing "hello", a valid `.gif` image, and a valid PDF
  named `INVOICE.PDF`.
- **When** `load_pages(path)` runs on each.
- **Then** the text file and the `.gif` raise `ValueError`; the PDF returns its
  pages.
- **Why:** PyMuPDF would silently turn the text file into a picture.

**IN-12: fewer than 1 page is refused.**
- **Given** a 1-page PDF read with `max_pages=0` and `-1`, and a PDF with 0 pages
  read with the default limit.
- **When** `load_pages` runs on each. **Then** each raises `ValueError`.
- **Why:** an empty list would hide a wrong setting or an empty document.

**IN-13: a sideways photo is turned upright.**
- **Given** a 1200×800 px, 150 DPI JPEG with EXIF orientation 6 (turn 90° clockwise),
  and its left half red.
- **When** `load_pages(path)` runs.
- **Then** it returns 1 picture of 800×1200 px with its top half red.
- **Why:** phones often store photos sideways, and turned text is harder to read.

**IN-14: a transparent image gets a white background.**
- **Given** a fully transparent 100×100 px, 150 DPI PNG. **When** `load_pages(path)` runs.
- **Then** it returns 1 RGB picture in which every pixel is white.
- **Why:** a black background would hide black text.

**IN-15: a huge picture is refused with a clear error.**
- **Given** a picture over Pillow's limit (2 × `MAX_IMAGE_PIXELS`, about 179 million
  pixels; the test lowers the limit so a 30×30 picture stands in).
- **When** `load_pages(path)` runs. **Then** it raises `ValueError`.
- **Why:** Pillow's `DecompressionBombError` is not an `OSError`; uncaught, the
  service answered 500 instead of 400. The file itself can be tiny.

**IN-16: files are closed after reading.**
- **Given** a PNG and a 1-page PDF. **When** `load_pages` runs on each.
- **Then** both files are closed afterwards.
- **Why:** a long-running service shouldn't rely on Python to close files later;
  the operating system limits how many can be open at once.

## Out of scope

- Reading the text or finding the fields (`vlm`, row 4).
- Straightening, rotating or cleaning up scans.
- Opening password-protected PDFs.
- Checking upload types and file sizes (`api`, row 10).
