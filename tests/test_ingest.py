"""One test per acceptance criterion in specs/ingest.md (IN-1 to IN-14).

Every PDF and image is created here, so no licensed document is needed.
"""

import base64
import io

import pymupdf
import pytest
from PIL import Image, ImageChops

from invoice_agent.ingest import cap_size, load_pages, to_data_url

A4 = (595, 842)  # points
EXIF_ORIENTATION = 0x0112
PREFIX = "data:image/png;base64,"

# A valid PDF whose page list is empty. PyMuPDF can't create one, so it is written by hand.
ZERO_PAGE_PDF = b"""%PDF-1.4
1 0 obj
<</Type/Catalog/Pages 2 0 R>>
endobj
2 0 obj
<</Type/Pages/Kids[]/Count 0>>
endobj
trailer
<</Root 1 0 R/Size 3>>
%%EOF
"""


def make_pdf(path, pages=1, **save_options):
    """Page n gets a black bar that is n * 50 points wide, so every page looks different."""
    doc = pymupdf.open()
    for n in range(1, pages + 1):
        page = doc.new_page(width=A4[0], height=A4[1])
        page.draw_rect(pymupdf.Rect(0, 100, n * 50, 200), color=(0, 0, 0), fill=(0, 0, 0))
    doc.save(path, **save_options)
    return str(path)


def bar_number(picture):
    """Read the page number back from the width of its black bar."""
    y = round(picture.height * 150 / A4[1])
    dark = sum(picture.getpixel((x, y))[0] < 128 for x in range(picture.width))
    return round(dark / picture.width * A4[0] / 50)


def decode(url):
    return Image.open(io.BytesIO(base64.b64decode(url.removeprefix(PREFIX), validate=True)))


def test_in_1_short_document_returns_all_pages(tmp_path):
    assert len(load_pages(make_pdf(tmp_path / "one.pdf", pages=1))) == 1


def test_in_2_long_document_stops_at_limit_in_order(tmp_path):
    pages = load_pages(make_pdf(tmp_path / "ten.pdf", pages=10), max_pages=4)
    assert [bar_number(p) for p in pages] == [1, 2, 3, 4]


def test_in_3_dpi_sets_the_sharpness(tmp_path):
    path = make_pdf(tmp_path / "a4.pdf")
    low = load_pages(path, dpi=150)[0]
    high = load_pages(path, dpi=300)[0]
    assert low.mode == high.mode == "RGB"
    assert low.size == (1240, 1755)
    assert high.width == pytest.approx(2 * low.width, abs=1)
    assert high.height == pytest.approx(2 * low.height, abs=1)


@pytest.mark.parametrize(
    "name", ["missing.pdf", "corrupt.pdf", "password.pdf", "missing.jpg", "corrupt.jpg"]
)
def test_in_4_unreadable_file_raises_clear_error(tmp_path, name):
    path = tmp_path / name
    if path.stem == "corrupt":
        path.write_text("hello")
    elif path.stem == "password":
        make_pdf(path, encryption=pymupdf.PDF_ENCRYPT_AES_256, user_pw="user", owner_pw="owner")
    with pytest.raises(ValueError, match=path.name):
        load_pages(str(path))


@pytest.mark.parametrize(
    ("size", "expected"), [((4000, 3000), (1600, 1200)), ((3000, 4000), (1200, 1600))]
)
def test_in_5_big_picture_shrinks_and_keeps_shape(size, expected):
    assert cap_size(Image.new("RGB", size)).size == expected


@pytest.mark.parametrize("size", [(800, 600), (1600, 1600)])
def test_in_6_picture_within_limit_is_unchanged(size):
    assert cap_size(Image.new("RGB", size)).size == size


def test_in_7_result_is_one_labelled_string():
    url = to_data_url(Image.new("RGB", (10, 10)))
    assert isinstance(url, str)
    assert url.startswith(PREFIX)


def test_in_8_nothing_is_lost_in_the_encoding(tmp_path):
    original = load_pages(make_pdf(tmp_path / "a4.pdf"))[0]
    decoded = decode(to_data_url(original))
    assert decoded.format == "PNG"
    assert decoded.size == original.size
    assert ImageChops.difference(decoded, original).getbbox() is None


def test_in_9_image_file_keeps_its_own_pixels(tmp_path):
    path = tmp_path / "receipt.jpg"
    Image.new("RGB", (800, 1200), "white").save(path, dpi=(300, 300))
    assert [p.size for p in load_pages(str(path))] == [(800, 1200)]


def test_in_10_the_three_functions_fit_together(tmp_path):
    path = make_pdf(tmp_path / "two.pdf", pages=2)
    urls = [to_data_url(cap_size(p)) for p in load_pages(path)]
    assert [max(decode(url).size) for url in urls] == [1600, 1600]


def test_in_11_text_file_is_refused(tmp_path):
    path = tmp_path / "notes.txt"
    path.write_text("hello")
    with pytest.raises(ValueError, match="notes.txt"):
        load_pages(str(path))


def test_in_11_other_image_type_is_refused(tmp_path):
    path = tmp_path / "animation.gif"
    Image.new("RGB", (10, 10)).save(path)
    with pytest.raises(ValueError, match="animation.gif"):
        load_pages(str(path))


def test_in_11_upper_case_ending_is_accepted(tmp_path):
    assert len(load_pages(make_pdf(tmp_path / "INVOICE.PDF"))) == 1


@pytest.mark.parametrize("max_pages", [0, -1])
def test_in_12_page_limit_below_1_is_refused(tmp_path, max_pages):
    with pytest.raises(ValueError, match="max_pages"):
        load_pages(make_pdf(tmp_path / "one.pdf"), max_pages=max_pages)


def test_in_12_document_without_pages_is_refused(tmp_path):
    path = tmp_path / "zero.pdf"
    path.write_bytes(ZERO_PAGE_PDF)
    with pytest.raises(ValueError, match="no pages"):
        load_pages(str(path))


def test_in_13_sideways_photo_is_turned_upright(tmp_path):
    path = tmp_path / "sideways.jpg"
    photo = Image.new("RGB", (1200, 800), "blue")
    photo.paste("red", (0, 0, 600, 800))
    exif = Image.Exif()
    exif[EXIF_ORIENTATION] = 6
    photo.save(path, exif=exif, dpi=(150, 150))

    pages = load_pages(str(path))

    assert [p.size for p in pages] == [(800, 1200)]
    top, bottom = pages[0].getpixel((400, 100)), pages[0].getpixel((400, 1100))
    assert top[0] > 200 and top[2] < 50  # red
    assert bottom[2] > 200 and bottom[0] < 50  # blue


def test_in_14_transparent_image_gets_white_background(tmp_path):
    path = tmp_path / "transparent.png"
    Image.new("RGBA", (100, 100), (0, 0, 0, 0)).save(path, dpi=(150, 150))
    pages = load_pages(str(path))
    assert [p.mode for p in pages] == ["RGB"]
    assert pages[0].getextrema() == ((255, 255),) * 3


def test_in_15_huge_picture_is_refused_with_a_clear_error(tmp_path, monkeypatch):
    # Pillow refuses pictures over 2 x MAX_IMAGE_PIXELS. Lowering the limit to 100
    # lets a 30x30 picture (900 pixels) stand in for a real ~179-million-pixel one.
    monkeypatch.setattr(Image, "MAX_IMAGE_PIXELS", 100)
    path = tmp_path / "huge.png"
    Image.new("RGB", (30, 30), "white").save(path)
    with pytest.raises(ValueError, match="can't open the image"):
        load_pages(str(path))


def test_in_16_files_are_closed_after_reading(tmp_path):
    picture = tmp_path / "page.png"
    Image.new("RGB", (100, 100), "white").save(picture)
    pdf = make_pdf(tmp_path / "doc.pdf")
    opened = []
    real_image_open, real_pdf_open = Image.open, pymupdf.open

    def spy_image(*args, **kwargs):
        opened.append(real_image_open(*args, **kwargs))
        return opened[-1]

    def spy_pdf(*args, **kwargs):
        opened.append(real_pdf_open(*args, **kwargs))
        return opened[-1]

    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(Image, "open", spy_image)
        patch.setattr(pymupdf, "open", spy_pdf)
        load_pages(str(picture))
        load_pages(pdf)
    image_file, pdf_file = opened
    assert image_file.fp is None  # Pillow drops its file once closed
    assert pdf_file.is_closed
