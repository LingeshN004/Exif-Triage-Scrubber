from io import BytesIO
from PIL import Image
from core.exif_tools import detect_magic, inspect_image, scrub_image, sha256_bytes
from core.ocr_tools import extract_iocs


def _make_png_bytes() -> bytes:
    im = Image.new("RGB", (64, 64), color=(12, 34, 56))
    buf = BytesIO()
    im.save(buf, format="PNG")
    return buf.getvalue()


def test_png_hash_and_scrub():
    raw = _make_png_bytes()
    assert detect_magic(raw) == "png"
    info = inspect_image(raw)
    assert info["sha256"] == sha256_bytes(raw)
    clean, mime = scrub_image(raw)
    assert mime == "image/png"
    assert len(clean) > 0


def test_extract_iocs_filters_image_files_and_defangs():
    sample = "See cfbb2c.png and visit _gemini.google.com/app/abc123, pay test@okaxis, call +91 9876543210."
    iocs = extract_iocs(sample)
    assert iocs["urls_defanged"] == ["hxxps://gemini.google.com/app/abc123"]
    assert iocs["upi_ids"] == ["test@okaxis"]
    assert iocs["phones"] == ["9876543210"]
