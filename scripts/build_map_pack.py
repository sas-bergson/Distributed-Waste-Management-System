#!/usr/bin/env python3
"""Build MAP-documentation-pack.pdf from the MAP doc pages.

One command (PDF, the default):

    python3 scripts/build_map_pack.py

To write every format in one run:

    python3 scripts/build_map_pack.py --format all

That writes MAP-documentation-pack.pdf, .html, .epub and .docx.

The script reads the Markdown pages listed in PAGES, converts the two MkDocs
extensions that pandoc cannot print (admonition boxes and Mermaid diagrams),
then writes the PDF with pandoc and headless Chrome. No LaTeX is needed.

Options:
    --format KIND   pdf (default), html, epub, docx or all
    --out PATH      write the PDF here (default MAP-documentation-pack.pdf)
    --keep          keep the temporary build folder and print its path
    --html-only     stop after the HTML, do not print a PDF

The doc sources are not changed. Only the copy in the temporary folder is
rewritten, so `mkdocs build --strict` still sees the original pages.
"""

from __future__ import annotations

import argparse
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
DOCS = REPO / "docs"

# Pages in pack order. Add or remove a line to change the pack.
PAGES = [
    "map/index.md",
    "map/reference/viewport.md",
    "map/reference/road-legend.md",
    "map/reference/cluster.md",
    "map/reference/mvt-tiles.md",
    "map/reference/stale-render.md",
    "map/testing.md",
]

TITLE = "MAP documentation pack"
SUBTITLE = "Features 21 to 29, Distributed Waste Management System"
AUTHOR = "Asiru Abdullahi Yakubu (ICTU20261113)"

# MkDocs admonition line: !!! note "Title"   or   !!! warning
ADMONITION = re.compile(r'^!!!\s+([A-Za-z]+)(?:\s+"([^"]*)")?\s*$')

# Edge of a Mermaid flowchart, with an optional |"label"| after it.
EDGE = re.compile(r'\s+(?:-\.->|==>|-->|---|--x|--o|\.->)\s*(?:\|([^|]*)\|)?\s*')

# Node with a shape and a text label: Bin["text"], DB[(text)], X{text}
NODE = re.compile(
    r'^\s*([A-Za-z_]\w*)\s*(?:\[\(|\(\[|\[\[|\[|\{|\(|>)(.*?)(?:\)\]|\]\)|\]\]|\]|\}|\))\s*$'
)

SKIP_LINE = re.compile(r'^\s*(%%|subgraph|end\b|classDef|class\s|style\s|click\s|linkStyle)')
LABELS = {
    "note": "Note",
    "info": "Note",
    "tip": "Tip",
    "hint": "Tip",
    "important": "Important",
    "warning": "Warning",
    "caution": "Caution",
    "danger": "Danger",
    "error": "Error",
    "attention": "Warning",
    "example": "Example",
}


def clean(text: str) -> str:
    """Turn Mermaid/HTML markup inside a label into plain words."""
    text = text.strip().strip('"').strip("'")
    text = re.sub(r"<br\s*/?>", " ", text, flags=re.I)
    text = re.sub(r"<[^>]+>", "", text)
    text = text.replace("&amp;", "&").replace("&lt;", "<").replace("&gt;", ">")
    text = text.replace("\\n", " ")
    return re.sub(r"\s+", " ", text).strip()


def node_label(token: str, known: dict[str, str]) -> str:
    """Get the readable label of one node token, e.g. Bin["Smart bin"]."""
    match = NODE.match(token)
    if match:
        return clean(match.group(2)) or match.group(1)
    name = token.strip()
    return known.get(name, name)


def mermaid_to_bullets(block: str) -> str:
    """Turn a flowchart into arrow bullets, e.g. 'Bin -> Broker [publish]'."""
    known: dict[str, str] = {}
    bullets: list[str] = []

    # First pass: learn the label of every node, also the ones used before
    # their definition.
    for line in block.splitlines():
        for token in re.split(EDGE, line):
            if token and not SKIP_LINE.match(token):
                match = NODE.match(token)
                if match:
                    known[match.group(1)] = clean(match.group(2)) or match.group(1)

    for line in block.splitlines():
        if not line.strip() or SKIP_LINE.match(line):
            continue
        parts = re.split(EDGE, line)
        if len(parts) == 1:
            continue  # a lone node, no edge to print
        # re.split with one group gives [node, label, node, label, node, ...]
        for index in range(1, len(parts) - 1, 2):
            label = clean(parts[index] or "")
            start = node_label(parts[index - 1], known)
            end = node_label(parts[index + 1], known)
            if not start or not end:
                continue
            arrow = f"{start} \u2192 {end}"
            bullets.append(f"- {arrow} [{label}]" if label else f"- {arrow}")

    if not bullets:
        return "_Diagram: open this page on the MkDocs site to see it._"
    return "\n".join(bullets)


def convert_mermaid(text: str) -> str:
    """Replace every ```mermaid fence with arrow bullets."""
    out: list[str] = []
    in_block = False
    block: list[str] = []
    for line in text.splitlines():
        if line.strip().startswith("```mermaid"):
            in_block = True
            block = []
            continue
        if in_block and line.strip() == "```":
            in_block = False
            out.append(mermaid_to_bullets("\n".join(block)))
            continue
        if in_block:
            block.append(line)
        else:
            out.append(line)
    if in_block:  # fence never closed: keep the text, do not lose it
        out.append("\n".join(block))
    return "\n".join(out)


def convert_admonitions(text: str) -> str:
    """Replace !!! boxes with a bold label in front of the first paragraph."""
    lines = text.splitlines()
    out: list[str] = []
    index = 0
    while index < len(lines):
        match = ADMONITION.match(lines[index])
        if not match:
            out.append(lines[index])
            index += 1
            continue

        kind = match.group(1).lower()
        title = clean(match.group(2) or "")
        index += 1

        body: list[str] = []
        while index < len(lines):
            line = lines[index]
            if line.startswith("    "):
                body.append(line[4:])
                index += 1
            elif line.strip() == "":
                body.append("")
                index += 1
            else:
                break
        while body and body[-1].strip() == "":
            body.pop()

        label = LABELS.get(kind, kind.capitalize())
        head = f"**{label}: {title}.**" if title else f"**{label}.**"

        # Join the label and the first paragraph, so the box reads as one
        # sentence block instead of a stray bold line.
        first: list[str] = []
        while body and body[0].strip() != "":
            first.append(body.pop(0).strip())
        while body and body[0].strip() == "":
            body.pop(0)

        if first:
            out.append(f"{head} {' '.join(first)}")
        else:
            out.append(head)
        if body:
            out.append("")
            out.extend(body)
        out.append("")
    while out and out[-1].strip() == "":
        out.pop()
    return "\n".join(out)


HEAD_HTML = """<style>
@page { margin: 1.6cm; }
body { font-family: Georgia, "DejaVu Serif", serif; font-size: 11pt;
       line-height: 1.45; color: #111; }
h1 { font-size: 19pt; margin-top: 0; border-bottom: 1px solid #ccc;
     padding-bottom: 3px; }
h2 { font-size: 14pt; } h3 { font-size: 12pt; }
h1, h2, h3, h4 { page-break-after: avoid; break-after: avoid; }
h2, h3, h4 { page-break-inside: avoid; break-inside: avoid; }
p, li, tr { orphans: 3; widows: 3; }
table { border-collapse: collapse; width: 100%; margin: 0.6em 0;
        font-size: 9.5pt; page-break-inside: auto; }
th, td { border: 1px solid #999; padding: 4px 6px; vertical-align: top;
         text-align: left; }
th { background: #f0f0f0; }
tr { page-break-inside: avoid; break-inside: avoid; }
code { font-family: "DejaVu Sans Mono", monospace; font-size: 9.5pt; }
pre { font-size: 9pt; background: #f7f7f7; padding: 6px; overflow-wrap: break-word;
      white-space: pre-wrap; }
blockquote { border-left: 3px solid #ccc; margin-left: 0; padding-left: 8px;
             color: #333; }
a { color: #0b4f8a; text-decoration: none; }
.pagebreak { page-break-after: always; break-after: page; }
#TOC { page-break-after: always; break-after: page; }
#TOC ul { list-style: none; padding-left: 1em; }
</style>
"""


PAGEBREAK = (
    '\n\n<div class="pagebreak"></div>\n\n'
    "```{=openxml}\n"
    '<w:p><w:r><w:br w:type="page"/></w:r></w:p>\n'
    "```\n\n"
)


def load_pages(pages: list[str]) -> str:
    """Read the pages in order and convert the parts pandoc cannot print."""
    chapters: list[str] = []
    missing: list[str] = []
    for page in pages:
        path = DOCS / page
        if not path.is_file():
            missing.append(page)
            continue
        text = path.read_text(encoding="utf-8")
        text = convert_admonitions(text)
        text = convert_mermaid(text)
        chapters.append(text.strip())
    if missing:
        sys.exit("Cannot find these pages in docs/:\n  " + "\n  ".join(missing))
    # Each chapter starts on a new sheet. The HTML div breaks the page in the
    # PDF; the raw OpenXML block breaks it in the DOCX. Each writer ignores the
    # other marker, so one Markdown file serves every format.
    return PAGEBREAK.join(chapters) + "\n"


def find_chrome() -> str:
    for name in ("google-chrome", "google-chrome-stable", "chromium", "chromium-browser"):
        path = shutil.which(name)
        if path:
            return path
    sys.exit("Cannot find Chrome or Chromium. Install google-chrome, or pass --html-only.")


def run(command: list[str]) -> None:
    result = subprocess.run(command, capture_output=True, text=True)
    if result.returncode != 0:
        sys.stderr.write(result.stdout + result.stderr)
        sys.exit(f"Command failed: {' '.join(command)}")


def pandoc_common(toc: bool = True) -> list[str]:
    """Metadata and options shared by every pandoc output."""
    options = [
        "-f", "markdown+pipe_tables",
        "-s",
    ]
    if toc:
        options += ["--toc", "--toc-depth=2"]
    return options + [
        "--metadata", f"title={TITLE}",
        "--metadata", f"subtitle={SUBTITLE}",
        "--metadata", f"author={AUTHOR}",
    ]


def headings_of(markdown: str) -> list[tuple[int, str]]:
    """Return (level, title) for the H1 and H2 lines, skipping code fences."""
    found: list[tuple[int, str]] = []
    in_fence = False
    for line in markdown.splitlines():
        if line.lstrip().startswith("```"):
            in_fence = not in_fence
            continue
        if in_fence:
            continue
        match = re.match(r"^(#{1,2}) +(.+?)\s*$", line)
        if match:
            found.append((len(match.group(1)), match.group(2)))
    return found


def write_docx_markdown(pack_md: Path, target_md: Path) -> None:
    """Write the DOCX Markdown with a plain chapter list on its own page.

    Word, LibreOffice and Google Docs all show this list at once. Pandoc's
    --toc writes an empty Word field instead, which stays blank in every
    reader until someone updates it by hand.
    """
    body = pack_md.read_text(encoding="utf-8")
    # A plain bold line, not a heading, so the reader's outline stays clean.
    lines = ["**Contents**", ""]
    for level, title in headings_of(body):
        if level == 1:
            lines.append(f"- {title}")
    contents = "\n".join(lines)
    target_md.write_text(contents + PAGEBREAK + body, encoding="utf-8")


def build_epub_or_docx(pack_md: Path, target: Path) -> None:
    if target.suffix == ".docx":
        docx_md = pack_md.with_name("pack_docx.md")
        write_docx_markdown(pack_md, docx_md)
        run(["pandoc", str(docx_md), *pandoc_common(toc=False), "-o", str(target)])
        tidy_docx_tables(target)
    else:
        run(["pandoc", str(pack_md), *pandoc_common(), "-o", str(target)])
    print(f"{target.suffix.lstrip('.').upper()} written: {target}")


def tidy_docx_tables(path: Path) -> None:
    """Keep table rows whole and repeat the header row on each page.

    Pandoc leaves both out, so a long table splits a row across two pages and
    the reader loses the column titles on the next page.
    """
    import zipfile

    def fix_table(match: re.Match) -> str:
        table = match.group(0)
        rows = list(re.finditer(r"<w:tr( [^>]*)?>(.*?)</w:tr>", table, re.S))
        for index, row in enumerate(reversed(rows)):
            attrs, body = row.group(1) or "", row.group(2)
            props = "<w:cantSplit/>"
            label = "<w:tblHeader/>" if index == len(rows) - 1 else ""
            replacement = f"<w:tr{attrs}><w:trPr>{label}{props}</w:trPr>{body}</w:tr>"
            table = table[: row.start()] + replacement + table[row.end() :]
        return table

    tmp = path.with_suffix(".tmp.docx")
    with zipfile.ZipFile(path) as src, zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED) as dst:
        for item in src.infolist():
            data = src.read(item.filename)
            if item.filename == "word/document.xml":
                text = data.decode("utf-8")
                text = re.sub(r"<w:tbl>.*?</w:tbl>", fix_table, text, flags=re.S)
                data = text.encode("utf-8")
            dst.writestr(item, data)
    tmp.replace(path)


def main() -> None:
    parser = argparse.ArgumentParser(description="Build the MAP documentation pack.")
    parser.add_argument(
        "--out",
        default=str(REPO / "MAP-documentation-pack.pdf"),
        help="output file (default MAP-documentation-pack.pdf)",
    )
    parser.add_argument(
        "--format",
        default="pdf",
        choices=["pdf", "html", "epub", "docx", "all"],
        help="output format; 'all' writes PDF, HTML, EPUB and DOCX (default: pdf)",
    )
    parser.add_argument("--keep", action="store_true", help="keep the temporary build folder")
    parser.add_argument(
        "--html-only", action="store_true", help="build the HTML only (same as --format html)"
    )
    args = parser.parse_args()

    if not shutil.which("pandoc"):
        sys.exit("Cannot find pandoc. Install it first.")

    out = Path(args.out).resolve()
    base = out.with_suffix("")
    if args.html_only:
        args.format = "html"
    want = {"pdf", "html", "epub", "docx"} if args.format == "all" else {args.format}

    build = Path(tempfile.mkdtemp(prefix="map-pack-"))
    pack_md = build / "pack.md"
    head_html = build / "head.html"
    pack_html = build / "pack.html"

    body = load_pages(PAGES)
    pack_md.write_text(body, encoding="utf-8")
    head_html.write_text(HEAD_HTML, encoding="utf-8")

    run(
        [
            "pandoc",
            str(pack_md),
            *pandoc_common(),
            "--include-in-header", str(head_html),
            "-o", str(pack_html),
        ]
    )

    if "html" in want:
        target = base.with_suffix(".html")
        shutil.copyfile(pack_html, target)
        print(f"HTML written: {target}")

    for suffix in ("epub", "docx"):
        if suffix in want:
            build_epub_or_docx(pack_md, base.with_suffix(f".{suffix}"))

    if "pdf" in want:
        pdf = base.with_suffix(".pdf")
        run(
            [
                find_chrome(),
                "--headless",
                "--no-sandbox",
                "--disable-gpu",
                "--no-pdf-header-footer",
                "--virtual-time-budget=10000",
                f"--print-to-pdf={pdf}",
                pack_html.as_uri(),
            ]
        )

        pages = "unknown"
        if shutil.which("pdfinfo"):
            info = subprocess.run(["pdfinfo", str(pdf)], capture_output=True, text=True)
            match = re.search(r"^Pages:\s+(\d+)", info.stdout, re.M)
            if match:
                pages = match.group(1)
        print(f"PDF written: {pdf} ({pages} pages)")

        if shutil.which("pdftotext"):
            text = subprocess.run(
                ["pdftotext", str(pdf), "-"], capture_output=True, text=True
            ).stdout
            for mark in ("!!!", "flowchart", "mermaid"):
                if mark in text:
                    print(f"Warning: '{mark}' still appears in the PDF text.")

    if args.keep:
        print(f"Build folder kept: {build}")
    else:
        shutil.rmtree(build, ignore_errors=True)


if __name__ == "__main__":
    main()
