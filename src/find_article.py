import json
import re
import sys
from pathlib import Path

pages = json.loads(Path("data/pages.json").read_text(encoding="utf-8"))
phrase = " ".join(sys.argv[1:]) or "Power of Parliament to amend the Constitution"

# Allow any whitespace/line breaks between the words
pattern = re.compile(r"\s+".join(map(re.escape, phrase.split())), re.I)

found = 0
for p in pages:
    for m in pattern.finditer(p["text"]):
        found += 1
        s = max(0, m.start() - 80)
        print(f"--- PDF page {p['page']} ---")
        print(repr(p["text"][s : m.end() + 120]))
print(f"\n{found} match(es)")

# Which articles around 368 did chunking keep?
chunks = json.loads(Path("data/chunks.json").read_text(encoding="utf-8"))
near = [c["article"] for c in chunks if 363 <= int(re.match(r"\d+", c["article"]).group()) <= 372]
print("Chunked articles from 363 to 372:", near)