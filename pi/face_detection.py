"""
Smart Home Command Center - Face Detection Module
---------------------------------------------------
Uses OpenCV and face_recognition to identify persons from
ESP32-CAM snapshots. Compares detected faces against a
database of known/authorized person photos.
"""

import os
import cv2
import numpy as np
import requests
import pickle
from datetime import datetime
import config


class FaceDetector:
    def __init__(self):
        self.known_encodings = []
        self.known_names = []
        self.encodings_file = os.path.join(
            os.path.dirname(os.path.abspath(__file__)), "face_encodings.pkl"
        )

    def load_known_faces(self):
        faces_dir = os.path.join(
            os.path.dirname(os.path.abspath(__file__)), config.KNOWN_FACES_DIR
        )

        if not os.path.isdir(faces_dir):
            print(f"[FaceDetector] Known faces directory not found: {faces_dir}")
            return

        self.known_encodings = []
        self.known_names = []

        try:
            import face_recognition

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
                                print(
                                    f"[FaceDetector] Loaded: {person_name}/{img_file}"
                                )
                        except Exception as e:
                            print(f"[FaceDetector] Error loading {img_path}: {e}")

            if self.known_encodings:
                with open(self.encodings_file, "wb") as f:
                    pickle.dump(
                        {"encodings": self.known_encodings, "names": self.known_names},
                        f,
                    )

            print(
                f"[FaceDetector] Loaded {len(self.known_names)} faces from {len(set(self.known_names))} people"
            )

        except ImportError:
            print(
                "[FaceDetector] face_recognition library not installed; running in mock mode"
            )
            self.known_names = ["AuthorizedUser1", "AuthorizedUser2"]

    def load_cached_encodings(self):
        if os.path.exists(self.encodings_file):
            try:
                with open(self.encodings_file, "rb") as f:
                    data = pickle.load(f)
                    self.known_encodings = data.get("encodings", [])
                    self.known_names = data.get("names", [])
                print(
                    f"[FaceDetector] Loaded {len(self.known_names)} cached encodings"
                )
                return True
            except Exception:
                pass
        return False

    def fetch_frame_from_camera(self):
        try:
            resp = requests.get(config.ESP32_CAM_CAPTURE_URL, timeout=5)
            if resp.status_code == 200:
                img_array = np.frombuffer(resp.content, dtype=np.uint8)
                frame = cv2.imdecode(img_array, cv2.IMREAD_COLOR)
                return frame
        except requests.RequestException as e:
            print(f"[FaceDetector] Camera fetch error: {e}")
        return None

    def detect_faces(self, frame=None):
        if frame is None:
            frame = self.fetch_frame_from_camera()

        if frame is None:
            return None, None

        try:
            import face_recognition

            rgb_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            face_locations = face_recognition.face_locations(rgb_frame)
            face_encodings = face_recognition.face_encodings(
                rgb_frame, face_locations
            )

            if not face_encodings:
                return "no_face", frame

            best_name = "Unknown"
            best_distance = 1.0

            for face_encoding in face_encodings:
                distances = face_recognition.face_distance(
                    self.known_encodings, face_encoding
                )
                if len(distances) > 0:
                    min_idx = np.argmin(distances)
                    if distances[min_idx] < best_distance:
                        best_distance = distances[min_idx]
                        if distances[min_idx] < config.FACE_MATCH_TOLERANCE:
                            best_name = self.known_names[min_idx]

            confidence = 1.0 - best_distance
            return best_name, confidence

        except ImportError:
            return "mock_mode", 0.95
        except Exception as e:
            print(f"[FaceDetector] Detection error: {e}")
            return None, None

    def save_snapshot(self, frame, prefix="face"):
        snap_dir = os.path.join(
            os.path.dirname(os.path.abspath(__file__)), "static", "snapshots"
        )
        os.makedirs(snap_dir, exist_ok=True)
        timestamp = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
        filename = f"{prefix}_{timestamp}.jpg"
        filepath = os.path.join(snap_dir, filename)
        cv2.imwrite(filepath, frame)
        return f"/static/snapshots/{filename}"
