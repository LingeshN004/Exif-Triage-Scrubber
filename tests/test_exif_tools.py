from io import BytesIO
from PIL import Image
import pytest

from core.exif_tools import detect_magic, inspect_image, scrub_image, sha256_bytes
from core.ocr_tools import extract_iocs


def _make_png_bytes() -> bytes:
    im = Image.new("RGB", (64, 64), color=(12, 34, 56))
    buf = BytesIO()
    im.save(buf, format="PNG")
    return buf.getvalue()


def _make_palette_png_with_transparency() -> bytes:
    im = Image.new("P", (32, 32), color=0)
    palette = [255, 0, 0, 0, 255, 0] + [0] * (256 * 3 - 6)
    im.putpalette(palette)
    im.putpixel((0, 0), 0)  # red
    im.putpixel((1, 0), 1)  # green
    buf = BytesIO()
    im.save(buf, format="PNG", transparency=1)
    return buf.getvalue()


def _make_rotated_jpeg_bytes() -> bytes:
    im = Image.new("RGB", (80, 40), color=(20, 120, 220))
    exif = im.getexif()
    exif[274] = 6  # Orientation: 90 CW (swaps 80x40 -> 40x80 after transpose)
    buf = BytesIO()
    im.save(buf, format="JPEG", exif=exif.tobytes())
    return buf.getvalue()


def test_png_hash_and_scrub():
    raw = _make_png_bytes()
    assert detect_magic(raw) == "png"
    info = inspect_image(raw)
    assert info["sha256"] == sha256_bytes(raw)
    clean, mime = scrub_image(raw)
    assert mime == "image/png"
    assert len(clean) > 0


def test_palette_png_preserves_colors_and_transparency():
    raw = _make_palette_png_with_transparency()
    clean, mime = scrub_image(raw)
    assert mime == "image/png"
    with Image.open(BytesIO(clean)) as out:
        assert out.mode == "RGBA"
        assert out.getpixel((0, 0))[:3] == (255, 0, 0)
        assert out.getpixel((1, 0))[3] == 0


def test_jpeg_scrub_and_exif_orientation_transpose():
    raw = _make_rotated_jpeg_bytes()
    assert detect_magic(raw) == "jpeg"
    clean, mime = scrub_image(raw)
    assert mime == "image/jpeg"
    with Image.open(BytesIO(clean)) as out:
        assert out.size == (40, 80)
        assert not out.getexif()


def test_corrupt_jpeg_raises_value_error():
    corrupt = b"\xff\xd8\xff\xe0" + b"corrupt-payload-bytes"
    with pytest.raises(ValueError):
        inspect_image(corrupt)
    with pytest.raises(ValueError):
        scrub_image(corrupt)


def test_decompression_bomb_blocked(monkeypatch):
    monkeypatch.setattr("core.exif_tools.Image.MAX_IMAGE_PIXELS", 100)
    im = Image.new("RGB", (20, 20), color=(10, 20, 30))
    buf = BytesIO()
    im.save(buf, format="PNG")
    raw = buf.getvalue()
    with pytest.raises(ValueError, match="pixel limit"):
        inspect_image(raw)
    with pytest.raises(ValueError, match="pixel limit"):
        scrub_image(raw)


def test_extract_iocs_filters_image_files_and_defangs():
    sample = (
        "Order ID 123456789012345, see cfbb2c.png and visit "
        "_gemini.google.com/app/abc123, pay test@okaxis, call +91 9876543210."
    )
    iocs = extract_iocs(sample)
    assert iocs["urls_defanged"] == ["hxxps://gemini.google.com/app/abc123"]
    assert iocs["upi_ids"] == ["test@okaxis"]
    assert iocs["phones"] == ["9876543210"]
