import streamlit as st
from core.exif_tools import inspect_image, scrub_image, sha256_bytes
from core.ocr_tools import extract_iocs, run_ocr

st.set_page_config(page_title="EXIF Triage & Scrubber", layout="centered")
st.title("EXIF Metadata Viewer & Scrubber")
st.caption("Local-only triage for JPEG/PNG files. No external APIs or uploads leave this machine.")

uploaded = st.file_uploader("Upload JPEG or PNG", type=["jpg", "jpeg", "png"])
enable_ocr = st.checkbox("Run local OCR + IOC extraction (requires Tesseract)")

if uploaded:
    raw = uploaded.getvalue()
    report = inspect_image(raw)

    st.subheader("Integrity & File Summary")
    st.json(
        {
            "filename": uploaded.name,
            "sha256_original": report["sha256"],
            "magic": report["magic"],
            "size": report["size"],
            "gps": report["gps"],
        }
    )

    if report["map_url"]:
        st.markdown(f"[Open GPS Reference Map]({report['map_url']})")

    st.subheader("EXIF Tags")
    st.json(report["exif"] or {"info": "No EXIF tags found"})

    if enable_ocr:
        st.subheader("OCR & IOC Leads")
        text, err = run_ocr(raw)
        if err:
            st.warning(err)
        else:
            st.text_area("Extracted Text", text, height=140)
            st.json(extract_iocs(text))

    st.subheader("Sanitize")
    try:
        clean_bytes, mime = scrub_image(raw)
        ext = "jpg" if mime == "image/jpeg" else "png"
        st.download_button(
            label="Scrub & Download Clean Copy",
            data=clean_bytes,
            file_name=f"scrubbed_{uploaded.name.rsplit('.', 1)[0]}.{ext}",
            mime=mime,
        )
        st.caption(f"Clean SHA-256: `{sha256_bytes(clean_bytes)}`")
    except ValueError as exc:
        st.info(str(exc))
