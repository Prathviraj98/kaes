import os
import base64
from pathlib import Path
from dotenv import load_dotenv
from groq import Groq
from google import genai
from google.genai import types

_env = Path(__file__).resolve().parents[1] / ".env"
if _env.is_file():
    load_dotenv(_env)
load_dotenv()

def test_groq():
    api_key = os.getenv('GROQ_API_KEY')
    if not api_key:
        print("No Groq Key")
        return
    client = Groq(api_key=api_key)
    # Test text
    try:
        r = client.chat.completions.create(model="llama-3.3-70b-versatile", messages=[{"role":"user","content":"hi"}])
        print("Groq Text OK")
    except Exception as e:
        print(f"Groq Text FAIL: {e}")
    
    # Test vision names
    models = ["llama-3.2-11b-vision-preview", "meta-llama/llama-3.2-11b-vision-preview"]
    for m in models:
        try:
            r = client.chat.completions.create(
                model=m,
                messages=[{"role":"user","content":"hi"}] # Minimal test
            )
            print(f"Groq {m} OK (text call)")
        except Exception as e:
            print(f"Groq {m} FAIL (text call): {e}")

def test_gemini():
    api_key = os.getenv('GEMINI_API_KEY')
    if not api_key:
        print("No Gemini Key")
        return
    client = genai.Client(api_key=api_key)
    models = ['gemini-2.5-flash-lite', 'gemini-2.0-flash', 'gemini-2.0-flash-lite']
    for m in models:
        try:
            r = client.models.generate_content(model=m, contents="hi")
            print(f"Gemini {m} OK")
        except Exception as e:
            print(f"Gemini {m} FAIL: {e}")

if __name__ == "__main__":
    print("--- Groq Test ---")
    test_groq()
    print("\n--- Gemini Test ---")
    test_gemini()
