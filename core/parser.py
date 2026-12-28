"""
parser.py - Universal resume text extractor supporting PDF (including scanned),
DOCX, DOC, RTF, ODT, PPTX, HTML, Markdown, TXT, CSV/TSV, JSON, XML, and images
(PNG/JPG/JPEG/WEBP/BMP/TIFF) via offline neural OCR (RapidOCR).
"""

import csv
import io
import json
import re
import shutil
import subprocess
import tempfile
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

SUPPORTED_EXTENSIONS = [
    "pdf", "docx", "doc", "rtf", "odt", "pptx",
    "txt", "text", "md", "markdown",
    "html", "htm",
    "csv", "tsv", "json", "xml",
    "png", "jpg", "jpeg", "webp", "bmp", "tif", "tiff",
]

IMAGE_EXTENSIONS = {".png", ".jpg", ".jpeg", ".webp", ".bmp", ".tif", ".tiff"}

_OCR_ENGINE = None
_OCR_INIT_FAILED = False


def get_supported_extensions() -> List[str]:
    """Return list of supported file extensions without leading dots."""
    return list(SUPPORTED_EXTENSIONS)


def is_ocr_available() -> bool:
    """Return True if rapidocr_onnxruntime is importable."""
    try:
        import rapidocr_onnxruntime  # noqa: F401
        return True
    except Exception:
        return False


def _get_ocr_engine():
    """Lazy-load offline RapidOCR engine once."""
    global _OCR_ENGINE, _OCR_INIT_FAILED
    if _OCR_ENGINE is not None:
        return _OCR_ENGINE
    if _OCR_INIT_FAILED:
        return None
    try:
        from rapidocr_onnxruntime import RapidOCR
        _OCR_ENGINE = RapidOCR()
        return _OCR_ENGINE
    except Exception as exc:
        _OCR_INIT_FAILED = True
        print(f"[parser] RapidOCR unavailable: {exc}")
        return None


def parse_resume(uploaded_file) -> str:
    """Backwards-compatible helper returning extracted plain text only."""
    return parse_resume_detailed(uploaded_file).get("text", "")


def parse_resume_detailed(source: Any, filename: Optional[str] = None) -> Dict[str, Any]:
    """
    Extract text and structural/ATS metadata from an uploaded file, path, or raw bytes.

    Returns dict with keys:
      text, filename, file_type, page_count, used_ocr,
      has_tables, has_images, has_header_footer_text, has_multi_column,
      warnings, error
    """
    name, data = _read_input(source, filename)
    ext = Path(name).suffix.lower()

    meta: Dict[str, Any] = {
        "text": "",
        "filename": name,
        "file_type": ext.lstrip(".") or "unknown",
        "size_bytes": len(data),
        "page_count": 1,
        "used_ocr": False,
        "has_tables": False,
        "has_images": False,
        "has_header_footer_text": False,
        "has_multi_column": False,
        "warnings": [],
        "error": "",
    }

    if not data:
        meta["error"] = "The uploaded file is empty."
        return meta

    try:
        if ext == ".pdf":
            _parse_pdf(data, meta)
        elif ext == ".docx":
            _parse_docx(data, meta)
        elif ext == ".doc":
            _parse_doc(data, meta)
        elif ext == ".rtf":
            _parse_rtf(data, meta)
        elif ext == ".odt":
            _parse_odt(data, meta)
        elif ext == ".pptx":
            _parse_pptx(data, meta)
        elif ext in {".html", ".htm"}:
            _parse_html(data, meta)
        elif ext in {".md", ".markdown"}:
            _parse_markdown(data, meta)
        elif ext in {".txt", ".text"}:
            meta["text"] = _decode_bytes(data)
        elif ext in {".csv", ".tsv"}:
            _parse_delimited(data, meta, delimiter="\t" if ext == ".tsv" else ",")
        elif ext == ".json":
            _parse_json(data, meta)
        elif ext == ".xml":
            _parse_xml(data, meta)
        elif ext in IMAGE_EXTENSIONS:
            _parse_image(data, meta)
        else:
            # Best-effort fallback for unknown plain-text extensions
            decoded = _decode_bytes(data)
            printable_ratio = (
                sum(ch.isprintable() or ch in "\n\r\t" for ch in decoded[:2000])
                / max(1, len(decoded[:2000]))
            )
            if printable_ratio > 0.90 and len(decoded.strip()) >= 20:
                meta["text"] = decoded
                meta["warnings"].append(
                    f"Unrecognized file extension '{ext or '(none)'}' — read as plain text."
                )
            else:
                supported = ", ".join(f".{e}" for e in SUPPORTED_EXTENSIONS[:12])
                meta["error"] = (
                    f"Unsupported binary file format '{ext or '(none)'}'. "
                    f"Try {supported}, or image formats (.png, .jpg, .webp)."
                )
    except Exception as exc:
        meta["error"] = f"Failed to parse {name}: {exc}"

    meta["text"] = _clean_text(meta["text"])
    return meta


# Input reading

def _read_input(source: Any, filename: Optional[str]) -> Tuple[str, bytes]:
    if isinstance(source, (str, Path)):
        p = Path(source)
        return filename or p.name, p.read_bytes()
    if isinstance(source, (bytes, bytearray)):
        return filename or "resume.txt", bytes(source)
    # Streamlit UploadedFile or file-like object
    name = filename or getattr(source, "name", "resume.txt")
    if hasattr(source, "seek"):
        try:
            source.seek(0)
        except Exception:
            pass
    data = source.read()
    if isinstance(data, str):
        data = data.encode("utf-8")
    return name, bytes(data)


# PDF

def _parse_pdf(data: bytes, meta: Dict[str, Any]) -> None:
    text_parts: List[str] = []
    parsed_with_fitz = False

    # 1. Primary: PyMuPDF (fast + layout + image detection + OCR rendering)
    try:
        import pymupdf as fitz

        doc = fitz.open(stream=data, filetype="pdf")
        meta["page_count"] = len(doc)
        parsed_with_fitz = True
        total_images = 0
        multi_col_pages = 0

        for page in doc:
            page_images = page.get_images(full=False)
            total_images += len(page_images)

            # Extract text in reading order
            blocks = page.get_text("blocks")
            # blocks: (x0, y0, x1, y1, text, block_no, block_type)
            text_blocks = [b for b in blocks if len(b) >= 7 and b[6] == 0 and b[4].strip()]
            if _looks_multi_column(text_blocks, page.rect.width):
                multi_col_pages += 1

            # Group text blocks sensibly (column-aware if clearly 2 columns)
            if _looks_multi_column(text_blocks, page.rect.width):
                mid = page.rect.width / 2
                left = sorted([b for b in text_blocks if (b[0] + b[2]) / 2 < mid], key=lambda b: (round(b[1], 1), b[0]))
                right = sorted([b for b in text_blocks if (b[0] + b[2]) / 2 >= mid], key=lambda b: (round(b[1], 1), b[0]))
                page_text = "\n".join(b[4].strip() for b in left + right)
            else:
                sorted_blocks = sorted(text_blocks, key=lambda b: (round(b[1], 1), b[0]))
                page_text = "\n".join(b[4].strip() for b in sorted_blocks)

            if page_text.strip():
                text_parts.append(page_text)

        meta["has_images"] = total_images > 0
        meta["has_multi_column"] = multi_col_pages > 0

        # Check raw table-like structures using pdfplumber if available (light check)
        joined = "\n\n".join(text_parts)

        # If PDF looks scanned (little/no selectable text), run offline OCR
        if len(joined.strip()) < 80 and len(doc) > 0:
            ocr_text = _ocr_pdf_pages(doc, meta)
            if ocr_text.strip():
                text_parts = [ocr_text]
                meta["used_ocr"] = True
                meta["warnings"].append(
                    "This PDF appears to be scanned/image-based. Text was extracted using offline OCR. "
                    "Many ATS systems CANNOT read scanned PDFs — export a text-based PDF instead!"
                )
            else:
                meta["warnings"].append(
                    "Very little selectable text found in PDF, and OCR could not extract more text."
                )

        doc.close()
    except ImportError:
        pass
    except Exception as exc:
        meta["warnings"].append(f"PyMuPDF fallback triggered: {exc}")

    # 2. Secondary fallback: pdfplumber
    if not text_parts:
        try:
            import pdfplumber

            with pdfplumber.open(io.BytesIO(data)) as pdf:
                meta["page_count"] = max(meta["page_count"], len(pdf.pages))
                for page in pdf.pages:
                    t = page.extract_text()
                    if t:
                        text_parts.append(t)
                    if page.extract_tables():
                        meta["has_tables"] = True
        except Exception:
            pass

    # 3. Tertiary fallback: PyPDF2
    if not text_parts:
        try:
            import PyPDF2

            reader = PyPDF2.PdfReader(io.BytesIO(data))
            meta["page_count"] = max(meta["page_count"], len(reader.pages))
            for page in reader.pages:
                t = page.extract_text()
                if t:
                    text_parts.append(t)
        except Exception:
            pass

    # Quick table check via pdfplumber if PyMuPDF succeeded and file isn't huge
    if parsed_with_fitz and not meta["has_tables"] and len(data) < 5_000_000:
        try:
            import pdfplumber

            with pdfplumber.open(io.BytesIO(data)) as pdf:
                for page in pdf.pages[:3]:
                    tables = page.extract_tables()
                    if tables and any(len(tbl) >= 2 and len(tbl[0]) >= 2 for tbl in tables if tbl):
                        meta["has_tables"] = True
                        break
        except Exception:
            pass

    meta["text"] = "\n\n".join(text_parts)


def _looks_multi_column(text_blocks: List[Any], page_width: float) -> bool:
    if len(text_blocks) < 6 or page_width <= 0:
        return False
    mid = page_width * 0.5
    left_blocks = [b for b in text_blocks if b[2] < mid + page_width * 0.05]
    right_blocks = [b for b in text_blocks if b[0] > mid - page_width * 0.05]
    if len(left_blocks) < 2 or len(right_blocks) < 2:
        return False
    # Check vertical overlap between left and right blocks
    overlaps = 0
    for lb in left_blocks:
        for rb in right_blocks:
            if min(lb[3], rb[3]) - max(lb[1], rb[1]) > 8:
                overlaps += 1
                break
    return overlaps >= 2


def _ocr_pdf_pages(doc: Any, meta: Dict[str, Any], max_pages: int = 5) -> str:
    engine = _get_ocr_engine()
    if engine is None:
        meta["warnings"].append("Offline OCR engine is not available to read this scanned PDF.")
        return ""
    texts: List[str] = []
    pages_to_scan = min(len(doc), max_pages)
    if len(doc) > max_pages:
        meta["warnings"].append(f"OCR scanned the first {max_pages} of {len(doc)} pages.")
    for idx in range(pages_to_scan):
        pix = doc[idx].get_pixmap(dpi=180)
        img_bytes = pix.tobytes("png")
        page_text = _run_ocr_on_bytes(engine, img_bytes)
        if page_text:
            texts.append(page_text)
    return "\n\n".join(texts)


# Images (OCR)

def _parse_image(data: bytes, meta: Dict[str, Any]) -> None:
    meta["has_images"] = True
    try:
        from PIL import Image

        with Image.open(io.BytesIO(data)) as img:
            w, h = img.size
            if w < 500 or h < 500:
                meta["warnings"].append(
                    f"Low image resolution ({w}×{h}px). Higher resolution images give better OCR accuracy."
                )
            # Convert to RGB PNG bytes for consistent OCR input
            buf = io.BytesIO()
            img.convert("RGB").save(buf, format="PNG")
            img_bytes = buf.getvalue()
    except Exception:
        img_bytes = data

    engine = _get_ocr_engine()
    if engine is None:
        meta["error"] = (
            "Offline OCR engine (rapidocr-onnxruntime) is not installed. "
            "Upload a PDF, DOCX, or TXT file instead."
        )
        return

    text = _run_ocr_on_bytes(engine, img_bytes)
    meta["used_ocr"] = True
    meta["text"] = text
    meta["warnings"].append(
        "Image resume parsed using offline OCR. Most ATS systems reject image resumes — "
        "use a text-based PDF or DOCX when applying!"
    )
    if not text.strip():
        meta["error"] = "OCR could not detect readable text in this image."


def _run_ocr_on_bytes(engine: Any, img_bytes: bytes) -> str:
    result, _ = engine(img_bytes)
    if not result:
        return ""
    # Sort lines top-to-bottom, left-to-right based on bounding box
    items = []
    for entry in result:
        box, text, _conf = entry[0], entry[1], entry[2]
        y_center = sum(pt[1] for pt in box) / 4.0
        x_left = min(pt[0] for pt in box)
        items.append((y_center, x_left, text))
    items.sort(key=lambda t: (round(t[0] / 14), t[1]))
    lines: List[str] = []
    current_row: List[Tuple[float, str]] = []
    last_y: Optional[float] = None
    for y, x, txt in items:
        if last_y is None or abs(y - last_y) <= 14:
            current_row.append((x, txt))
            last_y = y if last_y is None else (last_y + y) / 2
        else:
            current_row.sort(key=lambda t: t[0])
            lines.append("  ".join(t[1] for t in current_row))
            current_row = [(x, txt)]
            last_y = y
    if current_row:
        current_row.sort(key=lambda t: t[0])
        lines.append("  ".join(t[1] for t in current_row))
    return "\n".join(lines)


# DOCX

def _parse_docx(data: bytes, meta: Dict[str, Any]) -> None:
    from docx import Document

    doc = Document(io.BytesIO(data))
    parts: List[str] = []

    # Check headers & footers (ATS often skips them!)
    hf_parts: List[str] = []
    for section in doc.sections:
        for container in (section.header, section.footer):
            if container is None:
                continue
            for p in container.paragraphs:
                if p.text.strip():
                    hf_parts.append(p.text.strip())
    if hf_parts:
        meta["has_header_footer_text"] = True
        parts.extend(hf_parts)

    # Paragraphs
    for para in doc.paragraphs:
        if para.text.strip():
            parts.append(para.text.strip())

    # Tables
    if doc.tables:
        meta["has_tables"] = True
        for table in doc.tables:
            for row in table.rows:
                seen = set()
                row_texts = []
                for cell in row.cells:
                    t = cell.text.strip()
                    if t and t not in seen:
                        seen.add(t)
                        row_texts.append(t)
                if row_texts:
                    parts.append(" | ".join(row_texts))

    # Inspect embedded images & textboxes inside zip XML
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as zf:
            names = zf.namelist()
            if any(n.startswith("word/media/") for n in names):
                meta["has_images"] = True
            # Extract text inside Word drawing text boxes (w:txbxContent)
            if "word/document.xml" in names:
                xml_bytes = zf.read("word/document.xml")
                if b"txbxContent" in xml_bytes:
                    root = ET.fromstring(xml_bytes)
                    ns = {"w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main"}
                    tb_texts = []
                    for txbx in root.findall(".//w:txbxContent", ns):
                        for p in txbx.findall(".//w:p", ns):
                            line = "".join(t.text or "" for t in p.findall(".//w:t", ns)).strip()
                            if line:
                                tb_texts.append(line)
                    if tb_texts:
                        parts.extend(tb_texts)
                        meta["warnings"].append(
                            "Text boxes detected inside this DOCX. Many ATS parsers ignore text boxes — use plain paragraphs."
                        )
    except Exception:
        pass

    # Rough page estimate based on word count
    word_count = len(" ".join(parts).split())
    meta["page_count"] = max(1, (word_count + 499) // 500)
    meta["text"] = "\n".join(parts)


# Legacy DOC

def _parse_doc(data: bytes, meta: Dict[str, Any]) -> None:
    # Try LibreOffice headless conversion if available
    soffice = shutil.which("soffice") or shutil.which("libreoffice")
    if soffice:
        try:
            with tempfile.TemporaryDirectory() as td:
                in_path = Path(td) / "resume.doc"
                in_path.write_bytes(data)
                subprocess.run(
                    [soffice, "--headless", "--convert-to", "txt:Text", str(in_path), "--outdir", td],
                    check=True,
                    capture_output=True,
                    timeout=30,
                )
                out_path = Path(td) / "resume.txt"
                if out_path.exists():
                    meta["text"] = out_path.read_text(encoding="utf-8", errors="ignore")
                    meta["warnings"].append(
                        "Legacy .doc file converted via LibreOffice. For best ATS compatibility, submit .docx or .pdf."
                    )
                    return
        except Exception:
            pass

    # Pure-Python heuristic fallback: extract printable UTF-16LE / ASCII runs
    ascii_runs = re.findall(rb"[ -~\r\n\t]{12,}", data)
    utf16_runs = re.findall(rb"(?:[ -~]\x00){12,}", data)
    chunks: List[str] = []
    for run in utf16_runs:
        chunks.append(run.decode("utf-16-le", errors="ignore"))
    if len(" ".join(chunks)) < 150:
        for run in ascii_runs:
            s = run.decode("ascii", errors="ignore")
            if not any(junk in s for junk in ("Microsoft Word", "Times New Roman", "Calibri", "Normal.dot")):
                chunks.append(s)

    meta["text"] = "\n".join(chunks)
    meta["warnings"].append(
        "Legacy .doc (Word 97–2003) format detected and read with a best-effort fallback. "
        "Re-save as .docx or text-based .pdf for accurate parsing and better ATS compatibility!"
    )


# RTF

def _parse_rtf(data: bytes, meta: Dict[str, Any]) -> None:
    raw = _decode_bytes(data)
    try:
        from striprtf.striprtf import rtf_to_text
        meta["text"] = rtf_to_text(raw)
    except ImportError:
        # Simple fallback regex stripper
        txt = re.sub(r"\\[a-zA-Z]+-?\d* ?", " ", raw)
        txt = txt.replace("{", "").replace("}", "")
        meta["text"] = txt
        meta["warnings"].append("Install 'striprtf' for cleaner RTF parsing.")


# ODT

def _parse_odt(data: bytes, meta: Dict[str, Any]) -> None:
    with zipfile.ZipFile(io.BytesIO(data)) as zf:
        xml_bytes = zf.read("content.xml")
    root = ET.fromstring(xml_bytes)
    lines: List[str] = []
    for elem in root.iter():
        tag = elem.tag.split("}")[-1]
        if tag in {"p", "h", "list-item"}:
            txt = "".join(elem.itertext()).strip()
            if txt:
                lines.append(txt)
        elif tag == "table":
            meta["has_tables"] = True
    meta["text"] = "\n".join(lines)


# PPTX

def _parse_pptx(data: bytes, meta: Dict[str, Any]) -> None:
    from pptx import Presentation

    prs = Presentation(io.BytesIO(data))
    meta["page_count"] = len(prs.slides)
    lines: List[str] = []
    for idx, slide in enumerate(prs.slides, 1):
        slide_lines: List[str] = []
        for shape in slide.shapes:
            if shape.has_text_frame:
                for p in shape.text_frame.paragraphs:
                    if p.text.strip():
                        slide_lines.append(p.text.strip())
            if shape.has_table:
                meta["has_tables"] = True
                for row in shape.table.rows:
                    row_txt = " | ".join(c.text.strip() for c in row.cells if c.text.strip())
                    if row_txt:
                        slide_lines.append(row_txt)
            if shape.shape_type == 13:  # PICTURE
                meta["has_images"] = True
        if slide_lines:
            lines.extend(slide_lines)
        if slide.has_notes_slide and slide.notes_slide.notes_text_frame:
            nt = slide.notes_slide.notes_text_frame.text.strip()
            if nt:
                lines.append(nt)
    meta["text"] = "\n".join(lines)
    meta["warnings"].append(
        "PowerPoint (.pptx) resume detected. Export to a clean, single-column PDF or DOCX before applying online."
    )


# HTML

def _parse_html(data: bytes, meta: Dict[str, Any]) -> None:
    html = _decode_bytes(data)
    try:
        from bs4 import BeautifulSoup

        soup = BeautifulSoup(html, "html.parser")
        for tag in soup(["script", "style", "noscript"]):
            tag.decompose()
        if soup.find("table"):
            meta["has_tables"] = True
        if soup.find("img"):
            meta["has_images"] = True
        meta["text"] = soup.get_text(separator="\n")
    except ImportError:
        cleaned = re.sub(r"(?is)<(script|style).*?>.*?</\1>", "", html)
        cleaned = re.sub(r"<br\s*/?>|</p>|</div>|</li>|</h[1-6]>", "\n", cleaned, flags=re.IGNORECASE)
        cleaned = re.sub(r"<[^>]+>", " ", cleaned)
        meta["text"] = cleaned


# Markdown

def _parse_markdown(data: bytes, meta: Dict[str, Any]) -> None:
    text = _decode_bytes(data)
    # Strip image tags and unwrap links [label](url) -> label (url)
    text = re.sub(r"!\[[^\]]*\]\([^)]*\)", "", text)
    text = re.sub(r"\[([^\]]+)\]\(([^)]+)\)", r"\1 (\2)", text)
    # Strip heading hashes, bold/italic markers, backticks
    text = re.sub(r"^#{1,6}\s*", "", text, flags=re.MULTILINE)
    text = re.sub(r"[*_`]{1,3}", "", text)
    meta["text"] = text


# CSV / TSV / JSON / XML

def _parse_delimited(data: bytes, meta: Dict[str, Any], delimiter: str = ",") -> None:
    text = _decode_bytes(data)
    reader = csv.reader(io.StringIO(text), delimiter=delimiter)
    lines = [" — ".join(cell.strip() for cell in row if cell.strip()) for row in reader]
    meta["has_tables"] = True
    meta["text"] = "\n".join(line for line in lines if line)


def _parse_json(data: bytes, meta: Dict[str, Any]) -> None:
    obj = json.loads(_decode_bytes(data))
    lines: List[str] = []

    def _walk(node: Any, prefix: str = "") -> None:
        if isinstance(node, dict):
            for k, v in node.items():
                label = str(k).replace("_", " ").strip()
                if isinstance(v, (dict, list)):
                    lines.append(f"\n{label}")
                    _walk(v, label)
                elif v not in (None, ""):
                    lines.append(f"{label}: {v}")
        elif isinstance(node, list):
            for item in node:
                if isinstance(item, (dict, list)):
                    _walk(item, prefix)
                elif item not in (None, ""):
                    lines.append(f"- {item}")
        elif node not in (None, ""):
            lines.append(str(node))

    _walk(obj)
    meta["text"] = "\n".join(lines)


def _parse_xml(data: bytes, meta: Dict[str, Any]) -> None:
    root = ET.fromstring(_decode_bytes(data))
    lines = [t.strip() for t in root.itertext() if t and t.strip()]
    meta["text"] = "\n".join(lines)


# Text helpers

def _decode_bytes(data: bytes) -> str:
    for enc in ("utf-8-sig", "utf-8", "utf-16", "cp1252", "latin-1"):
        try:
            return data.decode(enc)
        except UnicodeDecodeError:
            continue
    return data.decode("utf-8", errors="ignore")


def _clean_text(text: str) -> str:
    if not text:
        return ""
    text = text.replace("\x00", "")
    text = re.sub(r"\r\n|\r", "\n", text)
    # Remove invisible zero-width chars except normal spaces/newlines
    text = re.sub(r"[\u200b\u200c\u200d\ufeff]", "", text)
    text = re.sub(r"[ \t]{2,}", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()
