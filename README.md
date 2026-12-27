# Exif-Triage-Scrubber

Local-only DFIR image triage utility built with Streamlit, Pillow, piexif, and Tesseract/pytesseract. Uploaded bytes stay in memory (`BytesIO`) with no external API calls or temporary files written to disk.

## Architecture
- `app.py`: Streamlit UI orchestrating uploads, integrity summaries, EXIF/GPS display, optional OCR, and scrubbed downloads.
- `core/exif_tools.py`: Magic-byte detection, SHA-256 hashing, EXIF/GPS inspection, and JPEG/PNG metadata scrubbing.
- `core/ocr_tools.py`: In-memory preprocessing, local OCR execution via `pytesseract`, and IOC extraction/defanging.
- `tests/test_exif_tools.py`: `pytest` checks covering PNG hashing/scrubbing and IOC filtering/defanging.
- `.streamlit/config.toml`: Local Streamlit UI configuration.

## Setup & Run
1. Install the OS-level `tesseract` binary separately (outside Python).
2. Create and activate a virtual environment, then install dependencies:
   ```bash
   python -m venv .venv
   source .venv/bin/activate
   pip install -r requirements.txt
## Screenshots
<img width="588" height="897" alt="Screenshot 2026-12-28 001213" src="https://github.com/user-attachments/assets/ff8c3141-6c85-442c-95b9-1c7e378fda0b" />
<img width="757" height="907" alt="Screenshot 2026-12-27 235252" src="https://github.com/user-attachments/assets/1634eab8-74ed-46a2-9340-2da7638851c7" />
