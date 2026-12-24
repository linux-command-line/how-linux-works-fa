#!/usr/bin/env python3
"""Post-process the built book: document metadata, outline, viewer settings,
and no running header on the page that opens a piece.  Also verifies that every
font in the file is embedded and is one of the book's own faces.
usage: finalize_pdf.py BOOK.pdf --check      (assemble.py runs the rest)"""
import html, re, sys
from xml.sax.saxutils import escape
import pymupdf
from common import *

OWN_FACES = ("Vazirmatn", "JetBrainsMono", "HLWSymbols")
HEADER_BAND = 18 * 72 / 25.4            # the top margin is 20 mm; the running header sits inside it
RLM = "\u200f"
COVER_PAGES = 1

def outline_entries(htmls, pages):
    """[[level, title, page]] for every h1-h3 that the contents links to."""
    out = []
    for h in htmls:
        # pandoc moves the id of a heading that opens a fenced block onto the block
        h = re.sub(r'<(div|section) id="([^"]+)"([^>]*)>\s*<h([1-3])', r'<\1\3><h\4 id="\2"', h)
        for level, ident, body in re.findall(r'<h([1-3])[^>]* id="([^"]+)"[^>]*>(.*?)</h\1>', h, re.S):
            if ident not in pages:
                continue
            title = " ".join(html.unescape(re.sub(r"<[^>]+>", "", body)).split())
            if re.search("[\u0600-\u06ff]", title):
                title = RLM + title          # keeps the order right when a title starts with a Latin word
            level = int(level)
            if out:
                level = min(level, out[-1][0] + 1)
            out.append([level if out else 1, title, pages[ident]])
    return out

def xmp(meta, title):
    def alt(s): return f'<rdf:Alt><rdf:li xml:lang="x-default">{escape(s)}</rdf:li></rdf:Alt>'
    return f'''<?xpacket begin="\ufeff" id="W5M0MpCehiHzreSzNTczkc9d"?>
<x:xmpmeta xmlns:x="adobe:ns:meta/"><rdf:RDF xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#">
<rdf:Description rdf:about="" xmlns:dc="http://purl.org/dc/elements/1.1/" xmlns:xmpRights="http://ns.adobe.com/xap/1.0/rights/">
<dc:rights>{alt(meta["license"]["variant"])}</dc:rights>
<xmpRights:Marked>True</xmpRights:Marked>
<xmpRights:WebStatement>{escape(meta["license"]["url"])}</xmpRights:WebStatement>
<dc:title>{alt(title)}</dc:title>
<dc:creator><rdf:Seq><rdf:li>{escape(meta["author"])}</rdf:li></rdf:Seq></dc:creator>
<dc:contributor><rdf:Bag><rdf:li>{escape(meta["translator"])}</rdf:li></rdf:Bag></dc:contributor>
<dc:language><rdf:Bag><rdf:li>fa-IR</rdf:li></rdf:Bag></dc:language>
<dc:source>{escape(meta["title_en"])}, {escape(meta["edition_en"])}, ISBN {escape(meta["original_isbn"])}</dc:source>
</rdf:Description></rdf:RDF></x:xmpmeta>
<?xpacket end="w"?>'''

def finalize(path, meta, htmls, pages, openers):
    doc = pymupdf.open(path)
    # Chromium cannot style the first page of a named page group on its own
    for n in openers:
        page = doc[n - 1]
        page.add_redact_annot(pymupdf.Rect(0, 0, page.rect.width, HEADER_BAND), fill=False)
        page.apply_redactions(images=pymupdf.PDF_REDACT_IMAGE_NONE, graphics=pymupdf.PDF_REDACT_LINE_ART_NONE)
    title = f'{meta["title_fa"]} {meta["subtitle_fa"]}'
    toc = [[level, t, n + COVER_PAGES] for level, t, n in outline_entries(htmls, pages)]
    # the cover is the only page ahead of folio 1
    from render_cover import cover_pdf
    art = Path(str(path) + ".cover.pdf")
    cover_pdf(art)
    with pymupdf.open(art) as front:
        doc.insert_pdf(front, start_at=0)
    art.unlink()
    doc.set_page_labels([{"startpage": 0, "prefix": "جلد"},
                         {"startpage": COVER_PAGES, "style": "D", "firstpagenum": 1}])
    doc.set_metadata({"title": title, "author": meta["author"],
                      "subject": f'ترجمهٔ فارسی {meta["title_en"]} ({meta["edition_en"]})؛ مترجم: {meta["translator"]}',
                      "keywords": f"لینوکس، مدیریت سامانه، Linux, system administration, {meta['website']}",
                      "creator": "", "producer": doc.metadata.get("producer", ""),
                      "creationDate": doc.metadata.get("creationDate", ""), "modDate": doc.metadata.get("modDate", "")})
    doc.set_xml_metadata(xmp(meta, title))
    doc.set_toc([[1, RLM + "جلد", 1]] + toc, collapse=1)
    cat = doc.pdf_catalog()
    doc.xref_set_key(cat, "Lang", "(fa-IR)")
    doc.xref_set_key(cat, "ViewerPreferences", "<</DisplayDocTitle true/Direction/R2L>>")
    doc.xref_set_key(cat, "PageLayout", "/OneColumn")
    doc.xref_set_key(cat, "PageMode", "/UseOutlines")
    tmp = Path(str(path) + ".tmp")
    doc.save(tmp, garbage=3, deflate=True)
    doc.close()
    tmp.replace(path)

def font_problems(path):
    doc = pymupdf.open(path)
    fonts = {f[0]: f for page in doc for f in page.get_fonts(full=True)}
    problems = []
    for xref, f in sorted(fonts.items()):
        name, kind = f[3].split("+")[-1], f[2]
        if kind != "Type3" and not doc.extract_font(xref)[3]:
            problems.append(f"not embedded: {name}")
        if not name.startswith(OWN_FACES):
            problems.append(f"foreign face: {name or kind}")
    return sorted(set(problems)), len(fonts)

def main():
    if len(sys.argv) != 3 or sys.argv[2] != "--check":
        sys.exit(__doc__)
    problems, n = font_problems(sys.argv[1])
    for p in problems:
        print("ERROR", p)
    print(f"fonts: {n} objects, {len(problems)} problem(s)")
    sys.exit(1 if problems else 0)

if __name__ == "__main__":
    main()
