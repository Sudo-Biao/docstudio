"""Markdown -> LaTeX (self-contained, no pandoc required).

A faithful port of the browser tool's tested `mdToLaTeX`: math (`$...$`,
`$$...$$`) and code are protected before escaping; Chinese documents use the
``ctexart`` class (compile with xelatex), otherwise ``article``."""
from __future__ import annotations

import re

_SPECIAL = {"&": r"\&", "%": r"\%", "#": r"\#", "_": r"\_",
            "{": r"\{", "}": r"\}", "$": r"\$",
            "~": r"\textasciitilde{}", "^": r"\textasciicircum{}"}


def _escape(text: str) -> str:
    text = text.replace("\\", "\x00")
    for ch, rep in _SPECIAL.items():
        text = text.replace(ch, rep)
    return text.replace("\x00", r"\textbackslash{}")


def _inline(text: str) -> str:
    # protect inline code first
    codes = []
    def _c(m):
        codes.append(m.group(1)); return f"\x01{len(codes)-1}\x01"
    text = re.sub(r"`([^`]+)`", _c, text)

    text = _escape(text)
    text = re.sub(r"\*\*(.+?)\*\*", r"\\textbf{\1}", text)
    text = re.sub(r"(?<!\*)\*(?!\*)(.+?)\*(?!\*)", r"\\textit{\1}", text)
    text = re.sub(r"\[(.+?)\]\((.+?)\)", r"\\href{\2}{\1}", text)

    for i, c in enumerate(codes):
        text = text.replace(f"\x01{i}\x01", r"\texttt{" + _escape(c) + "}")
    return text


def md_to_latex(md: str, title: str = "", chinese: bool | None = None) -> str:
    if chinese is None:
        chinese = bool(re.search(r"[\u4e00-\u9fff]", md))

    # protect math + fenced code with placeholders
    store = []
    def _stash(m):
        store.append(m.group(0)); return f"\x02{len(store)-1}\x02"
    md = re.sub(r"\$\$[\s\S]+?\$\$|\$(?:\\.|[^$\n])+?\$|```[\s\S]*?```",
                _stash, md)

    body, lines, i = [], md.split("\n"), 0
    while i < len(lines):
        line = lines[i]
        m = re.match(r"^(#{1,6})\s+(.+)", line)
        if m:
            depth = len(m.group(1))
            cmd = ["section", "section", "subsection", "subsubsection",
                   "paragraph", "subparagraph", "subparagraph"][depth]
            body.append(f"\\{cmd}{{{_inline(m.group(2))}}}")
            i += 1; continue
        # table
        if re.match(r"^\s*\|.*\|\s*$", line) and i + 1 < len(lines) \
                and re.match(r"^\s*\|?[\s:|-]+\|?\s*$", lines[i + 1]) and "-" in lines[i + 1]:
            block = []
            while i < len(lines) and "|" in lines[i]:
                block.append(lines[i]); i += 1
            body.append(_table(block)); continue
        # unordered / ordered list
        if re.match(r"^\s*[-*]\s+", line) or re.match(r"^\s*\d+\.\s+", line):
            ordered = bool(re.match(r"^\s*\d+\.", line))
            env = "enumerate" if ordered else "itemize"
            items = []
            while i < len(lines) and (re.match(r"^\s*[-*]\s+", lines[i])
                                      or re.match(r"^\s*\d+\.\s+", lines[i])):
                items.append(re.sub(r"^\s*(?:[-*]|\d+\.)\s+", "", lines[i]))
                i += 1
            body.append(f"\\begin{{{env}}}")
            body += [f"  \\item {_inline(it)}" for it in items]
            body.append(f"\\end{{{env}}}")
            continue
        # blockquote
        if line.startswith(">"):
            quote = []
            while i < len(lines) and lines[i].startswith(">"):
                quote.append(lines[i][1:].strip()); i += 1
            body.append("\\begin{quote}\n" + _inline(" ".join(quote)) + "\n\\end{quote}")
            continue
        if line.strip() == "":
            body.append(""); i += 1; continue
        body.append(_inline(line)); i += 1

    text = "\n".join(body)
    # restore math / code
    def _restore(m):
        s = store[int(m.group(1))]
        if s.startswith("```"):
            inner = s.strip("`")
            inner = re.sub(r"^[a-zA-Z0-9]*\n", "", inner)
            return "\\begin{verbatim}\n" + inner + "\n\\end{verbatim}"
        return s
    text = re.sub(r"\x02(\d+)\x02", _restore, text)

    cls = "ctexart" if chinese else "article"
    pkgs = ["\\usepackage{amsmath,amssymb}", "\\usepackage{hyperref}",
            "\\usepackage{graphicx}", "\\usepackage{booktabs}"]
    head = (f"\\documentclass[12pt]{{{cls}}}\n" + "\n".join(pkgs) +
            (f"\n\\title{{{_inline(title)}}}\n\\date{{}}" if title else ""))
    doc = "\\begin{document}\n" + ("\\maketitle\n" if title else "") + text + "\n\\end{document}\n"
    return head + "\n" + doc


def _table(block):
    rows = [r for k, r in enumerate(block) if k != 1]
    cells = [[c.replace(r"\|", "|").strip()
              for c in re.sub(r"^\s*\||\|\s*$", "", r).split("|")] for r in rows]
    ncol = max(len(r) for r in cells)
    spec = "l" * ncol
    out = ["\\begin{tabular}{" + spec + "}", "\\toprule"]
    for k, r in enumerate(cells):
        r = r + [""] * (ncol - len(r))
        out.append(" & ".join(_inline(c) for c in r) + " \\\\")
        if k == 0:
            out.append("\\midrule")
    out += ["\\bottomrule", "\\end{tabular}"]
    return "\n".join(out)
