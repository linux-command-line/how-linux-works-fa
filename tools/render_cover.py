#!/usr/bin/env python3
"""Cover SVGs -> vector PDFs (front for the book, wrap for the printer) and a 300 dpi
JPEG of the front for the repository page."""
import pymupdf
from playwright.sync_api import sync_playwright
from common import BOOK, ROOT, load_yaml

COVER = BOOK / "assets/cover"
MM = 72 / 25.4

def svg_pdf(svg, out, width, height):
    html = (f"<style>@page{{size:{width}mm {height}mm;margin:0}}html,body{{margin:0}}"
            f"svg{{display:block;width:{width}mm;height:{height}mm}}</style>" + svg.read_text(encoding="utf-8"))
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(); page.set_content(html)
        page.pdf(path=str(out), width=f"{width}mm", height=f"{height}mm", print_background=True, page_ranges="1")
        browser.close()

def cover_pdf(out):
    svg_pdf(COVER / "cover.svg", out, 170, 240)

def wrap_pdf(out):
    meta = load_yaml(BOOK / "meta/book.yaml")
    width, height = 340 + meta["spine_mm"] + 6, 246
    raw = out.with_suffix(".raw.pdf")
    svg_pdf(COVER / "cover_wrap.svg", raw, width, height)
    doc = pymupdf.open(raw)
    page = doc[0]
    bleed = 3 * MM
    page.set_trimbox(pymupdf.Rect(bleed, bleed, page.rect.width - bleed, page.rect.height - bleed))
    page.set_bleedbox(page.rect)
    doc.set_metadata({"title": f'{meta["title_fa"]} - جلد کامل', "author": meta["author"]})
    doc.save(out, garbage=3, deflate=True)
    doc.close(); raw.unlink()

if __name__ == "__main__":
    build = ROOT / "build"; build.mkdir(exist_ok=True)
    cover_pdf(build / "cover.pdf")
    wrap_pdf(build / "cover_wrap.pdf")
    (ROOT / "docs").mkdir(exist_ok=True)
    pymupdf.open(build / "cover.pdf")[0].get_pixmap(dpi=300).save(ROOT / "docs/cover.jpg", jpg_quality=92)
