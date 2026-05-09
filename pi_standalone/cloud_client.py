"""
Smart Home Standalone - Cloud Client
--------------------------------------
Routes Telegram alerts and MQTT sensor publishing through the laptop
face server, which has internet access. The Pi itself has no internet.

Usage in app.py:
    cloud = CloudClient()
    cloud.send_alert("Person at door!", event_type="MOTION_DOOR")
    cloud.publish_sensors({"door_dist": 45, "room_dist": 120, ...})
"""

import requests
import config


class CloudClient:
    def __init__(self):
        self.base_url = config.FACE_SERVER_URL.rstrip("/")
        self._check()

    def _check(self):
        try:
            resp = requests.get(f"{self.base_url}/cloud", timeout=4)
            if resp.ok:
                d = resp.json()
                print(
                    f"[CloudClient] Hub ready — "
                    f"MQTT={'connected' if d.get('mqtt_connected') else 'disconnected'} "
                    f"Telegram={'ready' if d.get('telegram_ready') else 'not configured'}"
                )
        except Exception as e:
            print(f"[CloudClient] Hub unreachable: {e}")

    def send_alert(self, message, event_type="info"):
        try:
            requests.post(
                f"{self.base_url}/event",
                json={"type": event_type, "message": message},
                timeout=4,
            )
        except Exception as e:
            print(f"[CloudClient] Alert failed: {e}")

    def publish_sensors(self, data):
        try:
            resp = requests.post(
                f"{self.base_url}/sensors",
                json=data,
                timeout=3,
            )
            if resp.ok:
                return resp.json().get("mqtt_connected", False)
        except Exception:
            pass
        return False

    def mqtt_connected(self):
        try:
            resp = requests.get(f"{self.base_url}/cloud", timeout=3)
            if resp.ok:
                return resp.json().get("mqtt_connected", False)
        except Exception:
            pass
        return False
