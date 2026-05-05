# Smart Home Standalone - Cloud Connection Guide
## AWS IoT Core + MQTT Integration

This guide explains how to connect the standalone Raspberry Pi module to AWS IoT Core. The cloud configuration is **identical** to the original `pi/app.py` module — same MQTT topics, same cert structure, same protocol. No cloud config changes needed.

---

## Table of Contents
1. [Prerequisites](#prerequisites)
2. [AWS IoT Core Setup](#aws-iot-core-setup)
3. [Certificate Setup](#certificate-setup)
4. [Environment Configuration](#environment-configuration)
5. [MQTT Topic Structure](#mqtt-topic-structure)
6. [Testing Cloud Connectivity](#testing-cloud-connectivity)
7. [AWS Services Integration (Optional)](#aws-services-integration-optional)
8. [Troubleshooting](#troubleshooting)

---

## Prerequisites

- An **AWS account** with billing enabled (IoT Core has a generous free tier)
- Your Raspberry Pi has internet access
- The `paho-mqtt` Python library installed (`pip install paho-mqtt`)
- AWS CLI installed on your development machine (optional, for convenience)

---

## AWS IoT Core Setup

### Step 1: Create a Thing

1. Go to [AWS IoT Core Console](https://console.aws.amazon.com/iot)
2. Navigate to **Manage → All devices → Things**
3. Click **Create things** → **Create single thing**
4. Name: `smart-home-pi` (matches `MQTT_CLIENT_ID` in `config.py`)
5. Leave "Unnamed shadow" as "No shadow" (we don't use Device Shadows)
6. Click **Next**

### Step 2: Generate Certificates

1. Choose **Auto-generate new certificate (recommended)**
2. Click **Next**

### Step 3: Attach Policy

1. If you have an existing policy, select it. Otherwise click **Create policy**.
2. For a new policy, use:

**Policy Name:** `smart-home-policy`

**Policy Document:**
```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": "iot:Connect",
      "Resource": "arn:aws:iot:us-east-1:123456789012:client/smart-home-pi"
    },
    {
      "Effect": "Allow",
      "Action": "iot:Publish",
      "Resource": "arn:aws:iot:us-east-1:123456789012:topic/smart-home/pi/sensors"
    },
    {
      "Effect": "Allow",
      "Action": "iot:Subscribe",
      "Resource": "arn:aws:iot:us-east-1:123456789012:topicfilter/smart-home/+/command"
    },
    {
      "Effect": "Allow",
      "Action": "iot:Receive",
      "Resource": "arn:aws:iot:us-east-1:123456789012:topic/smart-home/+/command"
    }
  ]
}
```

> Replace `us-east-1` with your AWS region and `123456789012` with your AWS account ID.

3. Attach the policy and click **Create thing**.

### Step 4: Download Certificates

After creating the thing, **download these 3 files immediately** (this is the only time AWS shows the private key):

1. **Device certificate** → Save as `certificate.pem.crt`
2. **Public key file** → Not needed for this project
3. **Private key file** → Save as `private.pem.key`
4. **Root CA** → Download Amazon Root CA 1 (RSA 2048) → Save as `AmazonRootCA1.pem`

### Step 5: Get Your Endpoint

1. In AWS IoT Console, go to **Settings**
2. Copy your **Device data endpoint** (format: `xxxxxxxxxxxxxx-ats.iot.us-east-1.amazonaws.com`)
3. Keep this — you'll need it for the `.env` file.

---

## Certificate Setup

Place the 3 certificate files on your Raspberry Pi:

```
pi_standalone/
├── certs/
│   ├── AmazonRootCA1.pem         # AWS Root CA certificate
│   ├── certificate.pem.crt       # Device certificate
│   └── private.pem.key           # Private key
├── config.py
├── app.py
└── ...
```

### Steps:

```bash
# On your Raspberry Pi, inside the pi_standalone/ directory:
mkdir -p certs

# Copy the files from your download location using scp:
#   scp certificate.pem.crt pi@raspberrypi:~/pi_standalone/certs/
#   scp private.pem.key      pi@raspberrypi:~/pi_standalone/certs/
#   scp AmazonRootCA1.pem    pi@raspberrypi:~/pi_standalone/certs/

# Secure the private key:
chmod 600 certs/private.pem.key
chmod 644 certs/certificate.pem.crt
chmod 644 certs/AmazonRootCA1.pem
```

> **IMPORTANT:** Add the certs/ directory to `.gitignore`:
> ```
> certs/
> *.pem
> *.key
> *.crt
> ```

---

## Environment Configuration

Edit your `.env` file (in the project root, shared by all modules):

```bash
# MQTT / AWS IoT Core
MQTT_ENDPOINT=xxxxxxxxxxxxxx-ats.iot.us-east-1.amazonaws.com

# Telegram
TELEGRAM_TOKEN=123456789:ABCDEFGHIJKLMNOPQRSTUVWXYZ
TELEGRAM_CHAT_ID=123456789

# Face Detection (laptop server IP)
FACE_SERVER_URL=http://192.168.1.50:5001
```

If `MQTT_ENDPOINT` is not set, MQTT is disabled and the system runs without cloud connectivity.

---

## MQTT Topic Structure

| Direction      | Topic                    | QoS | Payload                                   |
|----------------|--------------------------|-----|-------------------------------------------|
| Pi → Cloud     | `smart-home/pi/sensors`  | 1   | `{"door_dist":45,"room_dist":120,"ir_motion":1,"door_locked":true,"timestamp":"2025-..."}` |
| Cloud → Pi     | `smart-home/+/command`   | 0   | `{"action":"lock"}` or `{"action":"unlock"}` |
| Cloud → Pi     | `smart-home/+/command`   | 0   | *(extensible — add more actions as needed)* |

**Publication rate:** Every 1 second (configurable via `CLOUD_PUBLISH_INTERVAL` in `config.py`).

**Message format** is identical to the original `pi/app.py` module. No changes needed in cloud-side processing (IoT Rules, Lambda, etc.).

---

## Testing Cloud Connectivity

### 1. Test from Pi (Python MQTT)

```python
# test_mqtt.py — run from pi_standalone/ directory
import json
import paho.mqtt.client as mqtt

ENDPOINT = "xxxxxxxxxxxxxx-ats.iot.us-east-1.amazonaws.com"
CA = "certs/AmazonRootCA1.pem"
CERT = "certs/certificate.pem.crt"
KEY = "certs/private.pem.key"

client = mqtt.Client(client_id="test-pi")
client.tls_set(ca_certs=CA, certfile=CERT, keyfile=KEY)

def on_connect(client, userdata, flags, rc):
    print(f"Connected: rc={rc}")
    client.publish("smart-home/pi/sensors", json.dumps({
        "door_dist": 45,
        "room_dist": 120,
        "ir_motion": 0,
        "door_locked": True,
        "timestamp": "2025-01-01T00:00:00"
    }), qos=1)

client.on_connect = on_connect
client.connect(ENDPOINT, 8883, 60)
client.loop_forever()
```

### 2. Monitor from AWS Console

1. Go to AWS IoT Core → **Test → MQTT test client**
2. Subscribe to topic: `smart-home/#`
3. You should see sensor data appearing every second from the Pi.

### 3. Send Commands from AWS Console

1. In MQTT test client, publish to topic: `smart-home/pi/command`
2. Payload: `{"action": "unlock"}`
3. The Pi should receive this and unlock the door.

---

## AWS Services Integration (Optional)

The original system includes these AWS services (unchanged for standalone module):

### IoT Rule → DynamoDB (Sensor Logs)

Create an IoT Rule to store sensor data in DynamoDB:

```sql
SELECT door_dist, room_dist, ir_motion, door_locked, timestamp
FROM 'smart-home/pi/sensors'
```

**Action:** Insert into DynamoDB table `SmartHomeSensorData`.

### IoT Rule → SNS (Alerts)

Create an IoT Rule for critical events:
```sql
SELECT * FROM 'smart-home/pi/sensors' WHERE door_dist < 50
```

**Action:** Publish to SNS topic → Email/SMS notification.

### CloudWatch Dashboard

Create a custom CloudWatch dashboard with metrics from your IoT data (via IoT Rules → CloudWatch metrics).

---

## Troubleshooting

| Symptom                              | Check                                              |
|--------------------------------------|----------------------------------------------------|
| `Connection refused` / timeout       | Endpoint URL correct? Pi has internet?             |
| `Connection failed, rc=2`            | Certificates are valid? Not expired?               |
| `Connection failed, rc=4`            | Wrong client ID? Policy attached to certificate?   |
| `Connection failed, rc=5`            | TLS issue — check CA cert is correct AmazonRootCA1 |
| Connected but no publish             | Policy allows publish to `smart-home/pi/sensors`?  |
| Connected but no receive             | Policy allows subscribe to `smart-home/+/command`? |
| Certificate expired                  | Re-generate in AWS IoT Console, re-download        |
| `paho-mqtt not installed`            | `pip install paho-mqtt`                            |
| MQTT disabled in config              | Set `MQTT_ENDPOINT` env var in `.env` file         |

### AWS IoT Policy Validation

Use the AWS IoT Policy Validator:
```bash
aws iot get-policy --policy-name smart-home-policy
```

Or check in console: **AWS IoT → Security → Policies → smart-home-policy**.

---

## Architecture Overview

```
┌──────────────────┐                    ┌──────────────────────┐
│  Raspberry Pi    │                    │    Laptop            │
│                  │                    │                      │
│  HC-SR04 (door)  │                    │  face_camsvr.py      │
│  HC-SR04 (room)  │                    │  :5001               │
│  IR Motion       │    HTTP POST       │  ┌─────────────┐    │
│  Servo (lock)    │ ◄── /detect ──────►│  │ Webcam      │    │
│  LEDs (status)   │                    │  │ Capture     │    │
│  LCD (display)   │    returns:        │  └──────┬──────┘    │
│                  │    {"result":".."} │         │            │
│  app.py :5000    │                    │  ┌──────▼──────┐    │
│  ┌────────────┐  │                    │  │ Face        │    │
│  │ Dashboard  │  │                    │  │ Detection   │    │
│  │ :5000      │  │                    │  │ (dlib)      │    │
│  └────────────┘  │                    │  └─────────────┘    │
│                  │                    │                      │
│  ┌────────────┐  │                    └──────────────────────┘
│  │ MQTT Bridge │──┼──── TLS:8883 ────┐
│  │ (paho-mqtt) │  │                  │
│  └────────────┘  │              ┌────▼──────────────┐
│                  │              │  AWS IoT Core     │
└──────────────────┘              │  ┌──────────────┐ │
                                  │  │ Device       │ │
                                  │  │ Gateway      │ │
                                  │  └──────┬───────┘ │
                                  │         │         │
                                  │  ┌──────▼───────┐ │
                                  │  │ IoT Rules    │ │
                                  │  └──┬───────┬───┘ │
                                  │     │       │     │
                                  └─────┼───────┼─────┘
                                        │       │
                                  ┌─────▼──┐ ┌──▼─────┐
                                  │DynamoDB│ │  SNS   │
                                  └────────┘ └────────┘
```

This is **identical** to the original architecture — the standalone Pi module replaces Arduino+ESP32 but produces the same MQTT data stream on the same topics.
