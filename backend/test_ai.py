import os, sys, pathlib
path = str(pathlib.Path(__file__).parent)
sys.path.insert(0, path)
import config
from utils.ai_client import _call_ai

def test():
    print(f"Testing Gemini model: {config.GEMINI_MODEL}")
    print(f"API Key present: {bool(config.GEMINI_API_KEY)}")
    try:
        res = _call_ai("Hello, respond with 'OK'")
        print(f"Response: {res}")
    except Exception as e:
        print(f"Error: {e}")

if __name__ == "__main__":
    test()
