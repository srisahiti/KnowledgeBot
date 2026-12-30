import sys
from collections import defaultdict

import fitz

page_no = int(sys.argv[1]) if len(sys.argv) > 1 else 259
doc = fitz.open("data/constitution_of_india.pdf")
page = doc[page_no - 1]

sizes = defaultdict(list)
for block in page.get_text("dict")["blocks"]:
    for line in block.get("lines", []):
        for span in line["spans"]:
            t = span["text"].strip()
            if t:
                sizes[round(span["size"], 1)].append(t)

for size in sorted(sizes, reverse=True):
    joined = " ".join(sizes[size])
    print(f"size {size}: {len(joined)} chars | {joined[:120]!r}")