import hashlib
from io import BytesIO
from PIL import ExifTags, Image, ImageOps, UnidentifiedImageError

Image.MAX_IMAGE_PIXELS = 50_000_000


def detect_magic(raw: bytes) -> str:
    if raw.startswith(b"\x89PNG\r\n\x1a\n"):
        return "png"
    if raw.startswith(b"\xff\xd8\xff"):
        return "jpeg"
    return "unknown"


def sha256_bytes(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def _extract_exif_dict(im: Image.Image) -> dict:
    exif = im.getexif()
    if not exif:
        return {}
    tags = {ExifTags.TAGS.get(k, str(k)): v for k, v in exif.items()}
    return {k: str(v) for k, v in tags.items() if k != "GPSInfo"}


def _rational_to_float(val) -> float:
    if isinstance(val, tuple) and len(val) == 2:
        num, den = val
        return float(num) / float(den) if den else 0.0
    if hasattr(val, "numerator") and hasattr(val, "denominator"):
        return float(val.numerator) / float(val.denominator) if val.denominator else 0.0
    return float(val)


def _gps_to_decimal(gps_ifd: dict) -> tuple[float, float] | None:
    lat = gps_ifd.get(2)
    lat_ref = gps_ifd.get(1)
    lon = gps_ifd.get(4)
    lon_ref = gps_ifd.get(3)
    if not (lat and lat_ref and lon and lon_ref):
        return None
    try:
        lat_deg = (
            _rational_to_float(lat[0])
            + _rational_to_float(lat[1]) / 60.0
            + _rational_to_float(lat[2]) / 3600.0
        )
        lon_deg = (
            _rational_to_float(lon[0])
            + _rational_to_float(lon[1]) / 60.0
            + _rational_to_float(lon[2]) / 3600.0
        )
        if str(lat_ref).upper() == "S":
            lat_deg = -lat_deg
        if str(lon_ref).upper() == "W":
            lon_deg = -lon_deg
        return round(lat_deg, 6), round(lon_deg, 6)
    except Exception:
        return None


def inspect_image(raw: bytes) -> dict:
    magic = detect_magic(raw)
    digest = sha256_bytes(raw)
    try:
        with Image.open(BytesIO(raw)) as im:
            im.load()
            size = im.size
            exif = _extract_exif_dict(im)
            gps = None
            map_url = None
            try:
                gps_ifd = im.getexif().get_ifd(ExifTags.IFD.GPSInfo)
                if gps_ifd:
                    gps = {
                        ExifTags.GPSTAGS.get(k, str(k)): str(v)
                        for k, v in gps_ifd.items()
                    }
                    coords = _gps_to_decimal(gps_ifd)
                    if coords:
                        lat_deg, lon_deg = coords
                        map_url = f"https://www.openstreetmap.org/?mlat={lat_deg}&mlon={lon_deg}#map=16/{lat_deg}/{lon_deg}"
            except Exception:
                gps = None
                map_url = None
    except Image.DecompressionBombError as exc:
        raise ValueError(
            f"Image exceeds safe pixel limit ({Image.MAX_IMAGE_PIXELS:,} px)."
        ) from exc
    except (UnidentifiedImageError, OSError) as exc:
        raise ValueError("Corrupt or unreadable image file.") from exc

    return {
        "sha256": digest,
        "magic": magic,
        "size": size,
        "gps": gps,
        "map_url": map_url,
        "exif": exif,
    }


def scrub_image(raw: bytes) -> tuple[bytes, str]:
    try:
        with Image.open(BytesIO(raw)) as im:
            im.load()
            fmt = (im.format or "").upper()
            icc_profile = im.info.get("icc_profile")

            im = ImageOps.exif_transpose(im)

            if im.mode in ("P", "LA"):
                im = im.convert("RGBA")

            clean_im = im.copy()

            out = BytesIO()
            if fmt == "JPEG":
                if clean_im.mode in ("RGBA", "LA", "P"):
                    clean_im = clean_im.convert("RGB")
                save_kwargs = {"format": "JPEG", "quality": 95}
                if icc_profile:
                    save_kwargs["icc_profile"] = icc_profile
                clean_im.save(out, **save_kwargs)
                return out.getvalue(), "image/jpeg"
            if fmt == "PNG":
                save_kwargs = {"format": "PNG"}
                if icc_profile:
                    save_kwargs["icc_profile"] = icc_profile
                clean_im.save(out, **save_kwargs)
                return out.getvalue(), "image/png"
            raise ValueError(f"Unsupported format: {fmt or 'unknown'}")
    except Image.DecompressionBombError as exc:
        raise ValueError(
            f"Image exceeds safe pixel limit ({Image.MAX_IMAGE_PIXELS:,} px)."
        ) from exc
    except (UnidentifiedImageError, OSError) as exc:
        raise ValueError("Cannot scrub corrupt or unreadable image file.") from exc
