import hashlib
from io import BytesIO
from typing import Any
import piexif
from PIL import ExifTags, Image


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def detect_magic(data: bytes) -> str:
    if data.startswith(b"\xff\xd8\xff"):
        return "jpeg"
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return "png"
    if data.startswith(b"%PDF-"):
        return "pdf"
    return "unknown"


def _rational_to_float(val: Any) -> float:
    if isinstance(val, tuple) and len(val) == 2 and val[1]:
        return float(val[0]) / float(val[1])
    return float(val)


def _gps_to_decimal(gps: dict[str, Any]) -> tuple[float, float] | None:
    try:
        lat_raw = gps["GPSLatitude"]
        lat_ref = gps["GPSLatitudeRef"]
        lon_raw = gps["GPSLongitude"]
        lon_ref = gps["GPSLongitudeRef"]

        lat = (
            _rational_to_float(lat_raw[0])
            + _rational_to_float(lat_raw[1]) / 60.0
            + _rational_to_float(lat_raw[2]) / 3600.0
        )
        lon = (
            _rational_to_float(lon_raw[0])
            + _rational_to_float(lon_raw[1]) / 60.0
            + _rational_to_float(lon_raw[2]) / 3600.0
        )
        if str(lat_ref).upper() in ("S", "B'S'"):
            lat = -lat
        if str(lon_ref).upper() in ("W", "B'W'"):
            lon = -lon
        return round(lat, 6), round(lon, 6)
    except Exception:
        return None


def inspect_image(data: bytes) -> dict[str, Any]:
    magic = detect_magic(data)
    info: dict[str, Any] = {
        "sha256": sha256_bytes(data),
        "size_bytes": len(data),
        "magic": magic,
        "format": None,
        "size": None,
        "exif": {},
        "gps": None,
        "map_url": None,
    }
    if magic not in ("jpeg", "png"):
        return info

    with Image.open(BytesIO(data)) as im:
        info["format"] = im.format
        info["size"] = {"width": im.width, "height": im.height}
        raw_exif = im.getexif()
        tags = {ExifTags.TAGS.get(k, str(k)): v for k, v in raw_exif.items()}

        gps_ifd = raw_exif.get_ifd(ExifTags.IFD.GPSInfo) if hasattr(raw_exif, "get_ifd") else {}
        gps_named = {ExifTags.GPSTAGS.get(k, str(k)): v for k, v in gps_ifd.items()}

        safe_exif = {
            k: (v.decode("utf-8", "replace") if isinstance(v, bytes) else str(v))
            for k, v in tags.items()
            if k != "GPSInfo"
        }
        info["exif"] = safe_exif

        coords = _gps_to_decimal(gps_named)
        if coords:
            lat, lon = coords
            info["gps"] = {"lat": lat, "lon": lon}
            info["map_url"] = f"https://www.openstreetmap.org/?mlat={lat}&mlon={lon}#map=16/{lat}/{lon}"

    return info


def scrub_image(data: bytes) -> tuple[bytes, str]:
    magic = detect_magic(data)
    if magic == "jpeg":
        try:
            clean = piexif.remove(data)
            return clean, "image/jpeg"
        except Exception:
            pass
        with Image.open(BytesIO(data)) as im:
            out = BytesIO()
            im.convert("RGB").save(out, format="JPEG", quality=92)
            return out.getvalue(), "image/jpeg"

    if magic == "png":
        with Image.open(BytesIO(data)) as im:
            clean_im = Image.new(im.mode, im.size)
            clean_im.putdata(list(im.getdata()))
            out = BytesIO()
            clean_im.save(out, format="PNG")
            return out.getvalue(), "image/png"

    raise ValueError("Unsupported format for scrubbing; use JPEG or PNG.")
