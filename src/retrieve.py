import sys

import chromadb
from sentence_transformers import SentenceTransformer

MODEL_NAME = "BAAI/bge-small-en-v1.5"
PREFIX = "Represent this sentence for searching relevant passages: "

_model = None
_collection = None

def _load():
    global _model, _collection
    if _model is None:
        _model = SentenceTransformer(MODEL_NAME)
        client = chromadb.PersistentClient(path="chroma_db")
        _collection = client.get_collection("constitution")

def retrieve(question, k=5):
    """Return the k most relevant pieces for a question."""
    _load()
    emb = _model.encode(PREFIX + question, normalize_embeddings=True).tolist()
    res = _collection.query(query_embeddings=[emb], n_results=k)
    return [
        {
            "article": m["article"],
            "title": m["title"],
            "page": m["page"],
            "text": doc,
            "distance": dist,
        }
        for doc, m, dist in zip(
            res["documents"][0], res["metadatas"][0], res["distances"][0]
        )
    ]

if __name__ == "__main__":
    question = " ".join(sys.argv[1:]) or "How can the President be removed from office?"
    for rank, r in enumerate(retrieve(question, k=10), start=1):
        print(f"{rank:>2}. Article {r['article']} ({r['title'][:60]}) - {r['distance']:.3f}")