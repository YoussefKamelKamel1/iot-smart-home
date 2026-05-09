# How to Run the Smart Home Project

Everything you need to get the full system running:
**Laptop face server → Raspberry Pi dashboard → Telegram bot → AWS cloud**.

---

## System Overview

```
[Raspberry Pi 192.168.137.69]
  Reads GPIO sensors (HC-SR04, IR, servo, LEDs, LCD)
  Serves dashboard at http://192.168.137.69:5000
  Sends alerts via Telegram
  Publishes sensor data to AWS IoT Core (MQTT)
        |
        | HTTP POST /detect
        v
[Laptop 192.168.137.1]
  face_camsvr.py — captures webcam, runs face recognition
  Listens at http://192.168.137.1:5001
        |
        v
[AWS IoT Core]
  Endpoint: a1vocgwhv8culn-ats.iot.us-east-1.amazonaws.com
  Topic: smart-home/pi/sensors
```

**Start order: Laptop face server FIRST, then Pi app.**

---

## Step 1 — Start the Laptop Face Server

Open a terminal in the `laptop/` directory.

```bat
cd c:\projects\iot-smart-home\laptop
conda activate ai_research
python face_camsvr.py
```

> The face server runs in the **ai_research** conda environment
> (at `C:\Dev\miniconda3\envs\ai_research\`), which has Python 3.11,
> opencv, numpy, flask, dlib, and face_recognition installed.

You should see:
```
[FaceServer] Loaded N cached encodings
[FaceServer] Warming up camera...
[CamServer] Camera ready (640x480)
[FaceServer] Listening on http://0.0.0.0:5001
```

The server is now accessible at **http://192.168.137.1:5001** from the Pi.

### Add known faces (so it recognises people)

Create one folder per person inside `laptop\known_faces\`:

```
laptop\
  known_faces\
    Youssef\
      photo1.jpg
      photo2.jpg
    AnotherPerson\
      photo.jpg
```

Then reload: `POST http://localhost:5001/reload`
Or just restart face_camsvr.py.

### Face server config (`laptop\.env`)

| Variable              | Default | What it does                        |
|-----------------------|---------|-------------------------------------|
| `CAMERA_INDEX`        | 0       | 0 = built-in webcam, 1 = external   |
| `MATCH_TOLERANCE`     | 0.6     | Lower = stricter match              |
| `CAMERA_WIDTH`        | 640     | Capture resolution width            |
| `CAMERA_HEIGHT`       | 480     | Capture resolution height           |
| `CAMERA_WARMUP_FRAMES`| 30      | Frames discarded before detecting   |
| `PORT`                | 5001    | Server port                         |
| `HOST`                | 0.0.0.0 | Listen on all interfaces            |

---

## Step 2 — Start the Pi App

SSH into the Pi (from PowerShell / CMD):

```
ssh pi@192.168.137.69
password: pi
```

Then run:

```bash
cd /home/pi/pi_standalone
source venv/bin/activate
python app.py
```

You should see:
```
[LCD] Initialized          (or [LCD] Mock mode if no LCD wired)
[Sensors] RPi.GPIO initialized (BCM mode)
[FaceClient] Laptop server OK — known: [...]
[TelegramBot] Initialized — send /start on Telegram
[MQTTBridge] Connecting to AWS IoT Core...
[MQTTBridge] Connected to AWS IoT Core
[App] Background tasks started
[App] Face server: http://192.168.137.1:5001
[App] MQTT: enabled
[App] Smart Home Standalone running at http://0.0.0.0:5000
```

---

## Step 3 — Open the Dashboard

In your browser: **http://192.168.137.69:5000**

The dashboard shows:
- Live door and room distance readings (charts)
- Door lock/unlock button
- Room occupancy status
- Smart lighting controls (auto / on / off)
- Face detection trigger button
- Real-time event log
- Face recognition log
- Snapshots

---

## Step 4 — Set Up Telegram Bot

1. Open Telegram and search for your bot (created via @BotFather)
2. Send `/start` to the bot
3. The bot replies with your Chat ID (already set in `.env`)

### Bot commands

| Command    | What it does                 |
|------------|------------------------------|
| `/start`   | Show menu + confirm Chat ID  |
| `/status`  | Live sensor readings         |
| `/lock`    | Lock the door                |
| `/unlock`  | Unlock the door              |
| `/lights on` | Turn LEDs on               |
| `/lights off`| Turn LEDs off              |

You will automatically receive alerts when:
- A person is detected at the door
- A known or unknown face is recognised
- The room becomes occupied or empty
- The door is locked/unlocked

---

## Step 5 — AWS IoT Core (already configured)

The Pi automatically connects to AWS on startup if `MQTT_ENDPOINT` is
set in `.env` (it is). No action needed.

**To verify in AWS Console:**
1. Go to AWS IoT Core → Test → MQTT test client
2. Subscribe to `smart-home/#`
3. You should see sensor payloads arriving every second

**To send a command from the cloud:**
Publish to `smart-home/pi/command`:
```json
{ "action": "lock" }
{ "action": "unlock" }
```

---

## Pi Environment Reference

| Item             | Value                                      |
|------------------|--------------------------------------------|
| SSH address      | pi@192.168.137.69  (password: pi)          |
| App directory    | /home/pi/pi_standalone/                    |
| Python venv      | source /home/pi/pi_standalone/venv/bin/activate |
| Start command    | python app.py                              |
| Dashboard URL    | http://192.168.137.69:5000                 |
| .env             | /home/pi/pi_standalone/.env                |
| Certs            | /home/pi/pi_standalone/certs/              |

---

## Laptop Reference

| Item             | Value                                                    |
|------------------|----------------------------------------------------------|
| Server script    | c:\projects\iot-smart-home\laptop\face_camsvr.py         |
| venv activate    | venv\Scripts\activate                                    |
| Server URL       | http://192.168.137.1:5001                                |
| .env             | c:\projects\iot-smart-home\laptop\.env                   |
| Known faces dir  | c:\projects\iot-smart-home\laptop\known_faces\           |

---

## Troubleshooting

### Pi dashboard won't load
- Confirm `python app.py` is running on the Pi
- Confirm you're on the same network as the Pi
- Try `curl http://192.168.137.69:5000/api/status`

### Face server not reachable from Pi
- Confirm `face_camsvr.py` is running on the laptop
- The laptop's firewall may be blocking port 5001
  → Windows Defender Firewall → Allow an app → add Python

### "Face detection server unreachable" in dashboard
- The laptop face server is not running, or the Pi can't reach 192.168.137.1:5001
- Check `FACE_SERVER_URL` in `/home/pi/pi_standalone/.env`

### MQTT shows as disabled
- Confirm `MQTT_ENDPOINT` is set (not commented out) in Pi `.env`
- Check cert files are present: `ls /home/pi/pi_standalone/certs/`
- Check AWS IoT Core policy allows `connect`, `publish`, `subscribe`

### Telegram bot not responding
- Send `/start` first — the bot needs to know your Chat ID
- Check `TELEGRAM_TOKEN` in Pi `.env`
- The bot only responds to the configured Chat ID

### Sensors show 999 cm (wrong)
- Check GPIO wiring against `WIRING_STANDALONE.md`
- HC-SR04 echo pin needs a voltage divider (5V → 3.3V)
- Run `python app.py` and watch the console for sensor errors

### Camera not starting on laptop
- Only one process can own the webcam at a time
- Close any other apps using the camera
- Change `CAMERA_INDEX=1` in `laptop\.env` if built-in isn't working

---

## Quick Re-deploy (if you change code on PC)

```bat
REM From the laptop, run this to push updated Pi files:
"C:\Program Files\PuTTY\pscp" -pw pi -batch ^
  -hostkey "ssh-ed25519 255 SHA256:Ek4I4bIrS+HsV5HHDtbxQ0Zqk7eGmAhsiDA80VQ/63o" ^
  -r "C:\projects\iot-smart-home\pi_standalone" ^
  pi@192.168.137.69:/home/pi/
```

Then restart the Pi app:

```bash
ssh pi@192.168.137.69
cd /home/pi/pi_standalone && source venv/bin/activate && python app.py
```
