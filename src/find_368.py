import json
from pathlib import Path

chunks = json.loads(Path("data/chunks.json").read_text(encoding="utf-8"))
pages = json.loads(Path("data/pages.json").read_text(encoding="utf-8"))

c = next(c for c in chunks if c["article"] == "367")
text = c["text"]
pos = text.find("Nothing in article 13")
if pos == -1:
    pos = 3300
print("Chunk 367 length:", len(text), "| 'Nothing in article 13' at:", pos)

print("\n=== MIDDLE OF CHUNK 367 (should contain Article 368's heading) ===")
print(repr(text[max(0, pos - 2600):pos]))

print("\n=== Lines mentioning 368 or its title, PDF pages 256-261 ===")
for p in pages:
    if 256 <= p["page"] <= 261:
        for line in p["text"].split("\n"):
            if "368" in line or "Power of Parliament" in line or "procedure" in line.lower():
                print(f"page {p['page']}: {line!r}")