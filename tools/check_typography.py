#!/usr/bin/env python3
"""Persian typography and phrasing checks on translated Markdown.
Code blocks, inline code and LTR spans ({dir=ltr}/<bdi>) are ignored."""
import re, sys
from pathlib import Path
from common import ROOT, BOOK, load_yaml

AR_KAF_YEH = re.compile("[\u0643\u064A\u0649]")          # Arabic ك ي ى
LATIN_DIGIT = re.compile(r"[0-9]")
SPACE_BEFORE_PUNCT = re.compile(r"\s[،؛؟.!:](?!\w)")
LATIN_PUNCT_IN_FA = re.compile(r"[\u0600-\u06FF][,;?]")
MI_SPACE = re.compile(r"(?<![\u0600-\u06FF])(نمی|می) (?=[\u0600-\u06FF])")
HA_SPACE = re.compile(r"(?<=[\u0600-\u06FF]) (ها|های|هایی|ترین|تری)(?![\u0600-\u06FF])")
DOUBLE_SPACE = re.compile(r"(?<=\S)  +(?=\S)")
QUOTES = re.compile(r'"[^"\n]*[\u0600-\u06FF][^"\n]*"')

PH = "\uFFFC"   # placeholder for removed LTR/code content: keeps the surrounding spaces intact

def strip_ltr(text):
    text = re.sub(r"```.*?```", PH, text, flags=re.S)
    text = re.sub(r"~~~.*?~~~", PH, text, flags=re.S)
    text = re.sub(r"`[^`\n]*`", PH, text)
    text = re.sub(r"\[\[[a-z]+:[^\]]+\]\]", PH, text)               # cross-reference tokens
    text = re.sub(r"\[\^[^\]\s]+\]", PH, text)                       # footnote references and labels
    text = re.sub(r"(?m)^(\s*)\d+[.)](?=\s)", r"\1", text)             # ordered-list markers (shown in Persian digits by the template)
    text = re.sub(r"\[([^\]]*)\]\{\.ltr\}", PH, text)                # inline LTR span
    text = re.sub(r"\(([A-Za-z0-9 ./:_+\-—–,'’\"=#*]+)\)", PH, text)  # (English term) after first use
    text = re.sub(r"<[^>]+>", PH, text)
    text = re.sub(r"\{#[^}]*\}", "", text)
    text = re.sub(r"\]\([^)]*\)", "]", text)                          # link/image targets
    return text

def check(path, banned):
    raw = Path(path).read_text(encoding="utf-8")
    body = strip_ltr(raw)
    issues = []
    for ln, line in enumerate(body.splitlines(), 1):
        if not re.search(r"[\u0600-\u06FF]", line): continue
        for rx, msg in [(AR_KAF_YEH, "حرف عربی (ك/ي/ى) به‌جای ک/ی"),
                        (LATIN_DIGIT, "رقم لاتین در متن فارسی (از ارقام فارسی استفاده شود)"),
                        (SPACE_BEFORE_PUNCT, "فاصله پیش از نشانهٔ سجاوندی"),
                        (LATIN_PUNCT_IN_FA, "نشانهٔ لاتین (, ; ?) در متن فارسی"),
                        (MI_SPACE, "«می/نمی» باید با نیم‌فاصله به فعل بچسبد"),
                        (HA_SPACE, "پسوند (ها/های/ترین/تر) باید با نیم‌فاصله بچسبد"),
                        (DOUBLE_SPACE, "فاصلهٔ دوگانه"),
                        (QUOTES, "گیومهٔ لاتین؛ از «» استفاده شود")]:
            m = rx.search(line)
            if m: issues.append((ln, msg, line.strip()[:90]))
        for pat, msg in banned:
            if re.search(pat, line): issues.append((ln, "الگوی ممنوع: " + msg, line.strip()[:90]))
    return issues

def main(paths):
    cfg = load_yaml(BOOK / "style/banned-patterns.yaml")
    banned = [(b["pattern"], b["why"]) for b in cfg["patterns"]]
    total = 0
    for p in paths:
        for ln, msg, ctx in check(p, banned):
            total += 1; print(f"{p}:{ln}: {msg}\n    {ctx}")
    print("typography: clean" if not total else f"typography: {total} issue(s)")
    return 1 if total else 0

if __name__ == "__main__":
    sys.exit(main(sys.argv[1:] or [str(p) for p in (BOOK / "src/fa").rglob("*.md")]))
