#!/usr/bin/env bash
# ==============================================
#  Smart Home Standalone - Raspberry Pi Setup
# ==============================================
#  Creates venv, installs deps, sets up folders.
#  Transfer the entire pi_standalone/ folder to
#  your Pi, then run this script from inside it:
#
#    cd ~/pi_standalone
#    bash setup.sh
# ==============================================
set -e

echo ""
echo "=============================================="
echo "  Smart Home Standalone — Raspberry Pi Setup"
echo "=============================================="

echo ""
echo "[1/7] Updating apt packages..."
sudo apt-get update -qq
sudo apt-get upgrade -y -qq

echo ""
echo "[2/7] Installing system dependencies..."
sudo apt-get install -y -qq \
    python3-venv \
    python3-pip \
    python3-dev \
    libjpeg-dev \
    libtiff5-dev \
    libatlas-base-dev \
    libopenblas-dev

echo ""
echo "[3/7] Creating virtual environment..."
if [ ! -d "venv" ]; then
    python3 -m venv venv
    echo "  venv created."
else
    echo "  venv already exists, skipping."
fi

echo ""
echo "[4/7] Activating venv and upgrading pip..."
source venv/bin/activate
pip install --upgrade pip setuptools wheel

echo ""
echo "[5/7] Installing Python packages..."
pip install -r requirements.txt

echo ""
echo "[6/7] Creating runtime directories..."
mkdir -p certs
mkdir -p static/snapshots

echo ""
echo "[7/7] Setting up .env if missing..."
if [ ! -f ".env" ]; then
    if [ -f ".env.example" ]; then
        cp .env.example .env
        echo "  Created .env from .env.example"
        echo "  >>> EDIT .env with your actual keys! <<<"
    else
        cat > .env << 'EOF'
# Smart Home Standalone — Environment Variables
# Fill in your actual values before running app.py

# ---- Face Detection (laptop IP on your LAN) ----
FACE_SERVER_URL=http://192.168.1.100:5001

# ---- Telegram (optional — leave blank to disable) ----
TELEGRAM_TOKEN=
TELEGRAM_CHAT_ID=

# ---- MQTT / AWS IoT Core (optional — leave blank to disable) ----
# MQTT_ENDPOINT=your-iot-endpoint.iot.us-east-1.amazonaws.com
EOF
        echo "  Created .env template"
        echo "  >>> EDIT .env with your actual keys! <<<"
    fi
else
    echo "  .env already exists, skipping."
fi

echo ""
echo "=============================================="
echo "  Raspberry Pi setup complete!"
echo ""
echo "  NEXT STEPS:"
echo "  1. Edit .env with your Telegram token,"
echo "     laptop IP, and MQTT endpoint."
echo "  2. Place AWS IoT certificates in certs/"
echo "     (AmazonRootCA1.pem, certificate.pem.crt,"
echo "      private.pem.key)"
echo "  3. Wire sensors per WIRING_STANDALONE.md"
echo "  4. Start the system:"
echo "       source venv/bin/activate"
echo "       python app.py"
echo ""
echo "  Dashboard: http://<pi-ip>:5000"
echo "=============================================="
