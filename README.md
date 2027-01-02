# Resume Checker

A local resume checker I built for students and freshers. Upload a resume (and optionally paste a job description) to catch formatting issues, missing sections, weak bullets, typos, and missing skills. Everything runs offline on your laptop or phone, so your resume never gets uploaded anywhere.

## Download

Grab the latest builds from the [Releases](../../releases) page:

- **Windows:** `ResumeChecker.exe` (`v1.0.0`, ~258 MB). Double-click to run — no Python or setup needed. It opens a small console window and launches the app in your browser on `http://127.0.0.1:8501`. Close the console window when you are done.
- **Android:** `ResumeChecker-v1.1.0.apk` (`v1.1.0`, ~54 MB, Android 7.0+). Runs completely offline with bundled ML Kit OCR for scanned PDFs and camera photos, native PDF/DOCX/ODT/PPTX parsing, and share-sheet exports.

## What it checks

- **File formats:** PDF (including scanned PDFs), DOCX, DOC, RTF, ODT, PPTX, TXT, MD, HTML, CSV/TSV, JSON, XML, and images (PNG, JPG, WEBP, BMP, TIFF) using offline OCR (`rapidocr-onnxruntime` on Windows, bundled ML Kit on Android).
- **ATS & layout:** scanned/image-only PDFs, multi-column layouts, tables, Word text boxes, contact info stuck in headers/footers, special Unicode symbols.
- **Content & student checks:** student/fresher mode (values projects, internships, CGPA, and 1-page length) or experienced mode, weak/passive bullet openers, missing numbers/metrics, first-person pronouns, clichés, common spelling mistakes, informal email addresses, mixed date formats, and keyword stuffing.
- **Job description matching:** compares your resume against a pasted or uploaded job description. Desktop uses a quantized `all-MiniLM-L6-v2` ONNX model (~23 MB, no PyTorch required) with a TF-IDF cosine fallback; Android uses local TF-IDF + bigram cosine matching.
- **Bullet rewrites & exports:** flags weak bullets with template suggestions, shows a ranked list of fixes, and lets you export the report as TXT, HTML, or JSON.
- **Optional Ollama support (desktop):** if Ollama is already running locally on port `11434`, the sidebar detects it and lets you ask a local model for extra feedback.

## Running desktop from source

Requires Python 3.10+.

```bash
git clone https://github.com/pahntom115813/resume-checker.git
cd resume-checker

python -m venv .venv
# Windows: .venv\Scripts\activate
# macOS / Linux: source .venv/bin/activate

pip install -r requirements.txt
python scripts/download_model.py   # downloads the ~23 MB ONNX model into models/
python launcher.py
```

On Windows you can also just double-click `run.bat`.

## Building the Windows EXE

Run `build_exe.bat` on Windows. It generates `assets/icon.ico`, downloads the ONNX model if missing, and runs PyInstaller to produce `dist/ResumeChecker.exe`.

The EXE is around 258 MB because it bundles Python, Streamlit, PyMuPDF, RapidOCR, ONNX Runtime, and the MiniLM model together.

## Building the Android APK

The Android app lives in `android/` (Kotlin + Gradle 8.9, `minSdk 24`, `targetSdk 34`). With JDK 17 and Android SDK 34 installed:

```bash
cd android
gradle assembleRelease
```

The built APK is written to `android/app/build/outputs/apk/release/app-release.apk`.

## Tests

```bash
pytest -v
```

## Notes

- Nothing is sent over the network during analysis (`gatherUsageStats` is disabled in `.streamlit/config.toml`).
- Legacy `.doc` files use LibreOffice on desktop if installed, otherwise a basic text fallback. Saving as `.pdf` or `.docx` gives more accurate results.
- Skill lists live in `data/tech_skills.txt`, `data/soft_skills.txt`, and `data/action_verbs.txt` if you want to add your own domain terms.

## License

MIT — see [LICENSE](LICENSE).
