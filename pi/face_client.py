"""
Smart Home Command Center - Face Detection Client (Offload-capable)
---------------------------------------------------------------------
Runs on Raspberry Pi. Sends camera snapshots to a remote face detection
server on a laptop. Falls back to local detection if the server is
unreachable or if remote mode is disabled.

Same interface as face_detection.py — drop-in replacement for app.py.
"""

import os
import cv2
import numpy as np
import requests
import config


class FaceDetector:
    def __init__(self):
        self.mode = getattr(config, "FACE_DETECTION_MODE", "auto")
        self.server_url = getattr(config, "FACE_SERVER_URL", "http://192.168.1.50:5001")
        self.server_available = False

        # Local fallback (lazy-loaded only if needed)
        self.known_encodings = []
        self.known_names = []
        self._local_loaded = False

        # Check remote server at startup
        self._check_remote()

    def _check_remote(self):
        try:
            resp = requests.get(f"{self.server_url}/status", timeout=3)
            if resp.status_code == 200:
                self.server_available = True
                data = resp.json()
                print(f"[FaceClient] Remote server OK — known: {data.get('known_people', [])}")
                return True
        except Exception as e:
            print(f"[FaceClient] Remote server unreachable: {e}")
        self.server_available = False
        return False

    def _detect_remote(self, frame):
        """Send frame to laptop server, return (name, confidence)."""
        _, img_encoded = cv2.imencode(".jpg", frame, [cv2.IMWRITE_JPEG_QUALITY, 85])
        files = {"image": ("frame.jpg", img_encoded.tobytes(), "image/jpeg")}

        try:
            resp = requests.post(
                f"{self.server_url}/detect", files=files, timeout=8
            )
            if resp.status_code == 200:
                data = resp.json()
                return data.get("result"), data.get("confidence", 0)
        except Exception as e:
            print(f"[FaceClient] Remote detection failed: {e}")
            self.server_available = False

        return None, None

    def _ensure_local_loaded(self):
        if self._local_loaded:
            return
        self._local_loaded = True

        try:
            import face_recognition
            import pickle
        except ImportError:
            print("[FaceClient] face_recognition not installed — local detection unavailable")
            return

        faces_dir = os.path.join(
            os.path.dirname(os.path.abspath(__file__)), config.KNOWN_FACES_DIR
        )
        if not os.path.isdir(faces_dir):
            print(f"[FaceClient] Local known_faces/ not found")
            return

        cache_file = os.path.join(
            os.path.dirname(os.path.abspath(__file__)), "face_encodings.pkl"
        )
        if os.path.exists(cache_file):
            try:
                with open(cache_file, "rb") as f:
                    data = pickle.load(f)
                    self.known_encodings = data.get("encodings", [])
                    self.known_names = data.get("names", [])
                print(f"[FaceClient] Local: loaded {len(self.known_names)} cached encodings")
                return
            except Exception:
                pass

        for person_name in os.listdir(faces_dir):
            person_dir = os.path.join(faces_dir, person_name)
            if not os.path.isdir(person_dir):
                continue
            for img_file in os.listdir(person_dir):
                if img_file.lower().endswith((".jpg", ".jpeg", ".png")):
                    img_path = os.path.join(person_dir, img_file)
                    try:
                        image = face_recognition.load_image_file(img_path)
                        encodings = face_recognition.face_encodings(image)
                        if encodings:
                            self.known_encodings.append(encodings[0])
                            self.known_names.append(person_name)
                    except Exception as e:
                        print(f"[FaceClient] Local load error {img_path}: {e}")

        print(f"[FaceClient] Local: loaded {len(self.known_names)} encodings")

    def _detect_local(self, frame):
        """Run face_recognition on the Pi (CPU-heavy, fallback only)."""
        if not self._local_loaded:
            self._ensure_local_loaded()

        try:
            import face_recognition

            rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            locations = face_recognition.face_locations(rgb)
            encodings = face_recognition.face_encodings(rgb, locations)

            if not encodings:
                return "no_face", 0

            best_name = "Unknown"
            best_distance = 1.0

            for encoding in encodings:
                distances = face_recognition.face_distance(self.known_encodings, encoding)
                if len(distances) > 0:
                    idx = int(np.argmin(distances))
                    if distances[idx] < best_distance:
                        best_distance = float(distances[idx])
                        best_name = self.known_names[idx] if distances[idx] < config.FACE_MATCH_TOLERANCE else "Unknown"

            confidence = 1.0 - best_distance
            return best_name, confidence

        except ImportError:
            return "mock_mode", 0.95
        except Exception as e:
            print(f"[FaceClient] Local detection error: {e}")
            return None, None

    def load_known_faces(self):
        """Called by app.py at startup. Preloads remote check + local cache."""
        self._check_remote()
        # Preload local encodings in background if remote is down
        if not self.server_available and self.mode in ("auto", "local"):
            self._ensure_local_loaded()

    def load_cached_encodings(self):
        """Historical compat — triggers local preload."""
        return self._ensure_local_loaded()

    def fetch_frame_from_camera(self):
        """Fetch a snapshot from the ESP32-CAM."""
        try:
            resp = requests.get(config.ESP32_CAM_CAPTURE_URL, timeout=5)
            if resp.status_code == 200:
                img_array = np.frombuffer(resp.content, dtype=np.uint8)
                return cv2.imdecode(img_array, cv2.IMREAD_COLOR)
        except requests.RequestException as e:
            print(f"[FaceClient] Camera fetch error: {e}")
        return None

    def detect_faces(self, frame=None):
        """
        Main detection entry point. Returns (name, confidence_or_frame).
        Decision order:
          mode=remote  → remote only, fail if down
          mode=local   → local only
          mode=auto    → remote first, fall back to local
        """
        if frame is None:
            frame = self.fetch_frame_from_camera()
        if frame is None:
            return None, None

        if self.mode == "local":
            return self._detect_local(frame)

        if self.mode == "remote":
            name, conf = self._detect_remote(frame)
            if name is not None:
                return name, conf
            return None, None  # remote failed, no fallback

        # auto: remote first, fall back to local
        if self.server_available:
            name, conf = self._detect_remote(frame)
            if name is not None:
                return name, conf
            # Remote failed, try local fallback
            print("[FaceClient] Remote failed, falling back to local")
            return self._detect_local(frame)
        else:
            return self._detect_local(frame)

    def save_snapshot(self, frame, prefix="face"):
        from datetime import datetime

        snap_dir = os.path.join(
            os.path.dirname(os.path.abspath(__file__)), "static", "snapshots"
        )
        os.makedirs(snap_dir, exist_ok=True)
        timestamp = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
        filename = f"{prefix}_{timestamp}.jpg"
        filepath = os.path.join(snap_dir, filename)
        cv2.imwrite(filepath, frame)
        return f"/static/snapshots/{filename}"
