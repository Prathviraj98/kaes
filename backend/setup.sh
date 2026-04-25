#!/bin/bash
# KAES Setup Script — Manjaro / Arch Linux
set -e

echo "================================================"
echo " KAES Backend Setup — Manjaro Linux"
echo "================================================"

# ── System packages (pacman) ─────────────────────────────────────
echo ""
echo "[1/4] Installing system packages..."
sudo pacman -Sy --noconfirm \
    tesseract \
    tesseract-data-kan \
    python-opencv

echo "✔  tesseract + Kannada data installed"
echo "✔  opencv installed"

# Verify tesseract sees Kannada
echo ""
echo "Tesseract languages available:"
tesseract --list-langs 2>&1 | grep -E "kan|eng" || echo "(checking...)"

# ── Python packages (pip) ────────────────────────────────────────
echo ""
echo "[2/4] Installing Python packages..."
pip install -r requirements.txt
echo "✔  Python packages installed"

# ── Download Kannada SBERT model (once, ~400MB) ──────────────────
echo ""
echo "[3/4] Downloading Kannada SBERT model..."
echo "      (l3cube-pune/kannada-sentence-similarity-sbert)"
echo "      First-time download: ~400MB — please wait..."
python3 -c "
from sentence_transformers import SentenceTransformer
SentenceTransformer('l3cube-pune/kannada-sentence-similarity-sbert')
print('Kannada SBERT ready!')
"
echo "✔  Kannada SBERT downloaded"

# ── Verify everything ────────────────────────────────────────────
echo ""
echo "[4/4] Verifying installation..."
python3 -c "
errors = []
try: import fitz;            print('✔  pymupdf')
except: errors.append('pymupdf')
try: import cv2;             print('✔  opencv-python')
except: errors.append('opencv-python')
try: import pytesseract;     print('✔  pytesseract')
except: errors.append('pytesseract')
try: import easyocr;         print('✔  easyocr')
except: errors.append('easyocr')
try:
    from sentence_transformers import SentenceTransformer
    print('✔  sentence-transformers')
except: errors.append('sentence-transformers')
try: import google.genai;    print('✔  google-genai')
except: errors.append('google-genai')
try: import openai;          print('✔  openai')
except: errors.append('openai')
try: import requests;        print('✔  requests')
except: errors.append('requests')
if errors:
    print(f'\n⚠️  Missing: {errors}')
    print('Run: pip install ' + ' '.join(errors))
else:
    print('\n✅ All dependencies OK!')
"

echo ""
echo "================================================"
echo " Setup complete!"
echo ""
echo " Start the backend:"
echo "   uvicorn main:app --reload"
echo ""
echo " Make sure .env has:"
echo "   GEMINI_API_KEY=AIza-...   (aistudio.google.com)"
echo "   GORQ_API_KEY=gsk_...      (console.groq.com)"
echo "   OLLAMA_BASE_URL=http://localhost:11434"
echo "   OLLAMA_MODEL=gemma3:12b"
echo "================================================"
