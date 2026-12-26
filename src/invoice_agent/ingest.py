import base64
import io
from pathlib import Path

import pymupdf
from PIL import Image, ImageOps


def load_image(path: str) -> Image.Image:
    # "with" closes the file when the block ends, even after an error.
    # DecompressionBombError: Pillow refuses pictures over ~179 million pixels
    # (to protect memory); it is not an OSError, so it is listed on its own.
    try:
        with Image.open(path) as raw:
            image = ImageOps.exif_transpose(raw).convert("RGBA")
    except (OSError, Image.DecompressionBombError) as error:
        raise ValueError(f"{path}: can't open the image") from error
    picture = Image.new("RGB", image.size, "white")
    picture.paste(image, mask=image)
    return picture

# 1. PDF -> list of pictures
def load_pages(path: str, max_pages: int = 4, dpi: int = 150) -> list[Image.Image]:
    if max_pages < 1:
        raise ValueError(f"{path}: max_pages must be at least 1, got {max_pages}")
    
    suffix = Path(path).suffix.lower()
    if suffix not in {".pdf", ".png", ".jpg", ".jpeg"}:
        raise ValueError(f"{path}: unsupported file type {suffix}")
    if suffix != ".pdf":
        return [load_image(path)]
    try:
        doc = pymupdf.open(path)
    except RuntimeError as error:
        raise ValueError(f"{path}: can't open the file") from error
    with doc:  # closes the PDF when the block ends, even after an error
        if doc.needs_pass:
            raise ValueError(f"{path}: the file is password-protected")
        if len(doc) < 1:
            raise ValueError(f"{path}: the document has no pages")
        images = []
        for i in range(min(len(doc), max_pages)):
            page = doc[i]
            pix = page.get_pixmap(dpi=dpi)
            images.append(Image.frombytes("RGB", (pix.width, pix.height), pix.samples))

    return images


def cap_size(image: Image.Image, max_side: int = 1600) -> Image.Image:
    longest = max(image.size)
    scale = max_side / longest
    if longest > max_side:
        new_height = round(image.height * scale)
        new_width = round(image.width * scale)
        return image.resize((new_width, new_height))
    return image


def to_data_url(image: Image.Image) -> str:
    buffer = io.BytesIO()                # a "file" that lives in memory
    image.save(buffer, format="PNG")     # step 1
    data = buffer.getvalue()             # the PNG as bytes
    text = base64.b64encode(data).decode("ascii")   # step 2
    return "data:image/png;base64," + text

