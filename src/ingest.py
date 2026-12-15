import json
from pathlib import Path

import chromadb
from sentence_transformers import SentenceTransformer

MAX_CHARS = 1200
OVERLAP = 200
MODEL_NAME = "BAAI/bge-small-en-v1.5"

chunks = json.loads(Path("data/chunks.json").read_text(encoding="utf-8"))

def split_text(text, size=MAX_CHARS, overlap=OVERLAP):
    """Split long text into overlapping windows; short text stays whole."""
    if len(text) <= size:
        return [text]
    parts, i = [], 0
    while i < len(text):
        parts.append(text[i:i + size])
        if i + size >= len(text):
            break
        i += size - overlap
    return parts

# Build the records to embed. Each piece starts with the article name,
# which helps search match questions like "What does Article 21 say?"
ids, docs, metas = [], [], []
for c in chunks:
    for j, part in enumerate(split_text(c["text"])):
        ids.append(f'{c["id"]}-{j}')
        docs.append(f'Article {c["article"]}: {c["title"]}\n{part}')
        metas.append({
            "article": c["article"],
            "title": c["title"],
            "page": c["page"],
            "part": j,
        })

print(f"{len(chunks)} articles -> {len(docs)} pieces to embed")

print("Loading model (first run downloads ~130 MB)...")
model = SentenceTransformer(MODEL_NAME)

print("Embedding...")
embeddings = model.encode(
    docs, batch_size=32, show_progress_bar=True, normalize_embeddings=True
)

client = chromadb.PersistentClient(path="chroma_db")
try:
    client.delete_collection("constitution")  # lets you re-run safely
except Exception:
    pass
collection = client.create_collection(
    "constitution", metadata={"hnsw:space": "cosine"}
)

B = 500
for i in range(0, len(docs), B):
    collection.add(
        ids=ids[i:i + B],
        documents=docs[i:i + B],
        embeddings=embeddings[i:i + B].tolist(),
        metadatas=metas[i:i + B],
    )
print(f"Stored {collection.count()} pieces in chroma_db/")

# Quick test: does search find sensible articles?
PREFIX = "Represent this sentence for searching relevant passages: "
for q in [
    "How can the President be removed from office?",
    "Right to free education for children",
    "What are the fundamental duties of citizens?",
]:
    qe = model.encode(PREFIX + q, normalize_embeddings=True).tolist()
    res = collection.query(query_embeddings=[qe], n_results=3)
    print(f"\nQ: {q}")
    for meta, dist in zip(res["metadatas"][0], res["distances"][0]):
        print(f"   Article {meta['article']} ({meta['title']}) - distance {dist:.3f}")