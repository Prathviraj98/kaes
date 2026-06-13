import os
import base64
import json
import httpx
from pathlib import Path
from dotenv import load_dotenv
from openai import OpenAI

_env = Path(__file__).resolve().parents[1] / ".env"
if _env.is_file():
    load_dotenv(_env)
load_dotenv()

def test_groq_models():
    api_key = os.getenv('GROQ_API_KEY')
    base_url = "https://api.groq.com/openai/v1"
    if not api_key:
        print("No Groq Key")
        return
    client = OpenAI(api_key=api_key, base_url=base_url)
    try:
        models = client.models.list()
        print("--- Groq Models ---")
        for m in models.data:
            if 'vision' in m.id or 'llama' in m.id:
                print(m.id)
    except Exception as e:
        print(f"Groq Model List FAIL: {e}")

def test_gemini_models():
    # Use requests to list models to stay SDK independent if needed
    api_key = os.getenv('GEMINI_API_KEY')
    if not api_key:
        print("No Gemini Key")
        return
    url = f"https://generativelanguage.googleapis.com/v1beta/models?key={api_key}"
    try:
        r = httpx.get(url)
        print("\n--- Gemini Models ---")
        data = r.json()
        if 'models' in data:
            for m in data['models']:
                print(m['name'])
        else:
            print(f"Gemini API Error: {data}")
    except Exception as e:
        print(f"Gemini API FAIL: {e}")

if __name__ == "__main__":
    test_groq_models()
    test_gemini_models()
