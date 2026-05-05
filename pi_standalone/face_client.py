"""
Smart Home Standalone - Face Detection Client
-----------------------------------------------
Sends face detection requests to the laptop camera server.
The laptop handles both camera capture and face detection in one process.

API protocol:
    POST /detect     → laptop captures webcam frame, runs detection
                       returns {"result": "name"|"Unknown"|"no_face", "confidence": 0.85}
    GET  /status     → health check
    POST /register   → register a new face
    POST /reload     → reload known faces
"""

import requests
import config


class FaceDetector:
    def __init__(self):
        self.server_url = config.FACE_SERVER_URL.rstrip("/")
        self.server_available = False
        self._check_remote()

    def _check_remote(self):
        try:
            resp = requests.get(f"{self.server_url}/status", timeout=5)
            if resp.status_code == 200:
                self.server_available = True
                data = resp.json()
                print(f"[FaceClient] Laptop server OK — known: {data.get('known_people', [])}")
                return True
        except Exception as e:
            print(f"[FaceClient] Laptop server unreachable: {e}")
        self.server_available = False
        return False

    def detect_faces(self):
        """
        Ask laptop to capture from its webcam and detect faces.
        Returns (name, confidence) or (None, None) on failure.
        """
        if not self.server_available:
            self._check_remote()
            if not self.server_available:
                print("[FaceClient] Server unavailable")
                return None, None

        try:
            resp = requests.post(
                f"{self.server_url}/detect",
                timeout=config.FACE_DETECT_TIMEOUT,
            )
            if resp.status_code == 200:
                data = resp.json()
                return data.get("result"), data.get("confidence", 0)
        except Exception as e:
            print(f"[FaceClient] Detection failed: {e}")
            self.server_available = False

        return None, None

    def register_face(self, name, frame_bytes):
        try:
            resp = requests.post(
                f"{self.server_url}/register",
                data={"name": name},
                files={"image": ("face.jpg", frame_bytes, "image/jpeg")},
                timeout=15,
            )
            return resp.json()
        except Exception as e:
            return {"error": str(e)}

    def is_available(self):
        return self.server_available
