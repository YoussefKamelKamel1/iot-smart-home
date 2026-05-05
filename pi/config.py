"""
Smart Home Command Center - Configuration
------------------------------------------
All pin assignments, thresholds, tokens, and settings.

Environment variables (from .env) override defaults for secrets.
Create a .env file in the project root (copy from .env.example).
"""

import os
from pathlib import Path

# Load .env file if python-dotenv is available
try:
    from dotenv import load_dotenv
    env_path = Path(__file__).resolve().parent.parent / ".env"
    load_dotenv(dotenv_path=env_path, override=True)
except ImportError:
    pass

# ---- SERIAL ----
SERIAL_PORT = "/dev/ttyUSB0"
SERIAL_BAUD = 9600

# ---- ESP32-CAM ----
ESP32_CAM_IP = os.getenv("ESP32_CAM_IP", "192.168.1.100")
ESP32_CAM_STREAM_PORT = 80

ESP32_CAM_STREAM_URL = f"http://{ESP32_CAM_IP}:{ESP32_CAM_STREAM_PORT}/stream"
ESP32_CAM_CAPTURE_URL = f"http://{ESP32_CAM_IP}:{ESP32_CAM_STREAM_PORT}/capture"

# ---- TELEGRAM ----
TELEGRAM_TOKEN = os.getenv("TELEGRAM_TOKEN", "YOUR_BOT_TOKEN_HERE")
TELEGRAM_CHAT_ID = os.getenv("TELEGRAM_CHAT_ID", "YOUR_CHAT_ID_HERE")

# ---- THRESHOLDS (cm) ----
DOOR_THRESHOLD = 50
ROOM_THRESHOLD = 100

# ---- FACE RECOGNITION ----
# "remote" = laptop does all work, Pi just sends frames (recommended — no dlib on Pi)
# "auto"   = remote first, local fallback (requires face_recognition installed on Pi)
# "local"  = Pi does everything locally (slow, requires dlib)
FACE_DETECTION_MODE = os.getenv("FACE_DETECTION_MODE", "remote")
FACE_SERVER_URL = os.getenv("FACE_SERVER_URL", "http://192.168.1.50:5001")
FACE_MATCH_TOLERANCE = 0.6
KNOWN_FACES_DIR = "known_faces"

# ---- DATABASE ----
DATABASE_PATH = "events.db"

# ---- FLASK ----
FLASK_HOST = "0.0.0.0"
FLASK_PORT = 5000
FLASK_DEBUG = False

# ---- MQTT / AWS IoT Core ----
MQTT_ENABLED = os.getenv("MQTT_ENDPOINT") is not None
MQTT_ENDPOINT = os.getenv("MQTT_ENDPOINT", "YOUR_AWS_IOT_ENDPOINT.iot.us-east-1.amazonaws.com")
MQTT_PORT = 8883
MQTT_CLIENT_ID = "smart-home-pi"
MQTT_CA_PATH = "certs/AmazonRootCA1.pem"
MQTT_CERT_PATH = "certs/certificate.pem.crt"
MQTT_KEY_PATH = "certs/private.pem.key"

# Arduino pins (for reference — actual logic runs in arduino/main.ino)
ARDUINO_PINS = {
    "HC_SR04_1_TRIG": 2,
    "HC_SR04_1_ECHO": 3,
    "HC_SR04_2_TRIG": 4,
    "HC_SR04_2_ECHO": 5,
    "IR_SENSOR": 6,
    "SERVO": 9,
    "LED_RED": 10,
    "LED_GREEN": 11,
    "LED_YELLOW": 12,
    "LCD_SDA": "A4",
    "LCD_SCL": "A5",
}

# Raspberry Pi parallel LCD (HD44780) — mirrors Arduino I2C LCD
PI_LCD_PINS = {
    "LCD_RS": 22,   # GPIO22 -> Physical Pin 15
    "LCD_EN": 23,   # GPIO23 -> Physical Pin 16
    "LCD_D4": 24,   # GPIO24 -> Physical Pin 18
    "LCD_D5": 25,   # GPIO25 -> Physical Pin 22
    "LCD_D6": 26,   # GPIO26 -> Physical Pin 37
    "LCD_D7": 27,   # GPIO27 -> Physical Pin 13
}

# ESP32-CAM pins (AI-Thinker)
ESPCAM_PINS = {
    "LED_FLASH": 4,
    "CAM_PWDN": 32,
    "CAM_RESET": -1,
    "CAM_XCLK": 0,
    "CAM_SIOD": 26,
    "CAM_SIOC": 27,
    "CAM_Y9": 35,
    "CAM_Y8": 34,
    "CAM_Y7": 39,
    "CAM_Y6": 36,
    "CAM_Y5": 21,
    "CAM_Y4": 19,
    "CAM_Y3": 18,
    "CAM_Y2": 5,
    "CAM_VSYNC": 25,
    "CAM_HREF": 23,
    "CAM_PCLK": 22,
}
