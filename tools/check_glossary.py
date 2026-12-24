#!/usr/bin/env python3
"""Compare an English unit with its Persian translation against the glossary.
usage: check_glossary.py EN.md FA.md"""
import re, sys
from pathlib import Path
from common import BOOK, load_yaml

def prose_only(t):
    t = re.sub(r"```.*?```", " ", t, flags=re.S); t = re.sub(r"`[^`\n]*`", " ", t)
    return re.sub(r"\[([^\[\]\n]*)\]\{\.ltr\}", r"\1", t)      # the isolation markup is not part of a term

def main(en, fa):
    g = load_yaml(BOOK / "glossary/glossary.yaml")["terms"]
    E = prose_only(Path(en).read_text(encoding="utf-8")); F = prose_only(Path(fa).read_text(encoding="utf-8"))
    problems = 0
    # bibliography entries are titles and imprints kept in Latin (style guide), not running prose
    if E.lstrip().startswith("# Bibliography"):
        print("glossary: consistent"); return 0
    for t in g:
        if t.get("status") not in ("locked",) or t.get("keep_english"): continue
        Et = E
        for ex in t.get("exempt_en", []): Et = re.sub(ex, " ", Et, flags=re.I)
        if not re.search(r"(?<![\w-])" + re.escape(t["en"]) + r"(?![\w-])", Et, re.I): continue
        fas = [prose_only(v) for v in [t["fa"]] + t.get("variants_ok", [])]
        if not any(v in F for v in fas):
            problems += 1; print(f"MISSING  «{t['en']}» → «{t['fa']}» در ترجمه دیده نشد")
        for bad in t.get("avoid", []):
            if bad in F:
                problems += 1; print(f"AVOID    «{bad}» ممنوع است؛ برابر مصوب: «{t['fa']}» ({t['en']})")
    print("glossary: consistent" if not problems else f"glossary: {problems} issue(s)")
    return 1 if problems else 0

if __name__ == "__main__":
    sys.exit(main(*sys.argv[1:3]))
