#!/usr/bin/env python3
"""Markdown (Persian source) -> HTML (pandoc) -> PDF (headless Chromium).
usage: build_pdf.py OUT.pdf FILE.md [FILE.md ...]
Code blocks keep their source verbatim; ⟪ ⟫ mark typed input inside code and
become <b>.  [[...]] cross-reference tokens are left intact unless resolved by
the assembly step (refs.py)."""
import html as html_module, re, subprocess, sys, tempfile
from pathlib import Path
from common import ROOT, BOOK

def md_to_html(text):
    # one level of nested brackets, never across lines: a caption or a lone «[» must not be swallowed
    text = re.sub(r"\[((?:[^\[\]\n]|\[[^\[\]\n]*\])+)\]\{\.ltr\}", r'<span class="ltr">\1</span>', text)
    p = subprocess.run(["pandoc", "-f", "markdown+fenced_divs+fenced_code_attributes+pipe_tables+footnotes+implicit_figures+header_attributes-tex_math_dollars-smart",
                        "-t", "html5", "--no-highlight", "--wrap=none"], input=text, capture_output=True, text=True, check=True)
    html = p.stdout
    # typed input ⟪…⟫ and placeholders ⟦…⟧ inside code, in blocks and inline
    html = html.replace("⟪", "<b>").replace("⟫", "</b>").replace("⟦", "<i>").replace("⟧", "</i>")
    # long listings may break across pages; listings a little wider than the page get a smaller face instead of wrapping
    def classify(m):
        body = m.group(3)
        width = max((len(html_module.unescape(re.sub(r"<[^>]+>", "", l))) for l in body.split("\n")), default=0)
        cls = [c for c, on in (("long", body.count("\n") > 38), ("wide", 54 < width <= 81), ("wider", 81 < width <= 93)) if on]
        attrs = f' class="{" ".join(cls)}"' if cls else ""
        # a line that must wrap may only break at a space, never after the hyphen of an option or file name.
        # A very long token is left breakable: unbreakable, it would stick out of the page, and Chromium
        # then shifts the margins of the whole book.
        body = re.sub(r"(<[^>]+>)|([^\s<>]*-[^\s<>]*)", lambda t: t.group(1) or (f'<span class="nb">{t.group(2)}</span>' if len(t.group(2)) <= 40 else t.group(2)), body)
        return f"<pre{attrs}{m.group(1)}>{m.group(2)}{body}"
    html = re.sub(r"<pre([^>]*)>(<code[^>]*>)((?:(?!</code>).)*)", classify, html, flags=re.S)
    # short inline code and Latin islands stay on one line, so «-y» or a file name is never cut at its hyphen
    def keep(part):
        def one(m):
            visible = re.sub(r"<[^>]+>", "", m.group(2))
            return f'<{m.group(1)} style="white-space:pre">{m.group(2)}</{m.group(1)}>' if len(visible) <= 30 else m.group(0)
        part = re.sub(r"<(code)>((?:(?!</code>).)*)</code>", one, part, flags=re.S)
        return re.sub(r'<(span) class="ltr">((?:(?!</?span).)*)</span>',
                      lambda m: f'<span class="ltr" style="white-space:nowrap">{m.group(2)}</span>' if len(re.sub(r"<[^>]+>", "", m.group(2))) <= 30 else m.group(0), part, flags=re.S)
    html = "".join(p if p.startswith("<pre") else keep(p) for p in re.split(r"(<pre.*?</pre>)", html, flags=re.S))
    return decorate(html)

BLANK = "<!-- blank page -->"
OPENS = r"\s*(<(?:div|section)[^>]*>\s*)*<h1"

PERSIAN = str.maketrans("0123456789", "۰۱۲۳۴۵۶۷۸۹")
def fa_num(x): return str(x).translate(PERSIAN)

def label_num(ident):
    """fig-3-1 -> ۳-۱"""
    return "-".join(fa_num(n) for n in ident.split("-")[1:])

def decorate(html):
    """Labels, ids and digits that pandoc cannot produce on its own."""
    html = html.replace("../../../assets/", "../assets/")          # templates/ sits next to assets/
    # tables: pandoc keeps «{#tbl-N-M}» inside the caption text
    html = re.sub(r"<table>\s*<caption>(.*?)\s*\{#(tbl-[\w-]+)\}</caption>",
                  lambda m: f'<table id="{m.group(2)}"><caption><span class="lbl">جدول {label_num(m.group(2))}:</span> {m.group(1)}</caption>',
                  html, flags=re.S)
    # a long table or sidebar may break across pages (the table repeats its header row);
    # kept whole it would leave most of the previous page empty
    html = re.sub(r"<table(?=[^>]*>(?:(?!</table>).)*</table>)([^>]*)>((?:(?!</table>).)*)</table>",
                  lambda m: f'<table{m.group(1)}{" class=long" if m.group(2).count("<tr") > 6 else ""}>{m.group(2)}</table>',
                  html, flags=re.S)
    html = re.sub(r'<(div|section)([^>]*) class="sidebar">((?:(?!</?(?:div|section)\b).)*)</\1>',
                  lambda m: f'<{m.group(1)}{m.group(2)} class="sidebar{" long" if len(re.sub(r"<[^>]+>", "", m.group(3))) > 700 else ""}">{m.group(3)}</{m.group(1)}>',
                  html, flags=re.S)
    # figures
    html = re.sub(r'(<figure id="(fig-[\w-]+)">.*?)<figcaption aria-hidden="true">(.*?)</figcaption>',
                  lambda m: f'{m.group(1)}<figcaption><span class="lbl">شکل {label_num(m.group(2))}:</span> {m.group(3)}</figcaption>',
                  html, flags=re.S)
    # code listings with a caption (first paragraph of the div)
    html = re.sub(r'(<div id="(lst-[\w-]+)" class="listing">\s*)<p>(.*?)</p>',
                  lambda m: f'{m.group(1)}<p class="cap"><span class="lbl">فهرست کد {label_num(m.group(2))}:</span> {m.group(3)}</p>',
                  html, flags=re.S)
    # footnote markers in Persian digits
    html = re.sub(r'(<a href="#fn\d+" class="footnote-ref"[^>]*><sup>)(\d+)(</sup>)', lambda m: m.group(1) + fa_num(m.group(2)) + m.group(3), html)
    return html

def paginate(htmls):
    """Units flow continuously.  Only a unit that opens with an <h1> (a chapter or a front-matter
    piece) starts a new page group: it begins on a recto page and carries its title as running header."""
    parts, page_css, name, k = [], [], "u000", 0
    for html in htmls:
        m = re.search(r"<h1[^>]*>(.*?)</h1>", html, re.S)
        starts = bool(m) and bool(re.match(OPENS, html))
        if html == BLANK:                                        # an empty verso before an opening page
            k += 1; name = f"u{k:03d}"
            page_css.append(f"@page {name}{{}}")
            parts.append(f'<div class="unit" style="page:{name}">&#160;</div>')
            continue
        if re.match(r'\s*<div class="bare ', html):              # title and rights pages: no header, no folio
            k += 1; name = f"u{k:03d}"
            page_css.append(f"@page {name}{{}}")
            parts.append(f'<div class="unit" style="page:{name}">{html}</div>')
            continue
        if starts or k == 0:
            k += 1; name = f"u{k:03d}"
            top = ""
            if m:
                title = re.sub(r"<[^>]+>", "", m.group(1)).replace("\\", "\\\\").replace('"', '\\"').strip()
                top = (f'@top-center{{content:"{title}";font-family:Vazirmatn;font-weight:500;'
                       f'font-size:8.5pt;color:#5d5f68}}')
            page_css.append(f'@page {name}{{{top}@bottom-center{{content:counter(page,persian);font-family:Vazirmatn;'
                            f'font-weight:500;font-size:9pt;color:#5d5f68}}}}')
            parts.append(f'<div class="unit chapter" style="page:{name}">{html}')
        else:
            parts.append(f'<div class="unit" style="page:{name}">{html}')
        parts[-1] += "</div>"
    return "\n".join(parts), "\n".join(page_css)

def main(out, files):
    render(out, [md_to_html(Path(f).read_text(encoding="utf-8")) for f in files])

def render(out, htmls):
    """HTML of every unit, in order -> PDF."""
    body, page_css = paginate(htmls)
    tpl = (BOOK / "templates/chapter.html").read_text(encoding="utf-8")
    html = tpl.replace("$title$", "How Linux Works — fa").replace("$body$", body).replace("</head>", f"<style>{page_css}</style></head>")
    tmp = BOOK / "templates" / "_build.html"          # next to book.css so relative URLs resolve
    tmp.write_text(html, encoding="utf-8")
    from playwright.sync_api import sync_playwright
    try:
        with sync_playwright() as pw:
            b = pw.chromium.launch(); pg = b.new_page()
            pg.goto(tmp.resolve().as_uri()); pg.evaluate("document.fonts.ready"); pg.wait_for_timeout(400)
            pg.pdf(path=str(out), prefer_css_page_size=True, print_background=True, display_header_footer=False)
            b.close()
    finally:
        tmp.unlink(missing_ok=True)
    print("wrote", out)

if __name__ == "__main__":
    if len(sys.argv) < 3: sys.exit(__doc__)
    main(sys.argv[1], sys.argv[2:])
