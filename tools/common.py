"""Shared helpers for the project tools."""
import hashlib, json, os, re, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OPS = ROOT / "ops"
BOOK = ROOT / "book"

def load_yaml(p):
    import yaml
    with open(p, encoding="utf-8") as f:
        return yaml.safe_load(f)

def load_json(p):
    with open(p, encoding="utf-8") as f:
        return json.load(f)

def write_atomic(path, text, binary=False):
    """Write to a temp file in the same directory, then rename into place.
    A reader never sees a half-written file."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    mode = "wb" if binary else "w"
    with open(tmp, mode, **({} if binary else {"encoding": "utf-8", "newline": "\n"})) as f:
        f.write(text)
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, path)

def write_json_atomic(path, obj):
    write_atomic(path, json.dumps(obj, ensure_ascii=False, indent=2) + "\n")

def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()

TRACKED_DIRS = ["book", "tools", "ops", "tests", "docs", ".github"]
TRACKED_TOP = ["README.md", "README.en.md", "CHANGELOG.md", "CITATION.cff", "CODE_OF_CONDUCT.md", "CONTRIBUTING.md", "LICENSE",
               "Makefile", "requirements.txt", ".gitignore", ".gitattributes", ".editorconfig"]
SKIP_PARTS = {"__pycache__", ".git", "dist", "build", "tmp", ".cache"}
SKIP_FILES = {"STATE.json"}  # the state file stores the hashes, so it cannot hash itself

def tracked_files():
    out = []
    for d in TRACKED_DIRS:
        for p in sorted((ROOT / d).rglob("*")):
            if p.is_file() and not (set(p.relative_to(ROOT).parts) & SKIP_PARTS) \
               and p.name not in SKIP_FILES and not p.name.endswith((".tmp", ".bak", ".pyc", ".DS_Store")):
                out.append(p)
    for t in TRACKED_TOP:
        p = ROOT / t
        if p.exists():
            out.append(p)
    return out

def rel(p):
    return str(Path(p).resolve().relative_to(ROOT)).replace(os.sep, "/")
