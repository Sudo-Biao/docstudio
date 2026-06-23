"""Headless document utilities — the toolbox from the Document Studio web app.

These are pure / lightweight helpers that don't need a browser:

* :func:`generate_toc`   — build & insert a Markdown table of contents
* :func:`merge_pdfs`     — concatenate several PDFs into one (pypdf)
* :func:`extract_images` — pull embedded images out of PDF / DOCX / PPTX / EPUB
"""
from __future__ import annotations

import re
import zipfile
from pathlib import Path
from typing import List

_IMG_EXT = {"png", "jpg", "jpeg", "gif", "bmp", "svg", "webp", "emf", "wmf", "tiff"}


def generate_toc(md: str, title: str = "目录") -> str:
    """Return ``md`` with a Markdown table of contents inserted.

    The TOC is built from ``##`` and ``###`` headings (``###`` indented),
    placed right after the first ``#`` title, or prepended if there is none.
    Faithful port of the web app's *Table of contents* tool.
    """
    heads = re.findall(r"^(#{2,3})\s+(.+)$", md, flags=re.M)
    if not heads:
        return md
    toc = "## %s\n\n" % title
    for hashes, text in heads:
        indent = "  " if len(hashes) == 3 else ""
        toc += "%s- %s\n" % (indent, text.strip())
    m = re.search(r"^#\s+.+$", md, flags=re.M)
    if m:
        return md.replace(m.group(0), m.group(0) + "\n\n" + toc, 1)
    return toc + "\n" + md


def merge_pdfs(paths: List[str], out: str) -> str:
    """Merge ``paths`` (PDF files) into a single PDF written to ``out``.

    Requires ``pypdf`` (``pip install "docstudio[pdf]"``).
    """
    if not paths:
        raise ValueError("merge_pdfs: no input PDFs given")
    try:
        from pypdf import PdfReader, PdfWriter
    except ImportError as e:  # pragma: no cover
        raise RuntimeError('merge_pdfs needs pypdf: pip install "docstudio[pdf]"') from e
    writer = PdfWriter()
    for p in paths:
        reader = PdfReader(str(p))
        for page in reader.pages:
            writer.add_page(page)
    out = str(out)
    with open(out, "wb") as fh:
        writer.write(fh)
    return out


def extract_images(source: str, out_dir: str) -> List[str]:
    """Extract embedded images from ``source`` into ``out_dir``.

    Supports PDF (via PyMuPDF) and OOXML / EPUB containers (DOCX, PPTX, XLSX,
    EPUB) by reading their ``media`` parts. Returns the written file paths.
    """
    src = Path(source)
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    ext = src.suffix.lower().lstrip(".")
    written: List[str] = []

    if ext == "pdf":
        try:
            import fitz  # PyMuPDF
        except ImportError as e:  # pragma: no cover
            raise RuntimeError('PDF image extraction needs PyMuPDF: '
                               'pip install "docstudio[ocr]"') from e
        doc = fitz.open(str(src))
        seen = set()
        for pno in range(len(doc)):
            for img in doc.get_page_images(pno):
                xref = img[0]
                if xref in seen:
                    continue
                seen.add(xref)
                pix = fitz.Pixmap(doc, xref)
                if pix.n - pix.alpha >= 4:  # CMYK / other -> RGB
                    pix = fitz.Pixmap(fitz.csRGB, pix)
                fn = out / ("img_%03d.png" % xref)
                pix.save(str(fn))
                written.append(str(fn))
        doc.close()

    elif ext in ("docx", "pptx", "xlsx", "epub"):
        with zipfile.ZipFile(str(src)) as z:
            for name in z.namelist():
                low = name.lower()
                tail = low.rsplit(".", 1)[-1]
                if ("media" in low or "image" in low) and tail in _IMG_EXT:
                    target = out / Path(name).name
                    target.write_bytes(z.read(name))
                    written.append(str(target))
    else:
        raise ValueError("unsupported source for image extraction: .%s" % ext)

    return written
