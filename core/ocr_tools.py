from io import BytesIO
import re
from PIL import Image, ImageOps
import pytesseract

URL_RE = re.compile(r"(?:https?://)?[a-z0-9.-]+\.[a-z]{2,}(?:/[^\s<>\"']*)?", re.I)
UPI_RE = re.compile(r"\b[a-z0-9._-]+@[a-z]{2,}\b", re.I)
PHONE_RE = re.compile(
    r"(?<!\d)(?:\+?\d{1,3}[\s.-]?)?(?:\(?\d{3}\)?[\s.-]?)\d{3}[\s.-]?\d{4}(?!\d)"
)
IMAGE_EXTS = (".png", ".jpg", ".jpeg", ".webp", ".gif", ".bmp", ".tiff")


def _defang_url(u: str) -> str:
    u = u.strip().lstrip("_>\"'(").rstrip(".,);]}>\"'")
    lower = u.lower()
    if lower.startswith("https://"):
        return "hxxps://" + u[8:]
    if lower.startswith("http://"):
        return "hxxp://" + u[7:]
    return "hxxps://" + u


def run_ocr(data: bytes) -> tuple[str, str | None]:
    try:
        with Image.open(BytesIO(data)) as im:
            gray = ImageOps.grayscale(im)
            if max(gray.size) < 1200:
                gray = gray.resize((gray.width * 2, gray.height * 2))
            text = pytesseract.image_to_string(gray).strip()
            return text, None
    except Exception as exc:
        return "", f"OCR unavailable/failed: {exc}"


def extract_iocs(text: str) -> dict[str, list[str]]:
    raw_urls = URL_RE.findall(text)
    filtered_urls = []
    for u in raw_urls:
        cleaned = u.strip().lstrip("_>\"'(").rstrip(".,);]}>\"'").lower()
        path_only = cleaned.split("?", 1)[0].split("#", 1)[0]
        if not cleaned.startswith(("http://", "https://")) and path_only.endswith(IMAGE_EXTS):
            continue
        filtered_urls.append(_defang_url(u))

    urls = sorted(set(filtered_urls))
    upis = sorted({u.lower() for u in UPI_RE.findall(text) if not u.lower().endswith((".com", ".in", ".org", ".net"))})
    phones = sorted({
        re.sub(r"\D", "", p)[-10:]
        for p in PHONE_RE.findall(text)
        if len(re.sub(r"\D", "", p)) in (10, 11, 12, 13)
    })
    return {"urls_defanged": urls, "upi_ids": upis, "phones": phones}

