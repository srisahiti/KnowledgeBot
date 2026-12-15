import fitz  # PyMuPDF
import json
from pathlib import Path

PDF_PATH = "data/constitution_of_india.pdf"
OUT_PATH = "data/pages.json"

doc = fitz.open(PDF_PATH)
pages = []
for i, page in enumerate(doc, start=1):
    pages.append({"page": i, "text": page.get_text().strip()})

Path(OUT_PATH).write_text(
    json.dumps(pages, ensure_ascii=False, indent=2), encoding="utf-8"
)

print(f"Extracted {len(pages)} pages")
print("--- Sample (page 60) ---")
print(pages[59]["text"][:600])