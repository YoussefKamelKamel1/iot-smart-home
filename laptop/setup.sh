#!/usr/bin/env bash
# ==============================================
#  Smart Home - Laptop Face Server Setup
# ==============================================
#  Creates venv and installs dependencies.
#  Run from the laptop/ directory:
#    cd laptop && bash setup.sh
# ==============================================
set -e

echo ""
echo "[1/4] Creating virtual environment..."
if [ ! -d "venv" ]; then
    python3 -m venv venv
    echo "  venv created."
else
    echo "  venv already exists, skipping."
fi

echo ""
echo "[2/4] Activating venv and upgrading pip..."
source venv/bin/activate
pip install --upgrade pip setuptools wheel

echo ""
echo "[3/4] Installing system dependencies (dlib build deps)..."
if command -v apt-get &> /dev/null; then
    echo "  Detected Debian/Ubuntu — installing cmake and build tools..."
    sudo apt-get update -qq
    sudo apt-get install -y -qq cmake build-essential python3-dev
elif command -v brew &> /dev/null; then
    echo "  Detected macOS — installing cmake..."
    brew install cmake
fi

echo ""
echo "[4/4] Installing Python packages..."
pip install -r requirements.txt

echo ""
echo "=============================================="
echo "  Laptop setup complete."
echo ""
echo "  To start the server:"
echo "    source venv/bin/activate"
echo "    python face_camsvr.py"
echo ""
echo "  Place known face images in: laptop/known_faces/"
echo "    e.g. laptop/known_faces/John/photo1.jpg"
echo "=============================================="
