# 🏠 Smart Home Command Center
> IoT-based Smart Home System using Raspberry Pi, Arduino, ESP32-CAM with Face Detection, MQTT Messaging, AWS Cloud Integration & Real-time Dashboard

---

## 📋 Table of Contents
- [Project Overview](#project-overview)
- [Hardware Requirements](#hardware-requirements)
- [System Architecture](#system-architecture)
- [Features](#features)
- [Project Structure](#project-structure)
- [Module Breakdown](#module-breakdown)
- [MQTT Messaging](#mqtt-messaging)
- [AWS Cloud Integration](#aws-cloud-integration)
- [Setup & Installation](#setup--installation)
- [Dashboard](#dashboard)
- [Face Detection](#face-detection)
- [Telegram Bot](#telegram-bot)
- [Build Roadmap](#build-roadmap)

---

## Project Overview

The **Smart Home Command Center** is a full-stack IoT prototype that integrates multiple sensors, a live camera feed, face recognition, and a real-time web dashboard — all orchestrated through a Raspberry Pi. The system simulates a real smart home with security, lighting automation, occupancy detection, and intelligent alerts.

### Goals
- Monitor and control home security from a web dashboard
- Detect and recognize authorized persons at the front door using face detection
- Automate lighting based on room occupancy
- Alert homeowners via Telegram for security events
- Log all events with timestamps to a local database
- Publish all sensor data to AWS cloud via MQTT for remote access and long-term storage
- Visualize historical cloud data using AWS services

---

## Hardware Requirements

| Component | Quantity | Purpose |
|---|---|---|
| Raspberry Pi (3B+ or 4) | 1 | Central hub, runs backend + dashboard |
| Arduino Uno/Nano | 1 | Sensor controller, actuator driver |
| ESP32-CAM | 1 | Live video stream + motion snapshots |
| Ultrasonic Sensor (HC-SR04) | 2 | Door presence + room occupancy |
| IR Sensor | 1 | Motion detection in entryway |
| Servo Motor (SG90) | 1 | Auto door lock/unlock |
| LEDs (Red, Green, Yellow) | 3+ | Status indicators + smart lighting |
| LCD Display (16x2 I2C) | 1 | Local status display |
| LCD Display (16x2 Parallel HD44780) | 1 | Status display on Raspberry Pi (mirrors Arduino LCD) |
| Jumper Wires + Breadboard | — | Connections |
| USB Cable (Arduino to Pi) | 1 | Serial communication |

---

## System Architecture

```
┌─────────────────────────────────────────────────────────────────┐
│                        RASPBERRY PI                             │
│                                                                 │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────────────┐  │
│  │ Flask Backend│  │  SQLite DB   │  │  OpenCV Face         │  │
│  │  (app.py)    │  │  (events.db) │  │  Detection           │  │
│  └──────┬───────┘  └──────────────┘  └──────────────────────┘  │
│         │                                                       │
│  ┌──────▼───────┐  ┌──────────────┐  ┌──────────────────────┐  │
│  │ Serial Reader│  │ Telegram Bot │  │  Web Dashboard       │  │
│  └──────┬───────┘  └──────────────┘  └──────────────────────┘  │
│         │                                                       │
│  ┌──────▼───────────────────────────────────────────────────┐   │
│  │              MQTT Client (paho-mqtt)                     │   │
│  │   Publishes sensor data  |  Subscribes to commands       │   │
│  └──────────────────────────┬────────────────────────────── ┘   │
└─────────────────────────────┼───────────────────────────────────┘
          │ USB Serial        │ MQTT over TLS (port 8883)
          ▼                   ▼
┌──────────────┐    ┌─────────────────────────────────────────────┐
│   ARDUINO    │    │              AWS CLOUD                      │
│              │    │                                             │
│ • HC-SR04 x2 │    │  ┌─────────────┐    ┌──────────────────┐   │
│ • IR Sensor  │    │  │  AWS IoT    │    │   DynamoDB       │   │
│ • Servo      │    │  │  Core       │───▶│  (sensor logs)   │   │
│ • LEDs       │    │  │  (MQTT      │    └──────────────────┘   │
│ • LCD 16x2   │    │  │   Broker)   │    ┌──────────────────┐   │
└──────────────┘    │  └──────┬──────┘    │   S3 Bucket      │   │
                    │         │           │  (snapshots)     │   │
┌──────────────┐    │  ┌──────▼──────┐    └──────────────────┘   │
│  ESP32-CAM   │    │  │  IoT Rules  │    ┌──────────────────┐   │
│              │    │  │  Engine     │───▶│  AWS Lambda      │   │
│ • MJPEG      │    │  └─────────────┘    │  (alerts/logic)  │   │
│   Stream     │    │                     └──────────────────┘   │
│ • Snapshots  │    │  ┌─────────────┐    ┌──────────────────┐   │
└──────────────┘    │  │  CloudWatch │    │  AWS SNS         │   │
                    │  │  (metrics & │    │  (push alerts)   │   │
                    │  │   alarms)   │    └──────────────────┘   │
                    │  └─────────────┘                           │
                    └─────────────────────────────────────────────┘
```

**Data Flow:**
```
Sensors → Arduino ──Serial──▶ Raspberry Pi ──▶ SQLite (local)
                                           ──▶ Dashboard (WebSocket)
                                           ──▶ Telegram Alerts
                                           ──▶ MQTT Publish ──▶ AWS IoT Core
                                                                    ──▶ DynamoDB
                                                                    ──▶ Lambda
                                                                    ──▶ SNS
ESP32-CAM ──WiFi──▶ Raspberry Pi ──▶ Face Detection ──▶ Alerts
                                ──▶ S3 Upload (snapshots)
```

---

## Features

### 🔒 Security & Entry
- Ultrasonic sensor detects presence at the front door
- ESP32-CAM captures snapshot when motion is detected
- **Face recognition** identifies authorized vs unknown persons
- Servo motor locks/unlocks door remotely from dashboard
- IR sensor detects motion in the entryway
- Red LED flashes on unauthorized presence

### 💡 Smart Lighting & Room Automation
- Ultrasonic sensor #2 detects room occupancy
- LEDs turn on automatically when someone enters
- LEDs turn off when room is empty (saves energy)
- Manual override available on dashboard
- Tracks hours of LED usage for energy estimation

### 📺 LCD Local Display
- Shows current time and date
- Displays door status (Locked / Unlocked)
- Scrolls alert messages ("Motion Detected!", "Unknown Person!")
- Works without phone/dashboard — glanceable info

### 🖥️ Dual LCD — Arduino + Raspberry Pi
- **Arduino LCD (I2C):** Connected to Arduino, shows door status, alerts, and welcome messages sent from Pi
- **Raspberry Pi LCD (Parallel HD44780):** Connected directly to Pi GPIO in 4‑bit mode, mirrors the Arduino LCD — shows the same door status, alerts, and welcome messages
- Both LCDs update simultaneously from the Pi backend so they always stay in sync
- If one LCD fails, the other continues to function independently

### 📷 ESP32-CAM Live Feed
- Live MJPEG stream embedded in dashboard
- Motion-triggered snapshots saved with timestamps
- Snapshot gallery on dashboard
- Face detection triggers automatic capture

### 🤖 Face Detection & Recognition
- OpenCV + face_recognition library on Raspberry Pi
- Register authorized persons by name with sample photos
- On detection: green LED + "Welcome [Name]" on LCD
- On unknown person: red LED + Telegram alert + snapshot saved
- Recognition log with timestamps on dashboard

### 🚨 Telegram Alerts
- Instant message when motion is detected at door
- Sends snapshot photo of unknown person
- Alerts when room occupancy changes
- Alerts on manual door lock/unlock from dashboard
- Two-way bot: send "lock" or "unlock" via chat

### 📊 Real-Time Dashboard
- Live sensor readings (distance, motion status)
- Room occupancy status + history chart
- Door lock status + remote control button
- LED light controls (auto/manual mode)
- Event log with timestamps
- Snapshot gallery
- Face recognition log
- Energy usage estimate

### 📡 MQTT Messaging
- Raspberry Pi publishes all sensor data to MQTT broker (AWS IoT Core)
- Structured topic hierarchy for each device and sensor type
- Subscribes to command topics to receive remote control instructions
- QoS level 1 ensures reliable message delivery
- All messages encrypted with TLS

### ☁️ AWS Cloud Integration
- **AWS IoT Core** — managed MQTT broker, device registry and authentication
- **DynamoDB** — stores all sensor events and face detection logs in the cloud
- **S3** — stores motion snapshots and face detection photos remotely
- **Lambda** — serverless functions triggered by IoT rules (e.g. send SNS alert on unknown face)
- **SNS** — push notifications and email alerts for critical events
- **CloudWatch** — dashboards, metrics, and alarms for device health

---

## Project Structure

```
smart-home/
│
├── arduino/
│   └── main.ino                  # All sensor + servo + LCD + LED logic
│
├── espcam/
│   └── stream.ino                # Camera stream server + snapshot trigger
│
├── pi/
│   ├── app.py                    # Flask web backend (API + WebSocket)
│   ├── serial_reader.py          # Reads Arduino data via USB serial
│   ├── face_detection.py         # OpenCV face recognition module
│   ├── telegram_bot.py           # Telegram alert system
│   ├── lcd_parallel.py           # Raspberry Pi parallel LCD driver (GPIO 4‑bit)
│   ├── database.py               # SQLite event logging
│   ├── config.py                 # Settings (pins, thresholds, tokens)
│   │
│   ├── templates/
│   │   └── dashboard.html        # Main web dashboard UI
│   │
│   ├── static/
│   │   ├── style.css             # Dashboard styling
│   │   ├── main.js               # Live updates (WebSocket)
│   │   └── snapshots/            # Saved ESP32-CAM images
│   │
│   └── known_faces/              # Authorized person face images
│       ├── person1/
│       │   ├── photo1.jpg
│       │   └── photo2.jpg
│       └── person2/
│           └── photo1.jpg
│
├── requirements.txt              # Python dependencies
├── .env.example                  # Environment variable template (git-committed)
├── .env                          # Your secrets (gitignored)
├── README.md                     # This file
└── .env                          # Telegram token, secrets (gitignored)
```

---

## Module Breakdown

### Module 1 — Arduino (`arduino/main.ino`)

Handles all physical I/O:

| Component | Pin | Function |
|---|---|---|
| HC-SR04 #1 TRIG | D2 | Front door trigger |
| HC-SR04 #1 ECHO | D3 | Front door echo |
| HC-SR04 #2 TRIG | D4 | Room occupancy trigger |
| HC-SR04 #2 ECHO | D5 | Room occupancy echo |
| IR Sensor | D6 | Entryway motion |
| Servo Motor | D9 | Door lock (PWM) |
| LED Red | D10 | Alert / danger |
| LED Green | D11 | Safe / authorized |
| LED Yellow | D12 | Standby / motion |
| LCD SDA | A4 | I2C data |
| LCD SCL | A5 | I2C clock |

**Serial output format (JSON per line):**
```json
{"door_dist": 45, "room_dist": 120, "ir_motion": 1, "door_locked": true}
```

**Serial commands received from Pi:**
```
LOCK     → Servo rotates to locked position
UNLOCK   → Servo rotates to unlocked position
LED_RED  → Turn on red LED
LED_GRN  → Turn on green LED
LCD:msg  → Display message on LCD
```

---

### Module 2 — ESP32-CAM (`espcam/stream.ino`)

- Connects to home WiFi
- Hosts MJPEG stream at `http://<ip>/stream`
- Hosts snapshot endpoint at `http://<ip>/capture`
- Raspberry Pi polls `/capture` when Arduino detects door motion

---

### Module 3 — Face Detection (`pi/face_detection.py`)

Uses **OpenCV** and **face_recognition** library:

1. Loads known faces from `known_faces/` folder at startup
2. When triggered by door sensor, fetches frame from ESP32-CAM
3. Runs face detection and comparison
4. Returns: name if recognized, "Unknown" if not
5. Sends result back to app.py for action

**Workflow:**
```
Door motion detected
      ↓
Fetch frame from ESP32-CAM
      ↓
Run face_recognition.compare_faces()
      ↓
Known person?  →  YES → Green LED + "Welcome [Name]" on LCD
               →  NO  → Red LED + Telegram alert + snapshot saved
```

---

### Module 4 — Flask Backend (`pi/app.py`)

REST API endpoints:

| Method | Endpoint | Description |
|---|---|---|
| GET | `/` | Dashboard UI |
| GET | `/api/status` | Latest sensor readings |
| GET | `/api/events` | Event history |
| GET | `/api/snapshots` | List saved snapshots |
| POST | `/api/door/lock` | Lock door command |
| POST | `/api/door/unlock` | Unlock door command |
| POST | `/api/lights/toggle` | Toggle room LEDs |
| GET | `/stream` | ESP32-CAM proxy stream |
| WS | `/ws` | WebSocket for live updates |

---

### Module 5 — Database (`pi/database.py`)

SQLite tables:

```sql
events(id, timestamp, type, description, snapshot_path)
-- Types: MOTION, FACE_KNOWN, FACE_UNKNOWN, DOOR_LOCK, DOOR_UNLOCK, ROOM_OCCUPIED, ROOM_EMPTY

sensor_log(id, timestamp, door_dist, room_dist, ir_motion, door_locked)
-- Logged every 5 seconds for dashboard charts

face_log(id, timestamp, person_name, confidence, snapshot_path)
-- Every face detection attempt
```

---

### Module 6 — Raspberry Pi Parallel LCD (`pi/lcd_parallel.py`)

Drives a standard HD44780 16x2 LCD connected directly to Raspberry Pi GPIO in 4‑bit mode.

| LCD Pin | Raspberry Pi GPIO (BCM) | Physical Pin |
|---|---|---|
| RS | GPIO22 | Pin 15 |
| EN | GPIO23 | Pin 16 |
| D4 | GPIO24 | Pin 18 |
| D5 | GPIO25 | Pin 22 |
| D6 | GPIO26 | Pin 37 |
| D7 | GPIO27 | Pin 13 |
| VCC | 5V | Pin 2/4 |
| GND | GND | Pin 6/9/... |
| Vo | Potentiometer (10k) wiper | Contrast adj. |
| LED+ | 5V via 220Ω | Pin 2/4 |
| LED- | GND | — |
| RW | GND | Write-only |

This LCD mirrors the Arduino I2C LCD — both show the same door status, motion alerts, and welcome messages. The Pi drives its own LCD directly via GPIO so both displays update simultaneously from the same backend logic.

---

## Setup & Installation

### 1. Raspberry Pi Setup

```bash
# Update system
sudo apt update && sudo apt upgrade -y

# Install system dependencies (required for OpenCV, dlib, face_recognition)
sudo apt install -y python3-venv python3-pip cmake              \
                    libopenblas-dev liblapack-dev               \
                    libatlas-base-dev                           \
                    libjpeg-dev libtiff5-dev libpng-dev         \
                    libavcodec-dev libavformat-dev              \
                    libswscale-dev libv4l-dev                   \
                    libxvidcore-dev libx264-dev                 \
                    libfontconfig1-dev libcairo2-dev            \
                    libgdk-pixbuf2.0-dev libpango1.0-dev        \
                    libgtk2.0-dev libgtk-3-dev                  \
                    libhdf5-dev libhdf5-serial-dev              \
                    libqt5gui5 libqt5webkit5 libqt5test5        \
                    python3-pyqt5 python3-dev

# Clone project
git clone https://github.com/yourname/smart-home.git
cd smart-home

# Create and activate virtual environment
python3 -m venv venv
source venv/bin/activate

# Upgrade pip + install dependencies
pip install --upgrade pip setuptools wheel
pip install -r requirements.txt
```

> **Note:** `face_recognition` pulls in `dlib` which compiles from source on Raspberry Pi.
> On a Pi 4 this takes ~40 minutes. To skip face recognition and run in mock mode,
> comment out or remove the `face_recognition` line in `requirements.txt`.

### 2. Configure Settings (`pi/config.py`)

```python
SERIAL_PORT     = "/dev/ttyUSB0"   # Arduino serial port
SERIAL_BAUD     = 9600
ESP32_CAM_IP    = "192.168.1.x"    # Your ESP32-CAM IP
TELEGRAM_TOKEN  = "your_bot_token"
TELEGRAM_CHAT_ID = "your_chat_id"
DOOR_THRESHOLD  = 50               # cm — presence detected under this distance
ROOM_THRESHOLD  = 100              # cm — occupied under this distance
```

### 3. Upload Arduino Code

```bash
# Open arduino/main.ino in Arduino IDE
# Select Board: Arduino Uno (or Nano)
# Upload to board
```

### 4. Upload ESP32-CAM Code

```bash
# Open espcam/stream.ino in Arduino IDE
# Select Board: AI Thinker ESP32-CAM
# Set your WiFi credentials in the sketch
# Upload via FTDI programmer
```

### 5. Register Known Faces

```bash
# Create folder for each authorized person
mkdir -p pi/known_faces/YourName
# Add 3-5 clear photos of their face
cp photo1.jpg pi/known_faces/YourName/
```

### 6. Run the System

```bash
source venv/bin/activate        # Activate virtual environment
cd pi
python serial_reader.py &       # Start reading Arduino in background
python telegram_bot.py &        # Start Telegram bot in background
python app.py                   # Start Flask dashboard
```

Dashboard available at: **http://raspberrypi.local:5000**

---

## Dashboard

The web dashboard provides a full command center view:

| Section | Content |
|---|---|
| **Live Feed** | ESP32-CAM MJPEG stream |
| **Door Control** | Lock/Unlock button + current status |
| **Room Status** | Occupancy indicator + distance reading |
| **Motion Log** | Live event feed with timestamps |
| **Face Log** | Recognition history (name, time, photo) |
| **Snapshots** | Gallery of motion-triggered captures |
| **Light Control** | Auto/Manual toggle + LED status |
| **Energy** | Estimated hours and wattage used |
| **Charts** | Occupancy over time, event frequency |

---

## Face Detection

### How It Works

1. **Enrollment** — Place 3–5 photos of each authorized person in `known_faces/<Name>/`
2. **Detection** — When door sensor triggers, Pi grabs a frame from ESP32-CAM
3. **Comparison** — `face_recognition` encodes the face and compares to known faces
4. **Action** — System responds based on match confidence (threshold: 0.6)

### Confidence Levels

| Result | Threshold | Action |
|---|---|---|
| Known Person | distance < 0.5 | Green LED, welcome on LCD, log entry |
| Uncertain | 0.5 – 0.6 | Yellow LED, manual review prompt |
| Unknown | distance > 0.6 | Red LED, Telegram alert with photo |

### Adding New Authorized Persons

```bash
mkdir pi/known_faces/NewPersonName
# Copy photos into that folder (jpg/png, clear face, good lighting)
# Restart app.py — faces are reloaded automatically
```

---

## Telegram Bot

### Setup

1. Create a bot via [@BotFather](https://t.me/botfather) on Telegram:
   - Send `/newbot` → choose a name → choose a username
   - Copy the **token** (e.g. `123456:ABCDEF...`)

2. Set the token — either in `.env` (recommended) or directly in `config.py`:

   ```
   # Create .env from template
   cp .env.example .env
   # Edit .env and paste your token:
   TELEGRAM_TOKEN=123456:ABCDEF...
   ```

3. Start the system (`python app.py`) — the bot begins polling

4. Open Telegram and send `/start` to your bot — the bot replies with your **chat ID**

5. Copy the chat ID into `.env`:
   ```
   TELEGRAM_CHAT_ID=123456789
   ```
   Or into `config.py` if not using `.env`.

> **How chat ID works:** If not set, the bot auto-detects it on `/start` and uses it for the session.
> Set it in `.env` to persist it across restarts.

### Alert Types

| Event | Message |
|---|---|
| Motion at door | "🚨 Motion detected at front door!" + snapshot |
| Unknown person | "⚠️ Unknown person detected!" + face photo |
| Known person | "✅ [Name] has arrived home" |
| Room occupied | "🏠 Room is now occupied" |
| Room empty | "💤 Room is now empty" |

### Two-Way Commands

Send these messages to your bot to control the home:

| Command | Action |
|---|---|
| `/lock` | Lock the front door |
| `/unlock` | Unlock the front door |
| `/status` | Get current sensor readings |
| `/snapshot` | Get latest camera snapshot |
| `/lights on` | Turn on room LEDs |
| `/lights off` | Turn off room LEDs |

---

## Build Roadmap

### Week 1 — Hardware & Sensors
- [ ] Wire Arduino with all sensors (HC-SR04 x2, IR, Servo, LEDs, LCD)
- [ ] Upload and test `arduino/main.ino`
- [ ] Verify serial output on Raspberry Pi
- [ ] Test ESP32-CAM stream

### Week 2 — Backend & Database
- [ ] Build `serial_reader.py` to parse Arduino data
- [ ] Set up SQLite database schema
- [ ] Build Flask API endpoints
- [ ] Basic HTML dashboard showing live sensor data

### Week 3 — Face Detection & Camera
- [ ] Integrate ESP32-CAM stream into dashboard
- [ ] Implement face enrollment (known_faces folder)
- [ ] Build `face_detection.py` with OpenCV
- [ ] Connect detection results to LED/LCD/servo actions

### Week 4 — Telegram, Polish & Extras
- [ ] Set up Telegram bot and alerts
- [ ] Add two-way bot commands
- [ ] Polish dashboard UI (charts, gallery, event log)
- [ ] Add energy usage estimator
- [ ] Testing and documentation

---

## ⭐ Bonus Features (Extra Credit)

| Feature | Description | Difficulty |
|---|---|---|
| Guest Mode | Temporary unlock with auto re-lock timer | Medium |
| QR Code Access | Scan QR to unlock door | Medium |
| Daily Report | Auto-generated PDF summary of day's events | Medium |
| Voice Feedback | Pi speaker announces visitor names | Easy |
| Anomaly Detection | Alert if unusual motion patterns detected | Hard |
| Mobile Responsive | Dashboard works on phone screen | Easy |

---

## Python Dependencies (`requirements.txt`)

```
flask
flask-socketio
pyserial
opencv-python
face_recognition
Pillow
requests
python-telegram-bot
dlib
numpy
```

---

## Notes

- All times are stored in local timezone of the Raspberry Pi
- Snapshots are saved as `static/snapshots/YYYY-MM-DD_HH-MM-SS.jpg`
- The system runs fully offline — no cloud services required
- Face recognition runs on CPU (slower but private and free)
- Tested on Raspberry Pi 4 (2GB RAM minimum recommended for face recognition)

---

*Smart Home Command Center — IoT Prototype Project*
