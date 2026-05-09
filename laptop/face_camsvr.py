"""
Smart Home - Laptop Camera + Face Detection Server + Cloud Bridge
-----------------------------------------------------------------
Combined server: webcam face detection AND cloud relay for the Pi.

The Pi has no internet — this server proxies Telegram alerts and MQTT
sensor publishing on its behalf over the local network.

Start:   python face_camsvr.py
Listens: http://0.0.0.0:5001

Face detection endpoints:
  POST /detect    — capture webcam frame + detect → {"result": ..., "confidence": ...}
  GET  /status    — health check + known names
  POST /register  — register a new face from uploaded image
  POST /reload    — reload known_faces from disk

Cloud bridge endpoints (Pi → Laptop → Internet):
  POST /event     — Pi sends alert text; laptop forwards to Telegram + MQTT
  POST /sensors   — Pi sends sensor data; laptop publishes to MQTT
  GET  /cloud     — cloud bridge health (MQTT connected, Telegram configured)
"""

import json
import os
import pickle
import threading
import time

import requests
from dotenv import load_dotenv

load_dotenv(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".env"))

import numpy as np
import cv2
from flask import Flask, request, jsonify

import face_recognition

# ---- Face / camera config (overridable via .env) ----
KNOWN_FACES_DIR = os.path.join(
    os.path.dirname(os.path.abspath(__file__)), "known_faces"
)
ENC_FILE = os.path.join(
    os.path.dirname(os.path.abspath(__file__)), "face_encodings.pkl"
)
MATCH_TOLERANCE = float(os.getenv("MATCH_TOLERANCE", "0.6"))
CAMERA_INDEX = int(os.getenv("CAMERA_INDEX", "0"))
CAMERA_WARMUP_FRAMES = int(os.getenv("CAMERA_WARMUP_FRAMES", "30"))
CAMERA_WIDTH = int(os.getenv("CAMERA_WIDTH", "640"))
CAMERA_HEIGHT = int(os.getenv("CAMERA_HEIGHT", "480"))
HOST = os.getenv("HOST", "0.0.0.0")
PORT = int(os.getenv("PORT", "5001"))

# ---- S3 snapshot config (from .env) ----
S3_BUCKET        = os.getenv("S3_BUCKET", "")
AWS_ACCESS_KEY   = os.getenv("AWS_ACCESS_KEY_ID", "")
AWS_SECRET_KEY   = os.getenv("AWS_SECRET_ACCESS_KEY", "")
AWS_REGION       = os.getenv("AWS_REGION", "us-east-1")

# ---- Cloud bridge config (from .env) ----
TELEGRAM_TOKEN   = os.getenv("TELEGRAM_TOKEN", "")
TELEGRAM_CHAT_ID = os.getenv("TELEGRAM_CHAT_ID", "")
MQTT_ENDPOINT    = os.getenv("MQTT_ENDPOINT", "")
_BASE = os.path.dirname(os.path.abspath(__file__))
MQTT_CA_PATH   = os.getenv("MQTT_CA_PATH",   os.path.join(_BASE, "..", "pi_standalone", "certs", "AmazonRootCA1.pem"))
MQTT_CERT_PATH = os.getenv("MQTT_CERT_PATH", os.path.join(_BASE, "..", "pi_standalone", "certs", "certificate.pem.crt"))
MQTT_KEY_PATH  = os.getenv("MQTT_KEY_PATH",  os.path.join(_BASE, "..", "pi_standalone", "certs", "private.pem.key"))

# ---- MQTT state ----
_mqtt_client    = None
_mqtt_connected = False
_mqtt_lock      = threading.Lock()


def _init_mqtt():
    global _mqtt_client, _mqtt_connected
    if not MQTT_ENDPOINT:
        print("[CloudBridge] MQTT_ENDPOINT not set — MQTT disabled")
        return
    try:
        import paho.mqtt.client as mqtt

        def _on_connect(client, userdata, flags, rc, properties=None):
            global _mqtt_connected
            if rc == 0:
                _mqtt_connected = True
                print("[CloudBridge] MQTT connected to AWS IoT Core")
            else:
                print(f"[CloudBridge] MQTT connect failed: rc={rc}")

        try:
            client = mqtt.Client(
                callback_api_version=mqtt.CallbackAPIVersion.VERSION2,
                client_id="smarthome-laptop",
            )
        except AttributeError:
            client = mqtt.Client(client_id="smarthome-laptop")

        client.tls_set(
            ca_certs=MQTT_CA_PATH,
            certfile=MQTT_CERT_PATH,
            keyfile=MQTT_KEY_PATH,
        )
        client.on_connect = _on_connect
        client.connect(MQTT_ENDPOINT, 8883, 60)
        client.loop_start()
        with _mqtt_lock:
            _mqtt_client = client
        print(f"[CloudBridge] MQTT connecting to {MQTT_ENDPOINT}…")
    except Exception as e:
        print(f"[CloudBridge] MQTT init error: {e}")


_resolved_chat_id = TELEGRAM_CHAT_ID  # may be updated by _resolve_chat_id()


def _resolve_chat_id():
    """Pull the real chat ID from the bot's latest update if .env value fails."""
    global _resolved_chat_id
    if not TELEGRAM_TOKEN:
        return
    try:
        upd = requests.get(
            f"https://api.telegram.org/bot{TELEGRAM_TOKEN}/getUpdates",
            timeout=5,
        ).json()
        for u in reversed(upd.get("result", [])):
            chat = u.get("message", {}).get("chat", {})
            if chat.get("id"):
                _resolved_chat_id = str(chat["id"])
                print(f"[CloudBridge] Resolved Telegram chat_id={_resolved_chat_id}")
                return
    except Exception:
        pass


def _send_telegram(message):
    global _resolved_chat_id
    if not TELEGRAM_TOKEN:
        return False
    # Retry with resolved chat ID if the configured one fails
    for chat_id in dict.fromkeys([_resolved_chat_id, TELEGRAM_CHAT_ID]):
        if not chat_id:
            continue
        try:
            resp = requests.post(
                f"https://api.telegram.org/bot{TELEGRAM_TOKEN}/sendMessage",
                json={"chat_id": chat_id, "text": message},
                timeout=6,
            )
            if resp.ok:
                _resolved_chat_id = chat_id
                return True
            err = resp.json().get("description", "")
            if "chat not found" in err or "user not found" in err:
                # Bot not started — try pulling from getUpdates
                _resolve_chat_id()
            else:
                print(f"[CloudBridge] Telegram error: {err}")
        except Exception as e:
            print(f"[CloudBridge] Telegram error: {e}")
    return False


def _mqtt_publish(topic, data):
    with _mqtt_lock:
        client = _mqtt_client
    if client and _mqtt_connected:
        try:
            client.publish(topic, json.dumps(data), qos=1, retain=False)
            return True
        except Exception as e:
            print(f"[CloudBridge] MQTT publish error: {e}")
    return False


# ---- S3 Snapshot Upload ----

_s3_client = None


def _init_s3():
    global _s3_client
    if not S3_BUCKET or not AWS_ACCESS_KEY:
        print("[S3] Not configured — snapshot upload disabled")
        return
    try:
        import boto3
        _s3_client = boto3.client(
            "s3",
            region_name=AWS_REGION,
            aws_access_key_id=AWS_ACCESS_KEY,
            aws_secret_access_key=AWS_SECRET_KEY,
        )
        print(f"[S3] Ready — bucket: {S3_BUCKET}")
    except Exception as e:
        print(f"[S3] Init error: {e}")


def _upload_snapshot(frame, folder):
    """Encode a BGR OpenCV frame as JPEG and upload to S3. Runs in a thread."""
    if _s3_client is None or not S3_BUCKET:
        return
    try:
        import uuid
        from datetime import datetime
        ts  = datetime.now().strftime("%Y%m%d_%H%M%S")
        uid = uuid.uuid4().hex[:6]
        key = f"{folder}/{ts}_{uid}.jpg"
        _, buf = cv2.imencode(".jpg", frame, [cv2.IMWRITE_JPEG_QUALITY, 85])
        _s3_client.put_object(
            Bucket=S3_BUCKET,
            Key=key,
            Body=buf.tobytes(),
            ContentType="image/jpeg",
        )
        print(f"[S3] Uploaded {key}")
    except Exception as e:
        print(f"[S3] Upload error: {e}")

# ---- DynamoDB + SNS ----

_dynamo  = None
_sns     = None
_sns_arn = None
_last_sensor_write = 0   # throttle DynamoDB sensor writes to every 5s


def _init_dynamo_sns():
    global _dynamo, _sns, _sns_arn
    if not AWS_ACCESS_KEY:
        print("[DynamoDB/SNS] No AWS credentials — disabled")
        return
    try:
        import boto3
        _dynamo = boto3.client(
            "dynamodb", region_name=AWS_REGION,
            aws_access_key_id=AWS_ACCESS_KEY, aws_secret_access_key=AWS_SECRET_KEY,
        )
        _sns = boto3.client(
            "sns", region_name=AWS_REGION,
            aws_access_key_id=AWS_ACCESS_KEY, aws_secret_access_key=AWS_SECRET_KEY,
        )
        # Discover the SmartHomeAlerts topic ARN
        paginator = _sns.get_paginator("list_topics")
        for page in paginator.paginate():
            for t in page["Topics"]:
                if "SmartHomeAlerts" in t["TopicArn"]:
                    _sns_arn = t["TopicArn"]
                    break
        print(f"[DynamoDB] Ready")
        print(f"[SNS] SmartHomeAlerts ARN: {_sns_arn or 'NOT FOUND'}")
    except Exception as e:
        print(f"[DynamoDB/SNS] Init error: {e}")


def _write_sensor_event(data):
    global _last_sensor_write
    if not _dynamo:
        return
    now = time.time()
    if now - _last_sensor_write < 5:   # write at most every 5 seconds
        return
    _last_sensor_write = now
    try:
        from datetime import datetime
        _dynamo.put_item(
            TableName="SmartHomeSensorEvents",
            Item={
                "device_id":  {"S": "SmartHomePi"},
                "timestamp":  {"S": data.get("timestamp", datetime.now().isoformat())},
                "door_dist":  {"N": str(data.get("door_dist",  999))},
                "room_dist":  {"N": str(data.get("room_dist",  999))},
                "ir_motion":  {"N": str(data.get("ir_motion",  0))},
                "door_locked":{"BOOL": bool(data.get("door_locked", True))},
            },
        )
    except Exception as e:
        print(f"[DynamoDB] Sensor write error: {e}")


def _write_face_log(name, confidence, event_type="FACE", s3_key=""):
    if not _dynamo:
        return
    try:
        import uuid
        from datetime import datetime
        _dynamo.put_item(
            TableName="SmartHomeFaceLogs",
            Item={
                "event_id":   {"S": str(uuid.uuid4())},
                "timestamp":  {"S": datetime.now().isoformat()},
                "device_id":  {"S": "SmartHomePi"},
                "name":       {"S": name},
                "confidence": {"N": str(round(float(confidence), 4))},
                "event_type": {"S": event_type},
                "s3_key":     {"S": s3_key},
            },
        )
        print(f"[DynamoDB] Face log: {event_type} - {name}")
    except Exception as e:
        print(f"[DynamoDB] Face log error: {e}")


def _publish_sns(subject, body):
    if not _sns or not _sns_arn:
        return
    try:
        _sns.publish(TopicArn=_sns_arn, Subject=subject, Message=body)
        print(f"[SNS] Published: {subject}")
    except Exception as e:
        print(f"[SNS] Publish error: {e}")


# ---- App ----
app = Flask(__name__)

known_encodings = []
known_names = []

# ---- Camera singleton (shared across requests) ----
_camera = None
_camera_lock = threading.Lock()
_camera_ready = False


def _get_camera():
    global _camera, _camera_ready
    if _camera_ready:
        return _camera

    with _camera_lock:
        if _camera_ready:
            return _camera

        if _camera is not None:
            _camera.release()

        _camera = cv2.VideoCapture(CAMERA_INDEX)
        _camera.set(cv2.CAP_PROP_FRAME_WIDTH, CAMERA_WIDTH)
        _camera.set(cv2.CAP_PROP_FRAME_HEIGHT, CAMERA_HEIGHT)

        # Warmup — discard first N frames
        for i in range(CAMERA_WARMUP_FRAMES):
            ret, _ = _camera.read()
            if not ret:
                print(f"[CamServer] Camera warmup failed at frame {i}")
                _camera.release()
                _camera = None
                _camera_ready = False
                return None

        _camera_ready = True
        print(f"[CamServer] Camera ready ({CAMERA_WIDTH}x{CAMERA_HEIGHT})")
        return _camera


def _capture_frame():
    cam = _get_camera()
    if cam is None:
        return None
    with _camera_lock:
        ret, frame = cam.read()
        if not ret:
            return None
        return frame


# ---- Face Loading ----

def load_faces():
    global known_encodings, known_names
    known_encodings = []
    known_names = []

    if not os.path.isdir(KNOWN_FACES_DIR):
        print(f"[FaceServer] known_faces/ not found at {KNOWN_FACES_DIR}")
        return

    for person_name in os.listdir(KNOWN_FACES_DIR):
        person_dir = os.path.join(KNOWN_FACES_DIR, person_name)
        if not os.path.isdir(person_dir):
            continue
        for img_file in os.listdir(person_dir):
            if not img_file.lower().endswith((".jpg", ".jpeg", ".png")):
                continue
            img_path = os.path.join(person_dir, img_file)
            try:
                image = face_recognition.load_image_file(img_path)
                encodings = face_recognition.face_encodings(image)
                if encodings:
                    known_encodings.append(encodings[0])
                    known_names.append(person_name)
            except Exception as e:
                print(f"[FaceServer] Error {img_path}: {e}")

    with open(ENC_FILE, "wb") as f:
        pickle.dump({"encodings": known_encodings, "names": known_names}, f)

    unique = len(set(known_names))
    print(f"[FaceServer] Loaded {len(known_names)} encodings from {unique} people")


def load_cached():
    global known_encodings, known_names
    if os.path.exists(ENC_FILE):
        try:
            with open(ENC_FILE, "rb") as f:
                data = pickle.load(f)
                known_encodings = data.get("encodings", [])
                known_names = data.get("names", [])
            print(f"[FaceServer] Loaded {len(known_names)} cached encodings")
            return True
        except Exception:
            pass
    return False


# ---- Routes ----

@app.route("/status", methods=["GET"])
def get_status():
    return jsonify({
        "loaded": len(known_names) > 0,
        "known_people": list(set(known_names)),
        "encoding_count": len(known_encodings),
        "camera_ready": _camera_ready,
    })


@app.route("/detect", methods=["POST"])
def detect_face():
    """Capture from laptop webcam, run face detection, return result only."""
    frame = _capture_frame()
    if frame is None:
        return jsonify({"error": "Could not capture from camera"}), 500

    rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)

    face_locations = face_recognition.face_locations(rgb)
    face_encodings = face_recognition.face_encodings(rgb, face_locations)

    if not face_encodings:
        return jsonify({"result": "no_face", "confidence": 0})

    # Upload raw frame to S3 whenever at least one face is present
    threading.Thread(target=_upload_snapshot, args=(frame.copy(), "face-detection"), daemon=True).start()

    best_name = "Unknown"
    best_distance = 1.0

    for encoding in face_encodings:
        distances = face_recognition.face_distance(known_encodings, encoding)
        if len(distances) > 0:
            idx = int(np.argmin(distances))
            if distances[idx] < best_distance:
                best_distance = float(distances[idx])
                best_name = (
                    known_names[idx]
                    if distances[idx] < MATCH_TOLERANCE
                    else "Unknown"
                )

    confidence = round(1.0 - best_distance, 4)

    print(f"[FaceServer] Detection: {best_name} (confidence: {confidence})")

    # Cloud logging in background — DynamoDB + SNS for unknown faces
    def _cloud_face(name, conf):
        from datetime import datetime
        evt = "FACE_KNOWN" if name not in ("Unknown", "no_face") else "FACE_UNKNOWN"
        _write_face_log(name, conf, event_type=evt)
        if name == "Unknown":
            _publish_sns(
                subject="Unknown Person Detected — Smart Home",
                body=(
                    f"An unrecognised person was detected at the door.\n"
                    f"Confidence score : {conf:.2f}\n"
                    f"Timestamp        : {datetime.now().isoformat()}\n"
                    f"Snapshot uploaded to S3: face-detection/"
                ),
            )
    threading.Thread(target=_cloud_face, args=(best_name, confidence), daemon=True).start()

    return jsonify({
        "result": best_name,
        "confidence": confidence,
        "face_count": len(face_locations),
    })


@app.route("/register", methods=["POST"])
def register_face():
    name = request.form.get("name", "").strip()
    file = request.files.get("image")

    if not name or not file:
        return jsonify({"error": "name and image required"}), 400

    person_dir = os.path.join(KNOWN_FACES_DIR, name)
    os.makedirs(person_dir, exist_ok=True)

    from datetime import datetime
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    filepath = os.path.join(person_dir, f"{ts}.jpg")
    file.save(filepath)

    load_faces()

    return jsonify({
        "success": True,
        "name": name,
        "path": filepath,
    })


@app.route("/reload", methods=["POST"])
def reload_faces():
    load_faces()
    return jsonify({
        "success": True,
        "known_people": list(set(known_names)),
        "encoding_count": len(known_encodings),
    })


# ---- Cloud Bridge Routes ----

@app.route("/event", methods=["POST"])
def handle_event():
    """Pi sends an alert; laptop forwards to Telegram and MQTT."""
    data = request.get_json(silent=True) or {}
    message    = data.get("message", "")
    event_type = data.get("type", "info")

    tg_ok   = False
    mqtt_ok = False

    if message:
        tg_ok = _send_telegram(f"[{event_type.upper()}] {message}")
        mqtt_ok = _mqtt_publish("smarthome/pi/events", data)
        print(f"[CloudBridge] Event '{event_type}': tg={tg_ok} mqtt={mqtt_ok}")

    # DynamoDB — log face events
    if event_type.upper() in ("FACE_KNOWN", "FACE_UNKNOWN", "FACE_NONE"):
        threading.Thread(
            target=_write_face_log,
            args=(data.get("name", "Unknown"), data.get("confidence", 0), event_type.upper()),
            daemon=True,
        ).start()

    # SNS — alert on unknown face via event endpoint too
    if event_type.upper() == "FACE_UNKNOWN" and message:
        threading.Thread(
            target=_publish_sns,
            args=("Unknown Person Detected — Smart Home", message),
            daemon=True,
        ).start()

    # Capture webcam snapshot for motion and face events
    if event_type.upper() in ("MOTION_DOOR", "MOTION_IR", "FACE_KNOWN", "FACE_UNKNOWN"):
        frame = _capture_frame()
        if frame is not None:
            folder = "face-detection" if "FACE" in event_type.upper() else "motion-snapshots"
            threading.Thread(target=_upload_snapshot, args=(frame.copy(), folder), daemon=True).start()

    return jsonify({"ok": True, "telegram": tg_ok, "mqtt": mqtt_ok})


@app.route("/sensors", methods=["POST"])
def handle_sensors():
    """Pi sends sensor readings; laptop publishes to MQTT."""
    data = request.get_json(silent=True) or {}
    mqtt_ok = _mqtt_publish("smarthome/pi/sensors", data)
    threading.Thread(target=_write_sensor_event, args=(data,), daemon=True).start()
    return jsonify({"ok": True, "mqtt": mqtt_ok, "mqtt_connected": _mqtt_connected})


@app.route("/cloud", methods=["GET"])
def cloud_status():
    return jsonify({
        "mqtt_connected":  _mqtt_connected,
        "mqtt_endpoint":   MQTT_ENDPOINT or None,
        "telegram_ready":  bool(TELEGRAM_TOKEN and TELEGRAM_CHAT_ID),
        "dynamodb_ready":  _dynamo is not None,
        "sns_ready":       _sns_arn is not None,
        "sns_topic":       _sns_arn,
        "s3_ready":        _s3_client is not None,
        "s3_bucket":       S3_BUCKET or None,
    })


# ---- Startup ----
if __name__ == "__main__":
    if not load_cached():
        load_faces()

    print(f"[FaceServer] Known people: {list(set(known_names))}")
    print("[FaceServer] Warming up camera...")
    _get_camera()

    _init_mqtt()
    _init_s3()
    _init_dynamo_sns()

    print(f"[FaceServer] Listening on http://{HOST}:{PORT}")
    app.run(host=HOST, port=PORT, debug=False)
