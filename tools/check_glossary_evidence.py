#!/usr/bin/env python3
"""List glossary entries whose Persian equivalent has no recorded validation evidence.
usage: check_glossary_evidence.py [--strict]     (--strict: exit 1 if a locked entry lacks evidence)"""
import sys
from common import BOOK, load_yaml

NEED = ("verified", "candidates", "rationale")

def main(strict):
    terms = load_yaml(BOOK / "glossary/glossary.yaml")["terms"]
    missing = {"locked": [], "provisional": []}
    for t in terms:
        if t.get("keep_english"): continue
        if not all(t.get(k) for k in NEED):
            missing[t.get("status", "provisional")].append(t["en"])
    for st, names in missing.items():
        print(f"{st}: {len(names)} entr{'y' if len(names) == 1 else 'ies'} without evidence" + (": " + ", ".join(names) if names else ""))
    return 1 if strict and missing["locked"] else 0

if __name__ == "__main__":
    sys.exit(main("--strict" in sys.argv))
