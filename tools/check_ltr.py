#!/usr/bin/env python3
"""Every Latin run in Persian running text must be code or an LTR span.
usage: check_ltr.py [--fix] [FA.md ...]
Parenthesised English equivalents, link targets, attributes, cross-reference
tokens, the index and the bibliography are left alone."""
import re, sys
from pathlib import Path
from common import BOOK, write_atomic

PROTECT = re.compile(
    r"(?ms)^[ \t]*(```+|~~~+)[^\n]*\n.*?^[ \t]*\1[ \t]*$"      # fenced code
    r"|<!--.*?-->|`[^`\n]*`"
    r"|\[(?:[^\[\]\n]|\[[^\[\]\n]*\])+\]\{\.(?:ltr|rtl)\}"     # spans already isolated
    r"|\[\[[a-z]+:[^\]\n]+\]\]|\[\^[^\]\n]+\]"
    r"|\]\([^)\n]*\)|\{[#.][^}\n]*\}|<[^>\n]+>"
    r"|\((?:[^()\u0600-\u06ff\n]|\([^()\u0600-\u06ff\n]*\))*\)"  # (English term)
    r"|^[ \t]*:::.*$|^Table:(?=\s)"
)
WORD = r"[A-Za-z0-9_](?:[A-Za-z0-9_./’'&\-]*[A-Za-z0-9_+#])?"
RUN = re.compile(rf"(?<![A-Za-z0-9_\\]){WORD}(?:[ \u2013]{WORD})*")

def scan(text):
    """[(start, end)] of bare Latin runs."""
    shadow = PROTECT.sub(lambda m: "\x00" * len(m.group(0)), text)
    shadow = re.sub(r"(?m)^([ \t]*)\d+[.)](?=\s)", lambda m: "\x00" * len(m.group(0)), shadow)
    return [m.span() for m in RUN.finditer(shadow) if re.search("[A-Za-z]", m.group(0))]

def main():
    fix = "--fix" in sys.argv
    paths = [Path(a) for a in sys.argv[1:] if a != "--fix"] or sorted((BOOK / "src/fa").rglob("*.md"))
    total = 0
    for p in paths:
        if p.name in ("index.md", "bibliography.md"):
            continue
        text = p.read_text(encoding="utf-8")
        spans = scan(text)
        total += len(spans)
        if fix and spans:
            for a, b in reversed(spans):
                text = f"{text[:a]}[{text[a:b]}]{{.ltr}}{text[b:]}"
            write_atomic(p, text)
        elif spans:
            for a, b in spans:
                print(f"{p}:{text.count(chr(10), 0, a) + 1}: {text[a:b]}")
    print(f"ltr: {total} bare run(s){' wrapped' if fix else ''}")
    return 0 if fix or not total else 1

if __name__ == "__main__":
    sys.exit(main())
