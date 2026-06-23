"""Core orchestration: format detection, the converter registry, and the
public :class:`DocumentStudio` facade."""
from __future__ import annotations

import os
from pathlib import Path
from typing import Optional, Union, Callable, Dict

PathLike = Union[str, os.PathLike]


class ConversionError(RuntimeError):
    """Raised when a conversion cannot be completed."""


# --------------------------------------------------------------------------- #
# extension -> logical source format
# --------------------------------------------------------------------------- #
EXT_FORMAT: Dict[str, str] = {
    ".md": "markdown", ".markdown": "markdown", ".txt": "text",
    ".pdf": "pdf", ".docx": "docx", ".doc": "docx",
    ".pptx": "pptx", ".ppt": "pptx",
    ".xlsx": "xlsx", ".xlsm": "xlsx", ".xls": "xlsx",
    ".epub": "epub", ".zip": "zip",
    ".csv": "csv", ".tsv": "tsv", ".json": "json",
    ".html": "html", ".htm": "html", ".tex": "latex",
    ".png": "image", ".jpg": "image", ".jpeg": "image",
    ".gif": "image", ".webp": "image", ".bmp": "image",
}

# logical target format -> default file extension
TARGET_EXT: Dict[str, str] = {
    "markdown": ".md", "html": ".html", "pdf": ".pdf", "docx": ".docx",
    "latex": ".tex", "epub": ".epub", "xlsx": ".xlsx", "text": ".txt",
}


def detect_format(path: PathLike) -> str:
    ext = Path(path).suffix.lower()
    if ext not in EXT_FORMAT:
        raise ConversionError(f"Unsupported input extension: {ext!r}")
    return EXT_FORMAT[ext]


class _Registry:
    """Holds the ingest (X->md) and export (md->X) callables so the set of
    supported formats is open for extension, exactly like markitdown plugins."""

    def __init__(self) -> None:
        self.ingesters: Dict[str, Callable] = {}
        self.exporters: Dict[str, Callable] = {}

    def ingester(self, *formats: str):
        def deco(fn):
            for f in formats:
                self.ingesters[f] = fn
            return fn
        return deco

    def exporter(self, *formats: str):
        def deco(fn):
            for f in formats:
                self.exporters[f] = fn
            return fn
        return deco


registry = _Registry()


class DocumentStudio:
    """Facade over the converter registry.

    Parameters
    ----------
    llm:
        Optional :class:`docstudio.llm.LLM` used for AI cleanup and, when a
        vision model is configured, for image / scanned-PDF recognition.
    use_markitdown:
        When True (default) and the ``markitdown`` package is installed, it is
        tried first for the reverse direction; our own converters are the
        fallback.  Set False to always use the built-in converters.
    """

    def __init__(self, llm=None, use_markitdown: bool = True) -> None:
        self.llm = llm
        self.use_markitdown = use_markitdown
        # import for side effects: registers the built-in converters
        from . import ingest, export  # noqa: F401

    # -- reverse: anything -> Markdown ------------------------------------- #
    def to_markdown(self, source: PathLike, fmt: Optional[str] = None,
                    **opts) -> str:
        fmt = fmt or detect_format(source)
        if fmt == "markdown":
            return Path(source).read_text(encoding="utf-8")

        if self.use_markitdown and fmt not in ("csv", "tsv", "json"):
            md = self._try_markitdown(source)
            if md is not None:
                return md

        fn = registry.ingesters.get(fmt)
        if fn is None:
            raise ConversionError(f"No ingester for format {fmt!r}")
        return fn(source, ds=self, **opts)

    # -- forward: Markdown -> anything ------------------------------------- #
    def convert(self, source: PathLike, to: str,
                out: Optional[PathLike] = None, **opts):
        """Convert *source* (any supported input) to target format *to*.

        Inputs that are not Markdown are first turned into Markdown, so e.g.
        ``convert("scan.pdf", to="docx")`` works (PDF -> md -> docx)."""
        src_fmt = opts.pop("fmt", None) or detect_format(source)
        markdown_text = (Path(source).read_text(encoding="utf-8")
                         if src_fmt == "markdown"
                         else self.to_markdown(source, fmt=src_fmt))

        exporter = registry.exporters.get(to)
        if exporter is None:
            raise ConversionError(f"No exporter for target {to!r}")

        if out is None:
            out = str(Path(source).with_suffix(TARGET_EXT.get(to, "." + to)))
        result = exporter(markdown_text, out=out, ds=self, **opts)
        return result if result is not None else out

    # -- helpers ----------------------------------------------------------- #
    @staticmethod
    def _try_markitdown(source: PathLike) -> Optional[str]:
        try:
            from markitdown import MarkItDown
        except Exception:
            return None
        try:
            return MarkItDown().convert(str(source)).text_content
        except Exception:
            return None

    @property
    def supported_inputs(self):
        return sorted(set(registry.ingesters) | {"markdown"})

    @property
    def supported_outputs(self):
        return sorted(registry.exporters)

    # -- AI assistant ----------------------------------------------------- #
    def assist(self, text, action=None, instruction=None):
        """Run an AI assistant operation (polish / translate / summarise / ...).

        See :data:`docstudio.assistant.ACTIONS` for the action keys, or pass a
        free-form ``instruction``. Requires ``DocumentStudio(llm=LLM(...))``.
        """
        from .assistant import assist
        return assist(self.llm, text, action=action, instruction=instruction)

    @staticmethod
    def assist_actions():
        """List the available AI assistant actions."""
        from .assistant import list_actions
        return list_actions()

    # -- toolbox ---------------------------------------------------------- #
    def generate_toc(self, md, title="目录"):
        """Insert a Markdown table of contents built from ##/### headings."""
        from .tools import generate_toc
        return generate_toc(md, title=title)

    def merge_pdfs(self, paths, out):
        """Merge several PDFs into one (requires pypdf)."""
        from .tools import merge_pdfs
        return merge_pdfs(paths, out)

    def extract_images(self, source, out_dir):
        """Extract embedded images from PDF/DOCX/PPTX/EPUB into ``out_dir``."""
        from .tools import extract_images
        return extract_images(source, out_dir)

    # -- template library ------------------------------------------------- #
    def template(self, name):
        """Return the Markdown body of a built-in template."""
        from .templates import get
        return get(name)

    def templates(self):
        """Return ``{slug: (title, description)}`` for built-in templates."""
        from .templates import info
        return info()
