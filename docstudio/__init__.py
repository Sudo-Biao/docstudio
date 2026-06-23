"""DocumentStudio — bidirectional document conversion library.

Reverse  (X -> Markdown):  PDF, Word, PPT, Excel, EPUB, HTML, CSV/TSV, JSON,
                           ZIP, images (OCR / VLM).  Optionally backed by
                           Microsoft `markitdown` when installed.
Forward  (Markdown -> X):  HTML, PDF, Word(.docx), LaTeX, EPUB, Excel(.xlsx),
                           plain text.  High-fidelity export is the part
                           markitdown does NOT do.
AI assistant            :  polish, translate, summarise, expand, continue,
                           grammar, formalise, titles, outline, fix-LaTeX,
                           free-form instructions.
Toolbox                 :  table of contents, merge PDFs, extract images.
Templates               :  academic, techdoc, minutes, readme, weekly, blog.

Quick start
-----------
    from docstudio import DocumentStudio
    ds = DocumentStudio()

    md = ds.to_markdown("report.pdf")                    # anything -> Markdown
    ds.convert("paper.md", to="pdf", out="paper.pdf")    # Markdown -> anything

    ds.generate_toc(md)                                  # toolbox
    ds.merge_pdfs(["a.pdf", "b.pdf"], "all.pdf")
    body = ds.template("academic")                       # template library

    from docstudio.llm import LLM                         # AI assistant
    ds = DocumentStudio(llm=LLM(base_url="...", api_key="...", model="..."))
    ds.assist(md, action="polish")
    ds.assist(md, instruction="把所有表格改成要点列表")
"""
from .core import DocumentStudio, ConversionError, registry

__all__ = ["DocumentStudio", "ConversionError", "registry"]
__version__ = "0.2.0"
