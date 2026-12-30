import json
from pathlib import Path

import fitz  # PyMuPDF

PDF_PATH = "data/constitution_of_india.pdf"
OUT_PATH = "data/pages.json"

# Body text in this PDF is size 14 or larger. Footnote text is 12.5 or smaller,
# footnote numbers 12.3, and the little superscript markers are 9 to 9.5.
MIN_BODY_SIZE = 13.0

doc = fitz.open(PDF_PATH)
pages = []
total_chars = 0
removed_chars = 0

for i, page in enumerate(doc, start=1):
    lines = []
    for block in page.get_text("dict")["blocks"]:
        for line in block.get("lines", []):
            everything = "".join(s["text"] for s in line["spans"])
            kept = "".join(s["text"] for s in line["spans"] if s["size"] >= MIN_BODY_SIZE)
            total_chars += len(everything)
            removed_chars += len(everything) - len(kept)
            if kept.strip():
                lines.append(kept)
    pages.append({"page": i, "text": "\n".join(lines).strip()})

Path(OUT_PATH).write_text(
    json.dumps(pages, ensure_ascii=False, indent=2), encoding="utf-8"
)

print(f"Extracted {len(pages)} pages")
print(f"Removed {100 * removed_chars / max(total_chars, 1):.1f}% of characters (footnotes and superscripts)")
print("--- End of page 259 (should have no footnotes) ---")
print(pages[min(258, len(pages) - 1)]["text"][-400:])