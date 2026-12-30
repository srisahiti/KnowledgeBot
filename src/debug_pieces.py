import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent))
from retrieve import retrieve

PATTERN = re.compile(r"attains\s+the\s+age|sixty\W*five|sixty\W*two", re.I)


def split_text(text, size=1200, overlap=200):
    if len(text) <= size:
        return [text]
    parts, i = [], 0
    while i < len(text):
        parts.append(text[i:i + size])
        if i + size >= len(text):
            break
        i += size - overlap
    return parts


chunks = json.loads((ROOT / "data" / "chunks.json").read_text(encoding="utf-8"))
for art in ["124", "217"]:
    c = next(c for c in chunks if c["article"] == art)
    parts = split_text(c["text"])
    print(f"Article {art}: {len(c['text'])} chars -> {len(parts)} pieces")
    for j, part in enumerate(parts):
        flag = "  <-- age clause" if PATTERN.search(part) else ""
        print(f"   piece {j}: starts {part[:50]!r}{flag}")

print("\nTop 10 pieces for the retirement question:")
q = "At what age does a Supreme Court judge retire?"
for i, p in enumerate(retrieve(q, k=10), start=1):
    flag = "  <-- has age text" if PATTERN.search(p["text"]) else ""
    print(f"{i:>2}. Article {p['article']}{flag}")