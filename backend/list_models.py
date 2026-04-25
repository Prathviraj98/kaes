import os, sys, pathlib
path = str(pathlib.Path(__file__).parent)
sys.path.insert(0, path)
import config
from google import genai

def list_models():
    client = genai.Client(api_key=config.GEMINI_API_KEY)
    print("Listing models...")
    try:
        for model in client.models.list():
            print(f"Model: {model.name}")
    except Exception as e:
        print(f"Error listing models: {e}")

if __name__ == "__main__":
    list_models()
