"""
Smart Home Command Center - Remote Face Detection Server
----------------------------------------------------------
Runs on a laptop/desktop (not the Raspberry Pi) to offload
CPU-heavy face_recognition work from the Pi.

Start:  python face_server.py
Listens: http://0.0.0.0:5001

Endpoints:
  POST /detect   — send image + receive detection result
  POST /register — register a new face from an image
  POST /reload   — reload known_faces from disk
  GET  /status   — health check + known names
"""

import os
import pickle
import numpy as np
import cv2
from flask import Flask, request, jsonify

import face_recognition

# ---- Config ----
KNOWN_FACES_DIR = os.path.join(
    os.path.dirname(os.path.abspath(__file__)), "known_faces"
)
ENC_FILE = os.path.join(
    os.path.dirname(os.path.abspath(__file__)), "face_encodings.pkl"
)
MATCH_TOLERANCE = 0.6

# ---- App ----
app = Flask(__name__)

known_encodings = []
known_names = []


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

    # Cache encodings for faster startup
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
    })


@app.route("/detect", methods=["POST"])
def detect_face():
    file = request.files.get("image")
    if not file:
        return jsonify({"error": "No image file"}), 400

    img_bytes = file.read()
    img_array = np.frombuffer(img_bytes, dtype=np.uint8)
    frame = cv2.imdecode(img_array, cv2.IMREAD_COLOR)

    if frame is None:
        return jsonify({"error": "Could not decode image"}), 400

    rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)

    face_locations = face_recognition.face_locations(rgb)
    face_encodings = face_recognition.face_encodings(rgb, face_locations)

    if not face_encodings:
        return jsonify({"result": "no_face", "confidence": 0})

    best_name = "Unknown"
    best_distance = 1.0

    for encoding in face_encodings:
        distances = face_recognition.face_distance(known_encodings, encoding)
        if len(distances) > 0:
            idx = int(np.argmin(distances))
            if distances[idx] < best_distance:
                best_distance = float(distances[idx])
                best_name = known_names[idx] if distances[idx] < MATCH_TOLERANCE else "Unknown"

    confidence = round(1.0 - best_distance, 4)

    print(f"[FaceServer] Detection: {best_name} (confidence: {confidence})")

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

    # Reload all faces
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


# ---- Startup ----
if __name__ == "__main__":
    if not load_cached():
        load_faces()

    print(f"[FaceServer] Known people: {list(set(known_names))}")
    print("[FaceServer] Listening on http://0.0.0.0:5001")
    app.run(host="0.0.0.0", port=5001, debug=False)
