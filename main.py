"""
main.py — Application entry point
Run locally: python main.py
Run production: uvicorn main:app --host 0.0.0.0 --port 8000 --workers 4
"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent / "app"))

from app.api.api import app  # noqa: F401

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=True)
