#!/usr/bin/env python3
"""Page-by-page layout check of the built book.
usage: check_layout.py BOOK.pdf [-v]
errors:  chapter or piece opening on a verso page, heading or caption stranded at
         the foot of a page, content outside the text block, missing folio or header, header on an opening page
report:  pages left noticeably short (usually a block that may not be split)"""
import sys, unicodedata
import pymupdf

MM = 72 / 25.4
TOP, BOTTOM, SIDE = 20 * MM, 24 * MM, 18 * MM
UNNUMBERED = 2                                  # title and rights pages

def lines_of(page):
    for b in page.get_text("dict")["blocks"]:
        for l in b.get("lines", []):
            spans = [s for s in l["spans"] if s["text"].strip()]
            if spans:
                yield l["bbox"], spans

def inspect(path):
    doc = pymupdf.open(path)
    pages = []
    for n, page in enumerate(list(doc)[1:], 1):      # after the cover; n is the folio
        W, H = page.rect.width, page.rect.height
        body, head, foot, wide = [], False, False, []
        for box, spans in lines_of(page):
            x0, y0, x1, y1 = box
            if y1 < TOP: head = True
            elif y0 > H - BOTTOM: foot = True
            else:
                body.append((y0, y1, spans))
                if x0 < SIDE - 3 or x1 > W - SIDE + 3: wide.append(round(min(x0, W - x1)))
        art = [d["rect"] for d in page.get_drawings() if d["rect"].height > 1]
        art += [pymupdf.Rect(i["bbox"]) for i in page.get_image_info()]
        bottom = max([y1 for _, y1, _ in body] + [r.y1 for r in art if r.y1 < H - BOTTOM + 3], default=0)
        body.sort(key=lambda t: t[0])
        opener = bool(body) and max(s["size"] for s in body[0][2]) >= 18
        pages.append(dict(n=n, body=body, head=head, foot=foot, wide=wide, opener=opener,
                          fill=(bottom - TOP) / (H - TOP - BOTTOM)))
    return pages

def stranded(body):
    """The last line of a page is a heading (larger than the text) or a caption."""
    y1 = max(b for _, b, _ in body)
    row = [s for _, b, sp in body if abs(b - y1) < 4 for s in sp]
    size = max(s["size"] for s in row)
    if size >= 10.8:                             # body text is 10.5 pt; h4 is 11 pt
        return "heading"
    text = unicodedata.normalize("NFKC", "".join(s["text"] for s in row))
    if size <= 9.2 and ":" in text and ("جدول" in text or "فهرست" in text):
        return "caption"

def check(pages):
    errors, short = [], []
    for i, p in enumerate(pages):
        n, body = p["n"], p["body"]
        if not body:
            continue
        nxt = pages[i + 1] if i + 1 < len(pages) else None
        if p["opener"] and n % 2 == 0:
            errors.append((n, "opens on a verso page"))
        if p["wide"]:
            errors.append((n, f"text outside the text block ({min(p['wide'])}pt from the edge)"))
        kind = stranded(body)
        if kind and n > UNNUMBERED and body[-1][1] > 300:
            errors.append((n, f"{kind} stranded at the foot"))
        if n > UNNUMBERED:
            if not p["foot"]: errors.append((n, "no folio"))
            if p["opener"] and p["head"]: errors.append((n, "running header on an opening page"))
            if not p["opener"] and not p["head"]: errors.append((n, "no running header"))
            ends_unit = nxt is None or not nxt["body"] or nxt["opener"]
            if p["fill"] < 0.72 and not ends_unit:
                short.append((n, round(p["fill"], 2)))
    return errors, short

def main():
    if len(sys.argv) < 2: sys.exit(__doc__)
    pages = inspect(sys.argv[1])
    errors, short = check(pages)
    for n, what in errors: print(f"page {n}: {what}")
    if short: print("short pages:", short if "-v" in sys.argv else len(short))
    print(f"layout: {len(pages)} pages, {len(errors)} error(s), {len(short)} short page(s)")
    sys.exit(1 if errors else 0)

if __name__ == "__main__":
    main()
