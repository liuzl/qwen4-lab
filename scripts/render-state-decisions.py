"""Render the Chinese state-decisions paper with Pandoc and installed Chrome."""

from html import escape
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

from playwright.sync_api import sync_playwright
import pymupdf


ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "docs/2026-12-26-qwen4-state-decisions-zh.md"
OUTPUT = ROOT / "artifacts" / SOURCE.with_suffix(".pdf").name
CSS = Path(__file__).with_name("state-decisions.css")


def render_html(title, sections):
    parts = [
        '<html lang="zh-CN"><meta charset="utf-8">',
        f'<base href="{escape(SOURCE.parent.as_uri())}/">',
        f"<title>{escape(title)}</title>",
        f"<style>{CSS.read_text(encoding='utf-8')}</style><body>",
    ]
    for number, section in enumerate(sections, 1):
        body = subprocess.check_output(
            [
                "pandoc", "-f", "markdown-implicit_figures-smart", "-t", "html5",
                "--syntax-highlighting=none", "--wrap=none",
            ],
            input=section,
            encoding="utf-8",
        )
        body = body.replace("<p>[", '<p class="refs">[')
        parts.append(
            "<section><header>QWEN4 LOCAL INFERENCE LAB"
            "<span>研究技术报告　 /　 2026.12.26</span></header>"
            f"<main>{body}</main><footer>共享上下文中的四项判断"
            f"<span>{number}　/　{len(sections)}</span></footer></section>"
        )
    return "".join(parts) + "</body></html>"


def main():
    markdown = SOURCE.read_text(encoding="utf-8")
    title = markdown.splitlines()[0].removeprefix("# ")
    sections = markdown.split("<!-- page -->")
    with TemporaryDirectory() as directory, sync_playwright() as api:
        html = Path(directory) / "paper.html"
        html.write_text(render_html(title, sections), encoding="utf-8")
        browser = api.chromium.launch(channel="chrome")
        page = browser.new_page()
        page.emulate_media(media="print")
        page.goto(html.as_uri())
        page.evaluate("document.fonts.ready")
        if not page.evaluate("Array.from(document.images).every(img => img.naturalWidth > 0)"):
            raise ValueError("Missing figure in the paper")
        pdf = page.pdf(prefer_css_page_size=True, print_background=True)
        browser.close()

    with pymupdf.open(stream=pdf, filetype="pdf") as document:
        if len(document) != len(sections):
            raise ValueError("Unexpected page count. Check Markdown page breaks.")
        document.set_metadata({})
        document.set_metadata({"title": title})
        OUTPUT.parent.mkdir(exist_ok=True)
        OUTPUT.write_bytes(document.tobytes(garbage=4, deflate=True))
    print(OUTPUT)


if __name__ == "__main__":
    main()
