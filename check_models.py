"""Script para listar modelos de embedding disponibles en Google Gemini."""
import os

from dotenv import load_dotenv
from google import genai

load_dotenv()
client = genai.Client(api_key=os.getenv("GEMINI_API_KEY"))

print("Modelos disponibles para generar embeddings:")
for m in client.models.list():
    if m.name and "embedding" in m.name:
        print(f"- {m.name}")