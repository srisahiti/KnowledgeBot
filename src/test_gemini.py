import os
import time

from dotenv import load_dotenv
from google import genai

load_dotenv()
client = genai.Client(api_key=os.environ["GEMINI_API_KEY"])
model = os.environ["GEMINI_MODEL"]
print("Model:", model)

start = time.time()
try:
    interaction = client.interactions.create(model=model, input="Say hello in one short sentence.")
    print("Reply:", interaction.output_text)
except Exception as e:
    print("Error type:", type(e).__name__)
    print("Error:", str(e)[:500])
print(f"Took {time.time() - start:.1f}s")