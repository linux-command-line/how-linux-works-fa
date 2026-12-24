#!/usr/bin/env python3
"""Assemble the whole book: generate the title page, rights page and table of
contents, put every unit in reading order, and build the PDF.
usage: assemble.py [OUT.pdf] [--list]"""
import json, re, sys
from common import *

GEN = ROOT / "build" / "front"
FA_DIGITS = str.maketrans("0123456789", "۰۱۲۳۴۵۶۷۸۹")

def fill(name, meta):
    text = (BOOK / "front" / name).read_text(encoding="utf-8")
    values = dict(meta)
    def sub(m):
        if m.group(1) not in values:
            sys.exit(f"{name}: no value for {{{m.group(1)}}} in book.yaml")
        return str(values[m.group(1)])
    return re.sub(r"\{([a-z_]+)\}", sub, text)

def version_key(p):
    return [int(x) if x.isdigit() else x for x in re.split(r"(\d+)", p.name)]

def body_units():
    """(front matter after the contents, chapters, back matter), each in reading order."""
    fa = BOOK / "src/fa"
    front = sorted((fa / "front").glob("*.md"), key=version_key)
    chapters = [f for d in sorted(fa.glob("ch*"), key=version_key) for f in sorted(d.glob("*.md"), key=version_key)]
    back = [fa / "back" / n for n in ("bibliography.md", "index.md")]
    return front, chapters, back

def headings(path):
    """Yield (level, title, id) for h1-h3 outside fenced code."""
    fence = None
    for line in path.read_text(encoding="utf-8").split("\n"):
        f = re.match(r"\s*(`{3,}|~{3,})", line)
        if f:
            if fence is None: fence = f.group(1)
            elif line.strip().startswith(fence): fence = None
            continue
        if ".repeat" in line:       # a heading that only repeats the title of its piece
            continue
        m = None if fence else re.match(r"(#{1,3}) +(.*?) *\{#([\w.-]+)[^}]*\}\s*$", line)
        if m:
            yield len(m.group(1)), re.sub(r"\[\^[^\]]+\]", "", m.group(2)), m.group(3)

def toc(units):
    out, seen = ["# فهرست مطالب {#front-toc}", "", "::: {.toc}"], set()
    for f in units:
        # the letter headings inside the index and bibliography are not contents entries
        for level, title, ident in headings(f):
            if level > 1 and f.parent.name == "back":
                continue
            if ident in seen:
                sys.exit(f"duplicate heading id {ident} in {rel(f)}")
            seen.add(ident)
            # the page number slot is filled by the second build pass
            out += ["", f"::: {{.toc-{level}}}", f'[{title}](#{ident}) <span class="pg" data-ref="{ident}"></span>', ":::"]
    return "\n".join(out + [":::", ""])

def assemble():
    meta = load_yaml(BOOK / "meta/book.yaml")
    front, chapters, back = body_units()
    note = BOOK / "front/translator-note.fa.md"
    units = [note, *front, *chapters, *back]
    write_atomic(GEN / "00-title.md", fill("title.fa.md", meta))
    write_atomic(GEN / "01-rights.md", fill("rights.fa.md", meta))
    write_atomic(GEN / "02-toc.md", toc(units))
    return meta, [GEN / "00-title.md", GEN / "01-rights.md", note, GEN / "02-toc.md", *front, *chapters, *back]

def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    meta, files = assemble()
    if "--list" in sys.argv:
        print("\n".join(rel(f) for f in files)); return
    out = Path(args[0]) if args else ROOT / "build/how-linux-works-fa.pdf"
    out.parent.mkdir(parents=True, exist_ok=True)
    build(out, files)

def destinations(pdf):
    """{anchor id: page number as printed in the footer}"""
    from pypdf import PdfReader
    reader = PdfReader(str(pdf))
    index = {page.indirect_reference.idnum: n for n, page in enumerate(reader.pages, 1)}
    return {name.lstrip("/"): index[d.page.idnum] for name, d in reader.named_destinations.items()}

def build(out, files):
    """Two passes: draft page numbers, read where every target landed, fill them in."""
    import refs
    from build_pdf import md_to_html, render, fa_num, BLANK, OPENS
    names = [rel(f) for f in files]
    idx = next(i for i, f in enumerate(files) if f.name == "index.md")
    index_md = files[idx].read_text(encoding="utf-8")
    htmls = [md_to_html(f.read_text(encoding="utf-8")) if i != idx else "" for i, f in enumerate(files)]
    pagemap = refs.PageMap(htmls, files)
    if (BOOK / "src/en").exists():          # keep the recorded page map current
        write_atomic(refs.PAGEMAP, json.dumps(pagemap.recorded, separators=(",", ":")) + "\n")
    plan = refs.plan_index(index_md, pagemap)
    used = {b for runs in plan.values() for _, pairs in runs for pair in pairs for b in pair}
    anchor = pagemap.anchor(htmls, used)
    htmls[idx] = md_to_html(refs.render_index(index_md, plan, anchor))
    ids = refs.unique_ids(htmls, names)
    refs.cross_references(htmls, names, ids)

    def fill_toc(h, pages):
        return re.sub(r'(<span class="pg" data-ref="([\w.-]+)">)[^<]*(</span>)',
                      lambda m: m.group(1) + (fa_num(pages[m.group(2)]) if pages else "۰۰۰") + m.group(3), h)
    toc_at = next(i for i, f in enumerate(files) if f.name == "02-toc.md")
    toc_html = htmls[toc_at]
    htmls[toc_at] = fill_toc(toc_html, None)
    openers = mark_openers(htmls, OPENS)
    toc_html = htmls[toc_at]            # keep the self-link of its title when the numbers are filled in

    def with_blanks(before):
        return [part for i, h in enumerate(htmls) for part in ([BLANK, h] if i in before else [h])]

    # Chromium ignores «break-before: right» between named pages, so a piece that would
    # open on a verso (an even page) gets an empty page in front of it
    render(out, htmls)
    pages = destinations(out)
    blanks = set()
    for i, ident in openers:
        if (pages[ident] + len(blanks)) % 2 == 0:
            blanks.add(i)
    render(out, with_blanks(blanks))
    pages = destinations(out)
    verso = [ident for _, ident in openers if pages[ident] % 2 == 0]
    if verso:
        sys.exit(f"still opening on a verso page: {verso}")
    missing = [t for t in set(re.findall(r'href="#([^"]+)"', "".join(htmls))) if t not in pages]
    if missing:
        sys.exit(f"{len(missing)} link targets are not in the PDF: {sorted(missing)[:10]}")
    blocks = {b: pages[anchor[b]] for b in used}
    htmls[toc_at] = fill_toc(toc_html, pages)
    index_html = md_to_html(refs.render_index(index_md, plan, anchor, blocks))
    htmls[idx] = mark_openers([refs_ids(index_html, htmls[idx])], OPENS, rewrite=True)
    render(out, with_blanks(blanks))
    final = destinations(out)
    moved = [k for k, v in final.items() if pages.get(k, v) != v]
    if moved:
        sys.exit(f"page numbers moved between passes: {sorted(moved)[:10]}")
    from finalize_pdf import finalize
    finalize(out, load_yaml(BOOK / "meta/book.yaml"), htmls, final, [final[ident] for _, ident in openers])
    from pypdf import PdfReader
    report = {"pages": len(PdfReader(str(out)).pages), "targets": len(final), "index_blocks": len(used)}
    print("references resolved:", report)

def mark_openers(htmls, opens, rewrite=False):
    """Make the title of every opening piece a link to itself, so that the PDF records
    the page it starts on.  Returns [(unit, id)], or the rewritten HTML of htmls[0]."""
    found = []
    for i, h in enumerate(htmls):
        if not re.match(opens, h):
            continue
        ident = re.search(r' id="([^"]+)"', h[:h.index("</h1>")]).group(1)
        htmls[i] = re.sub(r"(<h1[^>]*>)(.*?)(</h1>)",
                          lambda m: f'{m.group(1)}<a class="self" href="#{ident}">{m.group(2)}</a>{m.group(3)}', h, count=1, flags=re.S)
        found.append((i, ident))
    return htmls[0] if rewrite else found

def refs_ids(new, old):
    """Give the re-rendered index the (already unique) heading ids of the draft."""
    ids = iter(re.findall(r' id="([^"]+)"', old))
    return re.sub(r' id="[^"]+"', lambda m: f' id="{next(ids)}"', new)

if __name__ == "__main__":
    main()
