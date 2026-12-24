#!/usr/bin/env python3
"""Structural comparison of an English source unit and its Persian translation.
A translated unit may enter book/src/fa/ only when this exits 0.
usage: validate_unit.py EN.md FA.md"""
import re, sys
from collections import Counter
from pathlib import Path

FENCE = re.compile(r"^(```+|~~~+)(.*)$")
PLACEHOLDERS = re.compile(r"TODO|FIXME|<<PARTIAL>>|TRANSLATE_ME|\.\.\.\[?ادامه", re.I)
XREF = re.compile(r"\[\[[a-z]+:[^\]]+\]\]")

def parse(text):
    blocks = {"code": [], "para": 0, "list_items": 0, "headings": [], "divs": [], "figs": [],
              "tables": 0, "footnotes": []}
    lines = text.split("\n"); i = 0; buf = []; in_code = None; code = []
    def flush():
        nonlocal buf
        if buf:
            first = buf[0]
            if re.match(r"^\s*([-*+]|\d+[.)])\s", first):
                blocks["list_items"] += sum(1 for b in buf if re.match(r"^\s*([-*+]|\d+[.)])\s", b))
            elif first.startswith("|"):
                blocks["tables"] += 1
            elif first.startswith(":::") or re.match(r"^\[\^[^\]]+\]:", first):
                pass
            elif not first.startswith("#"):
                blocks["para"] += 1
            buf = []
    for line in lines:
        m = FENCE.match(line)
        if in_code is not None:
            if m and m.group(1).startswith(in_code[0]) and not m.group(2).strip():
                blocks["code"].append("\n".join(code)); in_code = None; code = []
            else:
                code.append(line)
            continue
        if m:
            flush(); in_code = m.group(1)
            continue
        if not line.strip(): flush(); continue
        h = re.match(r"^(#{1,6})\s+.*?\{#([^}\s]+)[^}]*\}\s*$", line)
        if h: flush(); blocks["headings"].append((len(h.group(1)), h.group(2))); continue
        if line.startswith("#"): flush(); blocks["headings"].append((len(line) - len(line.lstrip("#")), None)); continue
        d = re.match(r"^:::\s*\{?\.?([a-z-]+)", line)
        if d: flush(); blocks["divs"].append(d.group(1)); continue
        if line.strip() == ":::": flush(); continue
        f = re.search(r"!\[.*?\]\(.*?\)\{[^}]*#([^}\s]+)", line)
        if f: blocks["figs"].append(f.group(1))
        fn = re.match(r"^\[\^([^\]]+)\]:", line)
        if fn: blocks["footnotes"].append(fn.group(1))
        buf.append(line)
    if in_code is not None: blocks["unclosed_code"] = True
    flush()
    return blocks

def inline_code(text):
    t = re.sub(r"```.*?```", " ", text, flags=re.S); t = re.sub(r"~~~.*?~~~", " ", t, flags=re.S)
    return Counter(re.findall(r"`([^`\n]+)`", t))

def main(en_path, fa_path):
    en = Path(en_path).read_text(encoding="utf-8"); fa = Path(fa_path).read_text(encoding="utf-8")
    PAGE_MARK = re.compile(r"^[ \t]*<!-- p:\d+ -->[ \t]*\n", re.M)   # page markers exist only in the source text
    en = PAGE_MARK.sub("", en); fa = PAGE_MARK.sub("", fa)
    E, F = parse(en), parse(fa); err = []
    if F.get("unclosed_code") or E.get("unclosed_code"): err.append("بلوک کد بسته‌نشده")
    if E["headings"] != F["headings"]: err.append(f"تیترها/شناسه‌ها یکسان نیست: {E['headings']} ≠ {F['headings']}")
    if E["code"] != F["code"]:
        n = min(len(E["code"]), len(F["code"]))
        bad = next((i for i in range(n) if E["code"][i] != F["code"][i]), None)
        err.append(f"بلوک‌های کد یکسان نیست (EN={len(E['code'])}, FA={len(F['code'])}, اولین مغایرت: {bad})")
    if inline_code(en) != inline_code(fa):
        d = (inline_code(en) - inline_code(fa)) + (inline_code(fa) - inline_code(en))
        err.append(f"کد درون‌خطی یکسان نیست: {list(d)[:6]}")
    for k, name in (("divs", "جعبه‌های یادداشت/هشدار"), ("figs", "شکل‌ها"), ("footnotes", "پاورقی‌ها")):
        if E[k] != F[k]: err.append(f"{name} یکسان نیست: {E[k]} ≠ {F[k]}")
    for k, name in (("para", "بندها"), ("list_items", "آیتم‌های فهرست"), ("tables", "جدول‌ها")):
        if E[k] != F[k]: err.append(f"شمار {name} برابر نیست: EN={E[k]} FA={F[k]}")
    if Counter(XREF.findall(en)) != Counter(XREF.findall(fa)): err.append("ارجاع‌های [[...]] یکسان نیست")
    if PLACEHOLDERS.search(fa): err.append("نشانهٔ ناتمام (TODO/PARTIAL/…) در ترجمه هست")
    # the bibliography keeps author names, titles and imprints in Latin by design (style guide), so the
    # Latin-dominance and length-ratio heuristics do not apply to it; every structural check above still does
    if en.lstrip().startswith("# Bibliography"):
        for e in err: print("ERROR:", e)
        print("unit: OK" if not err else f"unit: {len(err)} error(s)")
        return 1 if err else 0
    # untranslated-paragraph heuristic
    stripped = re.sub(r"```.*?```", " ", fa, flags=re.S)
    for para in re.split(r"\n\s*\n", stripped):
        p = re.sub(r"`[^`]*`|\[\[.*?\]\]|!\[.*?\]\(.*?\)|\{[^}]*\}", " ", para)
        lat = len(re.findall(r"[A-Za-z]", p)); per = len(re.findall(r"[\u0600-\u06FF]", p))
        if lat > 60 and lat > 2 * per and not para.lstrip().startswith(("#", "|", ":::")):
            err.append("بند ترجمه‌نشده (غلبهٔ حروف لاتین): " + para.strip()[:70])
    # length sanity (completeness proxy)
    ew = len(re.findall(r"[A-Za-z]+", re.sub(r"```.*?```|`[^`]*`", " ", en, flags=re.S)))
    fw = len(re.findall(r"[\u0600-\u06FF]+", re.sub(r"```.*?```|`[^`]*`", " ", fa, flags=re.S)))
    if ew > 80 and not (0.7 <= fw / ew <= 1.9): err.append(f"نسبت طول مشکوک (واژهٔ فارسی/انگلیسی = {fw}/{ew})")
    for e in err: print("ERROR:", e)
    print("unit: OK" if not err else f"unit: {len(err)} error(s)")
    return 1 if err else 0

if __name__ == "__main__":
    sys.exit(main(*sys.argv[1:3]))
