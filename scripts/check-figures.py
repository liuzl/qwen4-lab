"""Check local Markdown diagrams and the uncompressed per-article budget."""

from pathlib import Path
import re
import xml.etree.ElementTree as ET

root = Path(__file__).resolve().parents[1]
for png in sorted((root / "benchmarks").rglob("*.png")):
    svg = png.with_suffix(".svg")
    doc = ET.parse(svg).getroot()
    if not doc.get("viewBox"):
        raise ValueError(f"Missing viewBox in {svg}")
    for el in doc.iter():
        if el.tag.split("}")[-1] not in {
            "svg",
            "path",
            "rect",
            "text",
            "line",
            "circle",
            "g",
            "defs",
            "use",
            "desc",
            "title",
            "polygon",
        }:
            raise ValueError(f"Unexpected element {el.tag} in {svg}")
        for name, value in el.attrib.items():
            if (
                name.startswith("on")
                or ("href" in name and not value.startswith("#"))
                or "url(" in value
            ):
                raise ValueError(f"Unexpected attribute {name} in {svg}")

for page in sorted((root / "docs").glob("*.md")):
    body = page.read_text(encoding="utf-8")
    charts = re.findall(r"!\[([^\]]*)\]\((\.\./benchmarks/[^)]+)\)", body)
    if not charts:
        continue
    size = 0
    for alt, src in charts:
        png = src.removesuffix(".svg") + ".png"
        if (
            not alt
            or not src.endswith(".svg")
            or f"[![{alt}]({src})]({png})" not in body
            or not (page.parent / png).is_file()
        ):
            raise ValueError(f"Expected SVG with alt and PNG link in {page}: {src}")
        size += (page.parent / src).stat().st_size
    print(page.name, size, "bytes")
    if size > 50 * 1024:
        raise ValueError(f"Over figure budget in {page}")
