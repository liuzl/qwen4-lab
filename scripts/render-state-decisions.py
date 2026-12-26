"""Build the Chinese state-decisions paper with Weavon's embedded PDF engine."""

from datetime import datetime, timezone
import os
from pathlib import Path
import re
import subprocess
from tempfile import TemporaryDirectory


ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "docs/2026-12-26-qwen4-state-decisions-zh.md"
OUTPUT = ROOT / "artifacts" / SOURCE.with_suffix(".pdf").name
CSS = Path(__file__).with_name("state-decisions.css")

STYLES = {
    "**基于": "subtitle",
    "Qwen4 Local": "meta",
    "**关键词": "caption",
    "**图": "caption",
    "**表": "caption",
}


def format_block(block, compact):
    # The embedded renderer uses the fourth heading style for short references.
    if re.match(r"^\[\d+\] ", block):
        return "#### " + block
    for prefix, style in STYLES.items():
        if block.startswith(prefix):
            return f"::: {{.{style}}}\n{block}\n:::"
    if compact and not block.startswith(("#", "`")):
        return f"::: {{.compact}}\n{block}\n:::"
    return block


def format_section(section):
    compact = "## 参考文献" in section
    blocks = section.strip().split("\n\n")
    return "\n\n".join(format_block(block, compact) for block in blocks)


def check_output(pdf, expected_pages):
    # Weavon 0.3.1 writes page and font dictionaries outside compressed streams.
    pages = len(re.findall(rb"/Type\s*/Page\b", pdf))
    if pages != expected_pages:
        raise ValueError(f"Expected {expected_pages} pages, got {pages}. Check page breaks.")
    if not re.search(rb"/Subtype\s*/Image\b", pdf):
        raise ValueError("Missing figure in the paper")
    for face in ("STSongti-SC-Black", "STSongti-SC-Bold", "STSongti-SC-Regular"):
        if face.encode() not in pdf:
            raise ValueError(f"Missing PDF font: {face}")


def main():
    sections = SOURCE.read_text(encoding="utf-8").split("<!-- page -->")
    markdown = "\n\n\\newpage\n\n".join(map(format_section, sections))
    # Use the paper date for metadata instead of the local build time.
    published = datetime.fromisoformat(SOURCE.name[:10]).replace(tzinfo=timezone.utc)
    OUTPUT.parent.mkdir(exist_ok=True)
    with TemporaryDirectory(dir=OUTPUT.parent) as directory:
        draft = Path(directory) / OUTPUT.name
        subprocess.run(
            [
                "weavon", "-f", "markdown-implicit_figures-smart",
                "--pdf-engine=embedded", "--css", str(CSS),
                "-V", "CJKmainfont=/System/Library/Fonts/Supplemental/Arial Unicode.ttf",
                "-o", str(draft),
            ],
            input=markdown,
            encoding="utf-8",
            cwd=SOURCE.parent,
            env={**os.environ, "SOURCE_DATE_EPOCH": str(int(published.timestamp()))},
            check=True,
        )
        check_output(draft.read_bytes(), len(sections))
        draft.replace(OUTPUT)
    print(OUTPUT)


if __name__ == "__main__":
    main()
