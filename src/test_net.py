import os
import socket
import time

import requests
from dotenv import load_dotenv

load_dotenv()
KEY = os.environ["GEMINI_API_KEY"].strip()
MODEL = os.environ["GEMINI_MODEL"].strip()
HOST = "generativelanguage.googleapis.com"

# 1. Can we reach Google at all?
try:
    socket.create_connection((HOST, 443), timeout=10).close()
    print("1. Connection to Google: OK")
except Exception as e:
    print("1. Connection to Google FAILED:", type(e).__name__, e)

# 2. Is the key valid, and is the model name listed?
try:
    r = requests.get(
        f"https://{HOST}/v1beta/models",
        headers={"x-goog-api-key": KEY},
        timeout=20,
    )
    print("2. Key check status:", r.status_code)
    if r.ok:
        names = [m["name"] for m in r.json().get("models", [])]
        print("   Model listed:", f"models/{MODEL}" in names)
        print("   Flash models:", [n for n in names if "flash" in n][:8])
    else:
        print("  ", r.text[:300])
except Exception as e:
    print("2. Key check FAILED:", type(e).__name__, e)

# 3. A tiny generation request with a 30-second limit
start = time.time()
try:
    r = requests.post(
        f"https://{HOST}/v1beta/models/{MODEL}:generateContent",
        headers={"x-goog-api-key": KEY},
        json={"contents": [{"parts": [{"text": "Say hello in one short sentence."}]}]},
        timeout=30,
    )
    print("3. Generate status:", r.status_code)
    print("  ", r.text[:400])
except Exception as e:
    print("3. Generate FAILED:", type(e).__name__, e)
print(f"Took {time.time() - start:.1f}s")