import json
import re
from pathlib import Path

pages = json.loads(Path("data/pages.json").read_text(encoding="utf-8"))

HEADER_RE = re.compile(
    r"^\s*(\d+\s+)?THE CONSTITUTION OF INDIA\s*$|^\s*\(Part [^)]*\)\s*$",
    re.M,
)
PRIVATE_USE_RE = re.compile(r"[\uf000-\uf8ff]")  # stray symbol characters from the PDF

def clean(text):
    text = PRIVATE_USE_RE.sub("", text)
    return HEADER_RE.sub("", text)

start = next(
    (i for i, p in enumerate(pages) if "Name and territory of the Union.—" in p["text"]),
    None,
)
if start is None:
    raise SystemExit("Could not find Article 1. Check the PDF text.")

full = ""
offsets = []
for p in pages[start:]:
    offsets.append((len(full), p["page"]))
    full += clean(p["text"]) + "\n"

def page_at(pos):
    page = offsets[0][1]
    for off, pg in offsets:
        if off <= pos:
            page = pg
        else:
            break
    return page

# No ^ anchor here: we test each line start ourselves with .match(full, pos)
ARTICLE_RE = re.compile(
    r"(?:\d{1,2}\s*(?=\[))?\[?(\d{1,3}[A-Z]{0,2})\.\s+(?:\d{1,2}\s*)?\[?\s*([A-Z].{0,250}?)\]?\.—",
    re.S,
)
FOOTNOTE_WORDS = re.compile(r"w\.e\.f|\bAct\b|Subs\.|Ins\.|ibid|Amendment\)")

def num(a):
    return int(re.match(r"\d+", a).group())

matches = []
last = 0
for line_start in re.finditer(r"(?m)^", full):
    m = ARTICLE_RE.match(full, line_start.start())
    if not m:
        continue
    title = m.group(2)
    if FOOTNOTE_WORDS.search(title) or "\n\n" in title:
        continue  # looks like a footnote, not an article
    n = num(m.group(1))
    if last <= n <= last + 25:
        matches.append((line_start.start(), m))
        last = n

# Article 395 is the last article; cap it so the Schedules aren't included
cut = next((i for i, (_, m) in enumerate(matches) if m.group(1) == "395"), None)
if cut is not None:
    matches = matches[: cut + 1]
    pos395 = matches[-1][0]
    s = re.search(r"SCHEDULE", full[pos395: pos395 + 1500])
    full_end = pos395 + (s.start() if s else 1500)
else:
    full_end = len(full)

chunks = []
for i, (pos, m) in enumerate(matches):
    end = matches[i + 1][0] if i + 1 < len(matches) else full_end
    chunks.append({
        "id": f"chunk-{i}",
        "article": m.group(1),
        "title": " ".join(m.group(2).split()),
        "page": page_at(pos),
        "text": full[pos:end].strip(),
    })

Path("data/chunks.json").write_text(
    json.dumps(chunks, ensure_ascii=False, indent=2), encoding="utf-8"
)

# ---- Sanity checks ----
print(f"Total chunks: {len(chunks)}")

found = {c["article"] for c in chunks}
missing = [n for n in range(1, 396) if str(n) not in found]
print(f"Missing plain article numbers ({len(missing)}): {missing}")

repealed = {31, 238, 242, 259, 272, 278, 291, 306, 314, 362} | set(range(379, 392))
unexpected = [n for n in missing if n not in repealed]
print(f"Missing but should exist ({len(unexpected)}): {unexpected}")

print("\nLongest chunks:")
for c in sorted(chunks, key=lambda c: len(c["text"]), reverse=True)[:5]:
    print(f"  Article {c['article']} - {len(c['text'])} chars")

# Diagnostics for articles the number pattern couldn't find
keywords = {
    334: "Reservation of seats and special representation",
    338: "National Commission for Scheduled Castes",
    368: "Power of Parliament to amend the Constitution",
}
print("\nDiagnostics:")
for n, kw in keywords.items():
    if n in missing:
        i = full.find(kw)
        if i == -1:
            print(f"  {n}: title text not found")
        else:
            print(f"  {n}: {repr(full[max(0, i - 40): i + 120])}")
for n in unexpected:
    if n not in keywords:
        m = re.search(rf"(?m)^[^\n]{{0,8}}\b{n}\.\s", full)
        ctx = repr(full[m.start(): m.start() + 140]) if m else "not found"
        print(f"  {n}: {ctx}")