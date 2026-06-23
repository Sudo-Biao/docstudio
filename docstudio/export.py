"""Forward exporters: Markdown -> X.

High-fidelity targets (pdf/docx/epub) use a backend strategy: prefer the engine
that gives the best output and is installed, else raise a clear message telling
the user which extra to install — the same philosophy markitdown uses for its
optional dependencies."""
from __future__ import annotations

import os
import re
import shutil
import subprocess
from pathlib import Path

from .core import registry, ConversionError
from .latex import md_to_latex

_CSS = """
body{font-family:-apple-system,'PingFang SC','Noto Sans SC',sans-serif;
 font-size:15px;line-height:1.75;color:#1a1d23;max-width:760px;margin:40px auto;padding:0 20px}
h1,h2,h3{line-height:1.3}
pre{background:#1f2430;color:#e6e6e6;padding:14px;border-radius:8px;overflow:auto}
code{font-family:Consolas,monospace}:not(pre)>code{background:#f0f1f4;padding:.12em .4em;border-radius:5px}
blockquote{border-left:3px solid #e15139;background:#fbeae6;padding:.6em 1em;border-radius:0 7px 7px 0;color:#555}
table{border-collapse:collapse;width:100%}th,td{border:1px solid #ddd;padding:8px 12px}th{background:#f5f5f5}
img{max-width:100%}a{color:#2c72d0}
"""

_KATEX = ('<link rel="stylesheet" '
          'href="https://cdn.jsdelivr.net/npm/katex@0.16.11/dist/katex.min.css">'
          '<script defer src="https://cdn.jsdelivr.net/npm/katex@0.16.11/dist/katex.min.js"></script>'
          '<script defer src="https://cdn.jsdelivr.net/npm/katex@0.16.11/dist/contrib/auto-render.min.js" '
          'onload="renderMathInElement(document.body)"></script>')


def _md_to_html_fragment(md: str) -> str:
    import markdown
    return markdown.markdown(
        md, extensions=["tables", "fenced_code", "toc", "sane_lists", "footnotes"])


def _full_html(md: str, title: str = "", math: bool = True) -> str:
    body = _md_to_html_fragment(md)
    head = f"<meta charset='utf-8'><title>{title}</title><style>{_CSS}</style>"
    if math:
        head += _KATEX
    return f"<!DOCTYPE html><html><head>{head}</head><body>{body}</body></html>"


@registry.exporter("text")
def to_text(md, out=None, ds=None, **_):
    plain = re.sub(r"[#>*_`~]|!\[[^\]]*\]\([^)]*\)", "", md)
    plain = re.sub(r"\[([^\]]+)\]\([^)]*\)", r"\1", plain)
    return _write(out, plain.strip(), text=True)


@registry.exporter("html")
def to_html(md, out=None, ds=None, title="", **_):
    return _write(out, _full_html(md, title), text=True)


@registry.exporter("latex")
def to_latex(md, out=None, ds=None, title="", backend="auto", **_):
    if backend in ("auto", "pandoc") and shutil.which("pandoc"):
        return _pandoc(md, out, "latex", extra=["-s"])
    return _write(out, md_to_latex(md, title=title), text=True)


@registry.exporter("xlsx")
def to_xlsx(md, out=None, ds=None, **_):
    try:
        import openpyxl
    except ImportError as e:
        raise ConversionError("xlsx export needs `pip install docstudio[office]` (openpyxl)") from e
    wb = openpyxl.Workbook()
    wb.remove(wb.active)
    tables = _extract_tables(md)
    if not tables:
        ws = wb.create_sheet("Sheet1")
        for line in (l for l in md.splitlines() if l.strip()):
            ws.append([c.strip() for c in re.split(r"\t|\s{2,}|,|，", re.sub(r"[#>*_`]", "", line))])
    else:
        seen = set()
        for k, (name, rows) in enumerate(tables, 1):
            nm = re.sub(r'[\\/?*\[\]:]', "", name or f"Sheet{k}")[:28] or f"Sheet{k}"
            base, j = nm, 1
            while nm in seen:
                j += 1; nm = base[:26] + "_" + str(j)
            seen.add(nm)
            ws = wb.create_sheet(nm)
            for r in rows:
                ws.append(r)
    wb.save(out)
    return out


@registry.exporter("pdf")
def to_pdf(md, out=None, ds=None, title="", backend="auto", **_):
    order = (["pandoc", "weasyprint", "playwright"] if backend == "auto" else [backend])
    errors = []
    for b in order:
        try:
            if b == "pandoc" and shutil.which("pandoc"):
                return _pandoc(md, out, "pdf", extra=["--pdf-engine=xelatex"])
            if b == "weasyprint":
                from weasyprint import HTML  # needs cairo/pango system libs
                HTML(string=_full_html(md, title, math=False)).write_pdf(out)
                return out
            if b == "playwright":
                return _pdf_playwright(md, out, title)
        except Exception as e:  # noqa: BLE001
            errors.append(f"{b}: {e}")
    raise ConversionError(
        "No working PDF backend. Install one of:\n"
        "  • pandoc + a TeX engine (best for math)  -> apt install pandoc texlive-xetex\n"
        "  • weasyprint                              -> pip install docstudio[pdf-weasy]\n"
        "  • playwright (headless Chrome, full KaTeX)-> pip install docstudio[pdf-chrome] && playwright install chromium\n"
        + (" | tried: " + "; ".join(errors) if errors else ""))


@registry.exporter("docx")
def to_docx(md, out=None, ds=None, **_):
    if shutil.which("pandoc"):
        return _pandoc(md, out, "docx")
    try:
        import docx  # python-docx, basic fallback (no rich tables/math)
    except ImportError as e:
        raise ConversionError(
            "docx export needs pandoc, or `pip install docstudio[office]` for a basic fallback") from e
    document = docx.Document()
    for line in md.splitlines():
        h = re.match(r"^(#{1,6})\s+(.+)", line)
        if h:
            document.add_heading(h.group(2), level=min(len(h.group(1)), 4))
        elif line.strip():
            document.add_paragraph(re.sub(r"[*`]", "", line))
    document.save(out)
    return out


@registry.exporter("epub")
def to_epub(md, out=None, ds=None, title="Document", **_):
    if shutil.which("pandoc"):
        return _pandoc(md, out, "epub", extra=["--metadata", f"title={title}"])
    try:
        from ebooklib import epub
    except ImportError as e:
        raise ConversionError("epub export needs pandoc, or `pip install docstudio[office]` (ebooklib)") from e
    book = epub.EpubBook()
    book.set_title(title)
    ch = epub.EpubHtml(title=title, file_name="ch1.xhtml")
    ch.content = "<html><body>" + _md_to_html_fragment(md) + "</body></html>"
    book.add_item(ch)
    book.spine = ["nav", ch]
    book.add_item(epub.EpubNcx()); book.add_item(epub.EpubNav())
    epub.write_epub(out, book)
    return out


# --------------------------------------------------------------------------- #
# backends / helpers
# --------------------------------------------------------------------------- #
def _pandoc(md, out, to, extra=None):
    cmd = ["pandoc", "-f", "markdown", "-t", to, "-o", str(out)] + (extra or [])
    subprocess.run(cmd, input=md.encode("utf-8"), check=True)
    return out


def _pdf_playwright(md, out, title):
    from playwright.sync_api import sync_playwright
    html = _full_html(md, title, math=True)
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page()
        page.set_content(html, wait_until="networkidle")
        page.pdf(path=str(out), format="A4",
                 margin={"top": "18mm", "bottom": "18mm", "left": "18mm", "right": "18mm"})
        browser.close()
    return out


def _extract_tables(md):
    lines, tables, i, last = md.split("\n"), [], 0, ""
    while i < len(lines):
        h = re.match(r"^#{1,6}\s+(.+)", lines[i])
        if h:
            last = h.group(1).strip()
        if (re.match(r"^\s*\|.*\|\s*$", lines[i]) and i + 1 < len(lines)
                and re.match(r"^\s*\|?[\s:|-]+\|?\s*$", lines[i + 1]) and "-" in lines[i + 1]):
            block, j = [], i
            while j < len(lines) and "|" in lines[j]:
                block.append(lines[j]); j += 1
            rows = [[c.replace(r"\|", "|").replace("<br>", "\n").strip()
                     for c in re.sub(r"^\s*\||\|\s*$", "", r).split("|")]
                    for k, r in enumerate(block) if k != 1]
            tables.append((last, rows)); last = ""; i = j; continue
        i += 1
    return tables


def _write(out, data, text=False):
    if out is None:
        return data
    Path(out).write_text(data, encoding="utf-8") if text else Path(out).write_bytes(data)
    return out
