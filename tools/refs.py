#!/usr/bin/env python3
"""Cross-references and page numbers for the assembled book.

* [[sec:…]] [[ch:…]] [[fig:…]] [[tbl:…]] [[lst:…]] become linked Persian numbers.
* Ids are made unique across units.
* [[pg:N]] in the index (N = printed page of the English edition) is mapped to the
  Persian block that translates that source page: the English unit carries the page
  markers and both units have the same blocks.  Among the blocks of the page the one
  that mentions the entry wins; otherwise the block that opens the page.
Page numbers themselves come from the PDF's named destinations (see assemble.py)."""
import json, difflib, html as htmllib, re
from common import *
from build_pdf import md_to_html, fa_num

OFFSET = 24                                   # PDF page of the source = printed page + 24
BLOCK = re.compile(r"<!-- p:(\d+) -->|<(p|li|pre|h[1-6]|tr|figure)\b[^>]*>(?:\s*<t[dh]\b[^>]*>)?")
XREF = re.compile(r"\[\[(sec|ch|fig|tbl|lst):([\w.-]+)\]\]")
PG = r"\[\[pg:(\d+)\]\]"
RUN = re.compile(PG + r"(?:–" + PG + r")?(?:، " + PG + r"(?:–" + PG + r")?)*")
STOP = {"های", "برای", "در", "از", "به", "با", "نیز", "همچنین", "دیگر", "روی"}

# ---------- identifiers and cross-references ----------

def number(kind, value):
    return fa_num(value.replace(".", "٫"))

def unique_ids(htmls, names):
    seen = set()
    for i, h in enumerate(htmls):
        def one(m):
            ident = m.group(1)
            if ident not in seen:
                seen.add(ident); return m.group(0)
            continued = ident.startswith("tbl-") and "(ادامه)" in h[m.end():m.end() + 300]
            if re.match(r"(sec|ch|fig|tbl|lst)-", ident) and not continued:
                sys.exit(f"duplicate id {ident} in {names[i]}")
            return f' id="{ident}-u{i}"'       # automatic ids and continued tables
        htmls[i] = re.sub(r' id="([^"]+)"', one, h)
    return seen

def cross_references(htmls, names, ids):
    for i, h in enumerate(htmls):
        def one(m):
            kind, value = m.groups()
            target = f"{kind}-{value.replace('.', '-')}"
            if target not in ids:
                sys.exit(f"{names[i]}: reference {m.group(0)} has no target")
            return f'<a class="xref" href="#{target}">{number(kind, value)}</a>'
        htmls[i] = XREF.sub(one, h)
        left = re.search(r"\[\[(?!pg:)\w+:[^\]]*\]\]", htmls[i])
        if left:
            sys.exit(f"{names[i]}: unresolved token {left.group(0)}")

# ---------- source pages -> Persian blocks ----------

def norm(s):
    s = htmllib.unescape(re.sub(r"<[^>]+>", " ", s))
    return s.replace("\u200c", "").replace("\u0654", "").replace("ي", "ی").replace("ك", "ک").lower()

PAGEMAP = BOOK / "meta/pagemap.json"

def saved_map():
    return json.loads(PAGEMAP.read_text(encoding="utf-8"))

class PageMap:
    """Blocks of every translated unit, grouped by the source page they translate."""
    def __init__(self, htmls, files):
        self.blocks = []                       # [unit, position of the anchor, text]
        self.pages = {}                        # printed source page -> block numbers
        self.recorded = {}                     # unit -> source page of each translated block
        current = None
        fa_root = BOOK / "src/fa"
        for i, f in enumerate(files):
            f = Path(f)
            if fa_root not in f.parents or f.name == "index.md": continue
            unit = f.relative_to(fa_root).as_posix()
            source = BOOK / "src/en" / unit
            fa = [m for m in BLOCK.finditer(htmls[i]) if m.group(2)]
            if not source.exists():                  # use the map recorded from the source
                recorded = saved_map()[unit]
                self.add(i, htmls[i], fa, {k: recorded[min(k, len(recorded) - 1)] for k in range(len(fa))}, None)
                continue
            en, pages = [], []
            for m in BLOCK.finditer(md_to_html(source.read_text(encoding="utf-8"))):
                if m.group(1):
                    current = int(m.group(1)) - OFFSET
                else:
                    en.append(m.group(2)); pages.append(current)
            page_of = {}
            matcher = difflib.SequenceMatcher(None, en, [m.group(2) for m in fa], autojunk=False)
            for _, a1, a2, b1, b2 in matcher.get_opcodes():
                for k in range(b1, b2):
                    a = min(a1 + k - b1, max(a2 - 1, a1), len(en) - 1)
                    page_of[k] = pages[a] if en else current
            self.add(i, htmls[i], fa, page_of, current)
            self.recorded[unit] = [page_of.get(k, current) for k in range(len(fa))]
        self.pages.pop(None, None)

    def add(self, i, h, fa, page_of, default):
        for k, m in enumerate(fa):
            end = fa[k + 1].start() if k + 1 < len(fa) else len(h)
            self.pages.setdefault(page_of.get(k, default), []).append(len(self.blocks))
            self.blocks.append([i, m.end(), norm(h[m.end():end])])

    def find(self, page, needles, last=False):
        """Block number for a printed source page; needles = [(word, weight)]."""
        here = self.pages.get(page)
        if not here:
            earlier = [p for p in self.pages if p < page]
            if not earlier: sys.exit(f"index page {page} precedes the text")
            return self.pages[max(earlier)][-1]
        # the paragraph that runs over from the previous page also belongs to this one
        candidates = ([here[0] - 1] if here[0] else []) + here
        score = {b: sum(w for n, w in needles if n in self.blocks[b][2]) for b in candidates}
        best = max(score[b] for b in here)
        if score[candidates[0]] > best:
            return candidates[0]
        if not best:
            return here[-1] if last else here[0]
        hits = [b for b in here if score[b] == best]
        return hits[-1] if last else hits[0]

    def anchor(self, htmls, used):
        """Give every block the index points to an id (the element's own, if it has one).
        Returns {block: id}.  An id on the element is kept by the PDF writer as a named
        destination far more reliably than an empty inline anchor."""
        names = {}
        for b in sorted(used, reverse=True):
            unit, pos, _ = self.blocks[b]
            h = htmls[unit]
            start = h.rfind("<", 0, len(h[:pos].rstrip()))      # the opening tag (the cell, for a row)
            own = re.search(r' id="([^"]+)"', h[start:pos])
            if own:
                names[b] = own.group(1)
            else:
                end = h.index(">", start)
                names[b] = f"pgb-{b}"
                htmls[unit] = h[:end] + f' id="pgb-{b}"' + h[end:]
        return names

# ---------- the index ----------

def words(entry):
    text = re.sub(r"\]\{\.ltr\}|[\[\]`*\\()«»،.]", " ", entry)
    text = norm(re.split(r" نک ", text)[0])
    return [w for w in text.split() if (len(w) > 2 or w.isascii() and len(w) > 1) and w not in STOP]

def index_runs(markdown):
    """Yield (line number, match, needles) for every list of page tokens."""
    main = []
    for n, line in enumerate(markdown.split("\n")):
        item = re.match(r"( *)\* (.*)", line)
        if not item: continue
        head = re.split(r"\[\[pg:", item.group(2))[0]
        own = words(head)
        if not item.group(1): main = own
        needles = [(w, 3) for w in own] + ([(w, 1) for w in main] if item.group(1) else [])
        # a path is often mentioned by its last component alone (fstab for /etc/fstab)
        needles += [(w.rstrip("/").rsplit("/", 1)[1], 1) for w, _ in needles if "/" in w.strip("/")]
        for m in RUN.finditer(line):
            yield n, m, needles

def plan_index(markdown, pagemap):
    """{line: [(match span, [(first block, last block)])]}"""
    plan = {}
    for n, m, needles in index_runs(markdown):
        refs = []
        for first, last in re.findall(PG + r"(?:–" + PG + r")?", m.group(0)):
            a = pagemap.find(int(first), needles)
            b = pagemap.find(int(last), needles, last=True) if last else a
            refs.append((a, max(a, b)))
        plan.setdefault(n, []).append((m.span(), refs))
    return plan

def merge(refs, page_of):
    """Turn block pairs into sorted page ranges; equal and overlapping ones join."""
    spans = sorted((page_of(a), page_of(b), a, b) for a, b in refs)
    out = []
    for p1, p2, a, b in spans:
        if out and (p1 <= out[-1][1] or (p1 == out[-1][1] + 1 and p2 > p1 and out[-1][1] > out[-1][0])):
            if p2 > out[-1][1]: out[-1][1], out[-1][3] = p2, b
        else:
            out.append([p1, p2, a, b])
    return out

def render_index(markdown, plan, names, pages=None):
    """pages = {block: page}; without it, draft every number as a placeholder."""
    def link(block, page):
        return f'<a class="pgref" href="#{names[block]}">{fa_num(page) if page else "۰۰۰"}</a>'
    lines = markdown.split("\n")
    for n, runs in plan.items():
        for (start, end), refs in reversed(runs):
            if pages is None:
                items = [link(a, 0) + ("–" + link(b, 0) if b != a else "") for a, b in refs]
            else:
                items = [link(a, p1) + ("–" + link(b, p2) if p2 != p1 else "")
                         for p1, p2, a, b in merge(refs, pages.__getitem__)]
            lines[n] = lines[n][:start] + "، ".join(items) + lines[n][end:]
    return "\n".join(lines)
