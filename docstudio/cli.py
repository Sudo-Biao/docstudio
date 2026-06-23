"""Command-line interface.

    docstudio report.pdf                       # -> report.md   (X -> Markdown)
    docstudio report.pdf -o out.md
    cat report.pdf | docstudio                 # stdin -> stdout (Markdown)
    docstudio paper.md --to pdf -o paper.pdf   # Markdown -> anything
    docstudio scan.pdf --to docx               # PDF -> md -> docx
    docstudio --list-formats

    docstudio paper.md --toc -o paper.md       # insert a table of contents
    docstudio notes.md --assist polish -o clean.md           # AI assistant
    docstudio notes.md --instruction "翻译成英文" -o en.md
    docstudio --merge a.pdf b.pdf -o all.pdf   # merge PDFs
    docstudio report.pdf --extract-images ./imgs
    docstudio --template academic              # print a built-in template
    docstudio --list-templates
"""
from __future__ import annotations

import argparse
import sys
import tempfile
from pathlib import Path

from .core import DocumentStudio, ConversionError


def main(argv=None) -> int:
    p = argparse.ArgumentParser(prog="docstudio",
                                description="Bidirectional document conversion (Markdown-centric).")
    p.add_argument("input", nargs="?", help="input file (omit to read from stdin)")
    p.add_argument("-o", "--output", help="output file (default: stdout for md, alongside input otherwise)")
    p.add_argument("--to", help="target format: html, pdf, docx, latex, epub, xlsx, text (default: markdown)")
    p.add_argument("--no-markitdown", action="store_true", help="never delegate reverse conversion to markitdown")
    p.add_argument("--vlm-model", help="vision model id for image / scanned-PDF recognition")
    p.add_argument("--model", help="text model id for the AI assistant (required for --assist)")
    p.add_argument("--base-url", default="",
                   help="OpenAI-compatible endpoint, e.g. https://api.openai.com (required for AI ops)")
    p.add_argument("--api-key", default="")
    p.add_argument("--list-formats", action="store_true")
    # toolbox / assistant / templates
    p.add_argument("--assist", metavar="ACTION",
                   help="AI action: polish, to_en, to_zh, summary, expand, condense, "
                        "continue, grammar, formal, titles, outline, fix_latex")
    p.add_argument("--instruction", help="free-form AI instruction (with or without --assist)")
    p.add_argument("--toc", action="store_true", help="insert a Markdown table of contents")
    p.add_argument("--merge", nargs="+", metavar="PDF", help="merge the given PDFs into -o output")
    p.add_argument("--extract-images", metavar="DIR", help="extract embedded images into DIR")
    p.add_argument("--template", metavar="NAME", help="print a built-in template and exit")
    p.add_argument("--list-templates", action="store_true")
    args = p.parse_args(argv)

    llm = None
    if args.vlm_model or args.model or args.assist or args.instruction:
        if (args.assist or args.instruction) and not args.model:
            p.error("AI operations need --model (e.g. --model gpt-4o-mini)")
        if not args.base_url:
            p.error("AI operations need --base-url (your OpenAI-compatible endpoint)")
        from .llm import LLM
        llm = LLM(base_url=args.base_url, api_key=args.api_key,
                  model=args.model or "", vlm_model=args.vlm_model)
    ds = DocumentStudio(llm=llm, use_markitdown=not args.no_markitdown)

    if args.list_formats:
        print("inputs :", ", ".join(ds.supported_inputs))
        print("outputs:", ", ".join(ds.supported_outputs))
        return 0

    if args.list_templates:
        for slug, (title, desc) in ds.templates().items():
            print("%-10s %s — %s" % (slug, title, desc))
        return 0

    if args.template:
        sys.stdout.write(ds.template(args.template) + "\n")
        return 0

    if args.merge:
        out = args.output or "merged.pdf"
        ds.merge_pdfs(args.merge, out)
        print(out, file=sys.stderr)
        return 0

    # resolve input (file or stdin)
    if args.input:
        src = args.input
    else:
        data = sys.stdin.buffer.read()
        tmp = tempfile.NamedTemporaryFile(suffix=".bin", delete=False)
        tmp.write(data); tmp.close(); src = tmp.name

    try:
        if args.extract_images:
            for f in ds.extract_images(src, args.extract_images):
                print(f)
            return 0

        # text operations (toc / AI assistant) -> Markdown, optionally then convert
        if args.toc or args.assist or args.instruction:
            ext = Path(src).suffix.lower().lstrip(".")
            md = (Path(src).read_text(encoding="utf-8")
                  if ext in ("md", "markdown", "txt") else ds.to_markdown(src))
            if args.toc:
                md = ds.generate_toc(md)
            if args.assist or args.instruction:
                md = ds.assist(md, action=args.assist, instruction=args.instruction)
            if args.to and args.to != "markdown":
                tf = tempfile.NamedTemporaryFile(suffix=".md", delete=False,
                                                 mode="w", encoding="utf-8")
                tf.write(md); tf.close()
                out = args.output or "out." + args.to
                ds.convert(tf.name, to=args.to, out=out)
                print(out, file=sys.stderr)
            elif args.output:
                Path(args.output).write_text(md, encoding="utf-8")
                print(args.output, file=sys.stderr)
            else:
                sys.stdout.write(md + "\n")
            return 0

        if args.to and args.to != "markdown":
            out = args.output or str(Path(src).with_suffix("." + args.to))
            ds.convert(src, to=args.to, out=out)
            print(out, file=sys.stderr)
        else:
            md = ds.to_markdown(src)
            if args.output:
                Path(args.output).write_text(md, encoding="utf-8")
                print(args.output, file=sys.stderr)
            else:
                sys.stdout.write(md + "\n")
    except (ConversionError, ValueError, RuntimeError, KeyError) as e:
        print("error:", e, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
