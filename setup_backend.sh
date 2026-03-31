#!/bin/bash
# ─────────────────────────────────────────────────────────────
# ClothsTryOn – Backend Setup Script (Linux/macOS)
# ─────────────────────────────────────────────────────────────

set -e

echo "===================================================="
echo " ClothsTryOn Backend Setup"
echo "===================================================="

# Check Python
if ! command -v python3 &>/dev/null; then
    echo "ERROR: python3 not found. Install Python 3.9-3.11"
    exit 1
fi

echo ""
echo "[1/4] Creating virtual environment in backend/venv ..."
python3 -m venv backend/venv

echo ""
echo "[2/4] Activating virtual environment ..."
source backend/venv/bin/activate

echo ""
echo "[3/4] Installing PyTorch (CPU) + requirements ..."
pip install --quiet torch torchvision --index-url https://download.pytorch.org/whl/cpu
pip install --quiet -r backend/requirements.txt

echo ""
echo "[4/4] Setup complete!"
echo ""
echo "===================================================="
echo " To start the backend:"
echo "   source backend/venv/bin/activate"
echo "   python backend/app.py"
echo ""
echo " Then start Next.js:"
echo "   npm run dev"
echo ""
echo " Open: http://localhost:3000/tryon"
echo "===================================================="
