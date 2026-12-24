#!/usr/bin/env python3
"""Source integrity, statistics and the readable glossary.
usage: book.py verify [--update] | stats | glossary"""
import hashlib, json, re, sys
from common import *

MANIFEST = BOOK / "MANIFEST.json"

def sources():
    return sorted([*(BOOK / "src/fa").rglob("*.md"), *(BOOK / "front").glob("*.md")])

def digest():
    return {rel(p): hashlib.sha256(p.read_bytes()).hexdigest() for p in sources()}

def terms():
    return load_yaml(BOOK / "glossary/glossary.yaml")["terms"]

def verify(update):
    if update:
        write_atomic(MANIFEST, json.dumps(digest(), indent=1) + "\n")
    errors = []
    recorded = json.loads(MANIFEST.read_text(encoding="utf-8"))
    current = digest()
    errors += [f"changed or unlisted: {k}" for k in sorted(set(recorded) | set(current)) if recorded.get(k) != current.get(k)]
    for p in (BOOK / "src/fa").rglob("*.md"):
        for target in re.findall(r"!\[.*\]\(([^)]+\.svg)\)", p.read_text(encoding="utf-8")):
            if not (p.parent / target).exists():
                errors.append(f"{rel(p)}: missing figure {target}")
    names = [t["en"] for t in terms()]
    errors += [f"duplicate glossary term: {n}" for n in sorted({n for n in names if names.count(n) > 1})]
    for e in errors:
        print("ERROR", e)
    print(f"source: {len(current)} files, {len(errors)} error(s)")
    return 1 if errors else 0

def stats():
    text = "".join(p.read_text(encoding="utf-8") for p in (BOOK / "src/fa").rglob("*.md"))
    print("units:", len(list((BOOK / "src/fa").rglob("*.md"))))
    print("figures:", len(set(re.findall(r"#(fig-[\d-]+)", text))))
    print("tables:", len(set(re.findall(r"#(tbl-[\d-]+)", text))))
    print("glossary terms:", len(terms()))

def glossary():
    cell = lambda s: str(s).replace("[", "").replace("]{.ltr}", "").replace("|", "\\|")
    rows = [f"| {cell(t['en'])} | {cell(t['fa'])} |" for t in sorted(terms(), key=lambda t: t["en"].lower())]
    write_atomic(ROOT / "docs/glossary.md", "# واژه‌نامهٔ انگلیسی ← فارسی\n\n"
                 f"{len(rows)} اصطلاح. منبع: `book/glossary/glossary.yaml`.\n\n| English | فارسی |\n|---|---|\n" + "\n".join(rows) + "\n")

if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else ""
    if cmd == "verify": sys.exit(verify("--update" in sys.argv))
    elif cmd == "stats": stats()
    elif cmd == "glossary": glossary()
    else: sys.exit(__doc__)
