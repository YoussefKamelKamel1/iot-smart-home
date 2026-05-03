"""
Smart Home Command Center - Serial Reader
-------------------------------------------
Reads JSON-formatted sensor data from Arduino over USB serial,
parses it, and makes it available to the main application via a
shared state dictionary.
"""

import serial
import json
import time
import threading
import config


class SerialReader(threading.Thread):
    def __init__(self):
        super().__init__(daemon=True)
        self.port = config.SERIAL_PORT
        self.baud = config.SERIAL_BAUD
        self.ser = None
        self.running = False
        self.lock = threading.Lock()

        self.state = {
            "door_dist": 999,
            "room_dist": 999,
            "ir_motion": 0,
            "door_locked": True,
            "led_red": 0,
            "led_green": 0,
            "led_yellow": 0,
            "connected": False,
        }

    def connect(self):
        try:
            self.ser = serial.Serial(self.port, self.baud, timeout=1)
            time.sleep(2)
            self.state["connected"] = True
            print(f"[SerialReader] Connected to Arduino on {self.port}")
            return True
        except serial.SerialException as e:
            print(f"[SerialReader] Could not connect to {self.port}: {e}")
            self.state["connected"] = False
            return False

    def send_command(self, command):
        if self.ser and self.ser.is_open:
            try:
                cmd = (command + "\n").encode()
                self.ser.write(cmd)
                print(f"[SerialReader] Sent: {command}")
            except serial.SerialException as e:
                print(f"[SerialReader] Write error: {e}")

    def get_state(self):
        with self.lock:
            return dict(self.state)

    def run(self):
        self.running = True
        while self.running:
            if self.ser is None or not self.ser.is_open:
                if not self.connect():
                    time.sleep(5)
                    continue

            try:
                line = self.ser.readline().decode("utf-8", errors="ignore").strip()
                if line:
                    data = json.loads(line)
                    with self.lock:
                        self.state.update(
                            {
                                "door_dist": data.get("door_dist", 999),
                                "room_dist": data.get("room_dist", 999),
                                "ir_motion": data.get("ir_motion", 0),
                                "door_locked": data.get("door_locked", True),
                                "led_red": data.get("led_red", 0),
                                "led_green": data.get("led_green", 0),
                                "led_yellow": data.get("led_yellow", 0),
                            }
                        )
            except json.JSONDecodeError:
                pass
            except serial.SerialException:
                self.state["connected"] = False
                self.ser = None
                time.sleep(2)
            except Exception as e:
                print(f"[SerialReader] Error: {e}")
                time.sleep(1)

    def stop(self):
        self.running = False
        if self.ser and self.ser.is_open:
            self.ser.close()


if __name__ == "__main__":
    reader = SerialReader()
    reader.start()
    try:
        while True:
            state = reader.get_state()
            print(state)
            time.sleep(2)
    except KeyboardInterrupt:
        reader.stop()
