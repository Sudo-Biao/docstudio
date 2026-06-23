"""Reverse converters: X -> Markdown.

Pure-python paths (csv/tsv/json/html) have no heavy deps.  Office / PDF / EPUB
paths import their library lazily and raise a friendly message if missing, so a
minimal install still works for the common cases (mirrors markitdown's optional
extras)."""
from __future__ import annotations

import csv as _csv
import io
import json
import zipfile
from pathlib import Path

from .core import registry, ConversionError, detect_format

# --------------------------------------------------------------------------- #
# small helpers shared by several converters
# --------------------------------------------------------------------------- #
def _rows_to_md(rows):
    rows = [r for r in rows if any(str(c).strip() for c in r)]
    if not rows:
        return ""
    cols = max(len(r) for r in rows)

    def cell(x):
        return str("" if x is None else x).replace("|", r"\|").replace("\n", "<br>").strip()

    def pad(r):
        r = list(r) + [""] * (cols - len(r))
        return [cell(c) for c in r]

    head = pad(rows[0])
    out = "| " + " | ".join(head) + " |\n|" + "|".join(" --- " for _ in head) + "|\n"
    for r in rows[1:]:
        out += "| " + " | ".join(pad(r)) + " |\n"
    return out


def _read_text(source):
    return Path(source).read_text(encoding="utf-8-sig")


@registry.ingester("csv")
def csv_to_md(source, ds=None, **_):
    return _rows_to_md(list(_csv.reader(io.StringIO(_read_text(source)))))


@registry.ingester("tsv")
def tsv_to_md(source, ds=None, **_):
    return _rows_to_md(list(_csv.reader(io.StringIO(_read_text(source)), delimiter="\t")))


@registry.ingester("json")
def json_to_md(source, ds=None, **_):
    raw = _read_text(source)
    try:
        data = json.loads(raw)
    except Exception:
        return "```json\n" + raw.strip() + "\n```"
    if (isinstance(data, list) and data
            and all(isinstance(x, dict) for x in data)):
        cols = list(dict.fromkeys(k for o in data for k in o))
        rows = [cols] + [[(json.dumps(o[c], ensure_ascii=False)
                           if isinstance(o.get(c), (dict, list))
                           else o.get(c, "")) for c in cols] for o in data]
        return _rows_to_md(rows)
    return "```json\n" + json.dumps(data, ensure_ascii=False, indent=2) + "\n```"


@registry.ingester("html")
def html_to_md(source, ds=None, html=None, **_):
    from markdownify import markdownify as _md
    text = html if html is not None else _read_text(source)
    return _md(text, heading_style="ATX", bullets="-").strip()


@registry.ingester("docx")
def docx_to_md(source, ds=None, **_):
    try:
        import mammoth
    except ImportError as e:  # pragma: no cover
        raise ConversionError("docx support needs `pip install docstudio[office]` (mammoth)") from e
    with open(source, "rb") as fh:
        html = mammoth.convert_to_html(fh).value
    return html_to_md(None, html=html)


@registry.ingester("pptx")
def pptx_to_md(source, ds=None, **_):
    try:
        from pptx import Presentation
    except ImportError as e:  # pragma: no cover
        raise ConversionError("pptx support needs `pip install docstudio[office]` (python-pptx)") from e
    prs = Presentation(str(source))
    out = []
    for i, slide in enumerate(prs.slides, 1):
        out.append(f"## Slide {i}\n")
        for shape in slide.shapes:
            if shape.has_text_frame:
                for para in shape.text_frame.paragraphs:
                    t = "".join(run.text for run in para.runs).strip()
                    if t:
                        out.append(f"- {t}")
        out.append("")
    return "\n".join(out).strip()


@registry.ingester("xlsx")
def xlsx_to_md(source, ds=None, **_):
    try:
        import openpyxl
    except ImportError as e:  # pragma: no cover
        raise ConversionError("xlsx support needs `pip install docstudio[office]` (openpyxl)") from e
    wb = openpyxl.load_workbook(str(source), read_only=True, data_only=True)
    parts = []
    for ws in wb.worksheets:
        rows = [[("" if c is None else c) for c in row]
                for row in ws.iter_rows(values_only=True)]
        if rows:
            parts.append(f"## {ws.title}\n\n" + _rows_to_md(rows))
    return "\n\n".join(parts).strip()


@registry.ingester("epub")
def epub_to_md(source, ds=None, **_):
    try:
        from ebooklib import epub, ITEM_DOCUMENT
    except ImportError as e:  # pragma: no cover
        raise ConversionError("epub support needs `pip install docstudio[office]` (ebooklib)") from e
    book = epub.read_epub(str(source))
    parts = []
    for item in book.get_items_of_type(ITEM_DOCUMENT):
        parts.append(html_to_md(None, html=item.get_content().decode("utf-8", "ignore")))
    return "\n\n".join(p for p in parts if p.strip()).strip()


@registry.ingester("pdf")
def pdf_to_md(source, ds=None, vlm_if_scanned=True, **_):
    try:
        from pdfminer.high_level import extract_text
    except ImportError as e:  # pragma: no cover
        raise ConversionError("pdf support needs `pip install docstudio[pdf]` (pdfminer.six)") from e
    text = (extract_text(str(source)) or "").strip()
    # crude scanned detection; fall back to the VLM/OCR path when available
    if len(text) < 40 and vlm_if_scanned and ds is not None and getattr(ds, "llm", None):
        return _pdf_vlm(source, ds)
    return _collapse(text)


def _pdf_vlm(source, ds):
    try:
        import fitz  # PyMuPDF
    except ImportError as e:  # pragma: no cover
        raise ConversionError("scanned-PDF VLM path needs `pip install docstudio[ocr]` (PyMuPDF)") from e
    doc = fitz.open(str(source))
    out = []
    for page in doc:
        pix = page.get_pixmap(dpi=180)
        out.append(ds.llm.vlm_extract(pix.tobytes("png"), mode="text"))
    return "\n\n".join(out).strip()


@registry.ingester("image")
def image_to_md(source, ds=None, mode="text", **_):
    if ds is not None and getattr(ds, "llm", None) and ds.llm.has_vision:
        return ds.llm.vlm_extract(Path(source).read_bytes(), mode=mode)
    try:
        import pytesseract
        from PIL import Image
    except ImportError as e:  # pragma: no cover
        raise ConversionError(
            "image OCR needs a vision model (configure llm) or "
            "`pip install docstudio[ocr]` (pytesseract+Pillow)") from e
    return pytesseract.image_to_string(Image.open(source), lang="chi_sim+eng").strip()


@registry.ingester("zip")
def zip_to_md(source, ds=None, **_):
    out, n = [], 0
    with zipfile.ZipFile(source) as zf:
        for name in sorted(zf.namelist()):
            if name.endswith("/") or "__MACOSX" in name:
                continue
            try:
                fmt = detect_format(name)
            except ConversionError:
                continue
            tmp = Path("/tmp") / Path(name).name
            tmp.write_bytes(zf.read(name))
            try:
                part = ds.to_markdown(tmp, fmt=fmt) if ds else ""
            except Exception as e:  # noqa: BLE001
                part = f"_(failed: {e})_"
            finally:
                tmp.unlink(missing_ok=True)
            if part.strip():
                n += 1
                out.append(f"## {name}\n\n{part.strip()}\n\n---")
    return (f"# Archive ({n} files)\n\n" + "\n\n".join(out)).strip() if n else "(no convertible files)"


def _collapse(text):
    import re
    return re.sub(r"\n{3,}", "\n\n", text).strip()
