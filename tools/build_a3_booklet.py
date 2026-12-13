"""
Build the blank A3 NSH anaesthetic chart booklet offered as the quick download
for the Intra-operative Anaesthetic Record:

    forms/pdf/nsh-anaesthetic-chart-A3-booklet-blank.pdf

One A3 sheet, printed double-sided and folded in half:
  side 1 (outside)  pre-op assessment page 2 (left) | page 1 (right, front cover)
  side 2 (inside)   intra-operative anaesthesia record, blank with no writing lines

Run after changing forms/preop-anaesthetic-chart.html or forms/anaesthetic-record.html:

    pip install playwright pypdf
    python -m playwright install chromium
    python tools/build_a3_booklet.py

Set CHROMIUM=/path/to/chrome to use an existing Chromium build.
"""
import io
import os
from pathlib import Path

from playwright.sync_api import sync_playwright
from pypdf import PdfReader, PdfWriter, PageObject, Transformation
from pypdf.generic import RectangleObject

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "forms" / "pdf" / "nsh-anaesthetic-chart-A3-booklet-blank.pdf"

MM = 72 / 25.4
A3_W, A3_H = 420 * MM, 297 * MM   # landscape


def render(browser, rel, setup_js):
    ctx = browser.new_context()
    page = ctx.new_page()
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.goto((ROOT / rel).as_uri())
    page.evaluate(setup_js)
    page.wait_for_timeout(300)
    if errors:
        raise SystemExit(f"{rel}: page errors {errors}")
    page.emulate_media(media="print")
    pdf = page.pdf(prefer_css_page_size=True, print_background=True)
    ctx.close()
    return PdfReader(io.BytesIO(pdf))


def main():
    exe = os.environ.get("CHROMIUM")
    with sync_playwright() as p:
        browser = p.chromium.launch(executable_path=exe) if exe else p.chromium.launch()
        preop = render(browser, "forms/preop-anaesthetic-chart.html", "() => enterBlank()")
        intra = render(browser, "forms/anaesthetic-record.html",
                       "() => { enterBlank(); document.body.classList.add('nolines'); }")
        browser.close()

    if len(preop.pages) != 2:
        raise SystemExit(f"pre-op chart printed {len(preop.pages)} pages, expected 2")
    if len(intra.pages) != 1:
        raise SystemExit(f"intra-op record printed {len(intra.pages)} pages, expected 1")

    w = PdfWriter()

    outside = PageObject.create_blank_page(width=A3_W, height=A3_H)
    for src, x in ((preop.pages[1], 0), (preop.pages[0], A3_W / 2)):
        outside.merge_transformed_page(src, Transformation().translate(tx=x, ty=0))
    w.add_page(outside)

    inside = intra.pages[0]
    inside.mediabox = RectangleObject([0, 0, A3_W, A3_H])
    w.add_page(inside)

    OUT.parent.mkdir(parents=True, exist_ok=True)
    with open(OUT, "wb") as f:
        w.write(f)
    print(f"built {OUT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
