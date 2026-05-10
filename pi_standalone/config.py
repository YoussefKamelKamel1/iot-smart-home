"""
Smart Home Standalone - Configuration
--------------------------------------
All GPIO pin assignments, thresholds, tokens, and settings.
Runs directly on Raspberry Pi — no Arduino, no ESP32 required.

Pin assignments use BCM (Broadcom) numbers.
Environment variables (from .env) override defaults for secrets.
"""

import os
from pathlib import Path

try:
    from dotenv import load_dotenv
    # Look for .env in the same directory as this file (pi_standalone/)
    # so the entire pi_standalone/ folder can be transferred to the Pi as-is.
    env_path = Path(__file__).resolve().parent / ".env"
    load_dotenv(dotenv_path=env_path, override=True)
except ImportError:
    pass

# ---- RASPBERRY PI GPIO PINS (BCM numbering) ----

# Ultrasonic HC-SR04 #1 (Front Door)
PIN_DOOR_TRIG = 17      # Physical Pin 11
PIN_DOOR_ECHO = 27      # Physical Pin 13 — needs 5V→3.3V voltage divider

# Ultrasonic HC-SR04 #2 (Room Occupancy)
PIN_ROOM_TRIG = 22      # Physical Pin 15
PIN_ROOM_ECHO = 23      # Physical Pin 16 — needs 5V→3.3V voltage divider

# IR Motion Sensor (HC-SR501)
PIN_IR_MOTION = 24      # Physical Pin 18

# Servo SG90 (Door Lock)
PIN_SERVO = 18          # Physical Pin 12 — hardware PWM capable

# LEDs
PIN_LED_RED    = 5      # Physical Pin 29
PIN_LED_GREEN  = 6      # Physical Pin 31
PIN_LED_YELLOW = 13     # Physical Pin 33

# LCD HD44780 16x2 via I2C backpack (PCF8574)
# SDA → GPIO2 (Pin 3),  SCL → GPIO3 (Pin 5)
# Run: sudo i2cdetect -y 1   to confirm address (usually 0x27 or 0x3F)
LCD_I2C_ADDRESS = int(os.getenv("LCD_I2C_ADDRESS", "0x27"), 16)
LCD_I2C_BUS     = 1     # I2C bus 1 on all standard Raspberry Pi models

# ---- FACE DETECTION (Laptop Camera Server) ----
FACE_SERVER_URL = os.getenv("FACE_SERVER_URL", "http://192.168.1.50:5001")
FACE_DETECT_TIMEOUT = 10
FACE_MATCH_TOLERANCE = 0.6
KNOWN_FACES_DIR = "known_faces"

# ---- TELEGRAM ----
TELEGRAM_TOKEN = os.getenv("TELEGRAM_TOKEN", "YOUR_BOT_TOKEN_HERE")
TELEGRAM_CHAT_ID = os.getenv("TELEGRAM_CHAT_ID", "YOUR_CHAT_ID_HERE")

# ---- THRESHOLDS (cm) ----
DOOR_THRESHOLD = 50
ROOM_THRESHOLD = 100
SENSOR_MAX_DIST = 400       # HC-SR04 max reliable range

# ---- SERVO ANGLES ----
SERVO_LOCKED_ANGLE = 0
SERVO_UNLOCKED_ANGLE = 90

# ---- DATABASE ----
DATABASE_PATH = "events.db"

# ---- FLASK ----
FLASK_HOST = "0.0.0.0"
FLASK_PORT = 5000
FLASK_DEBUG = False

# ---- MQTT / AWS IoT Core ----
# NOTE: Cloud config is intentionally identical to the original pi/config.py
#       to ensure seamless cloud integration.
MQTT_ENABLED = os.getenv("MQTT_ENDPOINT") is not None
MQTT_ENDPOINT = os.getenv("MQTT_ENDPOINT", "YOUR_AWS_IOT_ENDPOINT.iot.us-east-1.amazonaws.com")
MQTT_PORT = 8883
MQTT_CLIENT_ID = "smarthome-pi"
MQTT_CA_PATH = "certs/AmazonRootCA1.pem"
MQTT_CERT_PATH = "certs/certificate.pem.crt"
MQTT_KEY_PATH = "certs/private.pem.key"

# ---- POLLING INTERVALS (seconds) ----
SENSOR_POLL_INTERVAL = 0.5
CLOUD_PUBLISH_INTERVAL = 1
DB_LOG_INTERVAL = 5
