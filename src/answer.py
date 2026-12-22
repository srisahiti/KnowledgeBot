import os
import sys
import time
from pathlib import Path

import requests
from dotenv import load_dotenv

from retrieve import retrieve

load_dotenv(Path(__file__).resolve().parent.parent / ".env")
API_KEY = os.environ["GEMINI_API_KEY"].strip()
MODELS = [
    m.strip()
    for m in os.environ.get("GEMINI_MODELS", os.environ.get("GEMINI_MODEL", "")).split(",")
    if m.strip()
]
if not MODELS:
    raise SystemExit("No models set. Add GEMINI_MODELS=... to your .env file.")

SYSTEM_RULES = """You answer questions about the Constitution of India using ONLY the
excerpts provided in the user message.

Rules:
- If the excerpts do not contain the answer, reply exactly: "I couldn't find this in the Constitution text I have." Do not guess or use outside knowledge.
- Cite the article numbers you used, like (Article 21A).
- Keep the answer short and in plain language.
- You provide information from the text, not legal advice."""


def call_llm(prompt, timeout=30):
    body = {
        "systemInstruction": {"parts": [{"text": SYSTEM_RULES}]},
        "contents": [{"role": "user", "parts": [{"text": prompt}]}],
    }
    errors = []
    for model in MODELS:
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
        for attempt in range(2):  # one retry per model
            try:
                r = requests.post(
                    url, headers={"x-goog-api-key": API_KEY}, json=body, timeout=timeout
                )
            except requests.exceptions.RequestException as e:
                errors.append(f"{model}: {type(e).__name__}")
                break  # slow or unreachable: try the next model
            if r.status_code in (429, 500, 503):
                errors.append(f"{model}: HTTP {r.status_code}")
                if attempt == 0:
                    time.sleep(2)
                    continue
                break
            if not r.ok:
                errors.append(f"{model}: HTTP {r.status_code}")
                break  # e.g. 404: try the next model
            candidates = r.json().get("candidates", [])
            if not candidates:
                return "The model returned no answer (possibly blocked).", model
            parts = candidates[0].get("content", {}).get("parts", [])
            text = "".join(p.get("text", "") for p in parts if not p.get("thought"))
            if text.strip():
                return text.strip(), model
            errors.append(f"{model}: empty answer")
            break
    raise RuntimeError("All models failed: " + "; ".join(errors))


def answer(question, k=10):
    pieces = retrieve(question, k=k)
    context = "\n\n".join(
        f"[Article {p['article']} - {p['title']}, page {p['page']}]\n{p['text']}"
        for p in pieces
    )
    prompt = f"EXCERPTS:\n{context}\n\nQUESTION: {question}"
    text, model = call_llm(prompt)
    return text, pieces, model


if __name__ == "__main__":
    q = " ".join(sys.argv[1:]) or "How can the President be removed from office?"
    print(f"Question: {q}")
    print(f"Models to try: {MODELS}")
    start = time.time()
    try:
        text, pieces, model = answer(q)
    except Exception as e:
        print("FAILED:", e)
        sys.exit(1)
    print(f"\n{text}")
    print("\nSources:", sorted({f"Art. {p['article']}" for p in pieces}))
    print(f"(answered by {model} in {time.time() - start:.1f}s)")