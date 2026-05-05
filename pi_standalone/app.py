"""
Smart Home Standalone - Flask Application
-------------------------------------------
Complete smart home on Raspberry Pi. No Arduino, no ESP32.
Sensors and actuators wired directly to Pi GPIO.
Face detection offloaded to laptop (camera + face_recognition in one process).

Features:
  - Direct GPIO sensor reading (HC-SR04, IR motion)
  - Direct GPIO actuator control (servo, LEDs)
  - LCD display (HD44780 parallel 4-bit)
  - Telegram bot for alerts and remote control
  - MQTT cloud bridge (AWS IoT Core)
  - Web dashboard with live WebSocket updates
  - SQLite event/sensor logging
"""

import os
import json
import time
import threading
from datetime import datetime

from flask import Flask, render_template, request, jsonify, send_from_directory
from flask_socketio import SocketIO, emit

import config
from sensor_controller import SensorController, ActuatorController
from face_client import FaceDetector
from database import (
    init_db,
    log_event,
    log_sensor_data,
    log_face_detection,
    get_recent_events,
    get_sensor_history,
    get_face_log,
)
from telegram_bot import TelegramBot
from lcd_driver import StandaloneLCD


# ---- App Setup ----
app = Flask(__name__)
app.config["SECRET_KEY"] = "smart-home-standalone-secret"
socketio = SocketIO(app, cors_allowed_origins="*", async_mode="threading")


# ---- Shared State ----
shared_state = {
    "door_dist": 999,
    "room_dist": 999,
    "ir_motion": 0,
    "door_locked": True,
    "room_occupied": False,
    "lights_auto": True,
    "lights_on": False,
    "led_red": 0,
    "led_green": 0,
    "led_yellow": 0,
    "sensors_connected": True,
    "last_event": "",
    "last_face": "",
    "energy_hours": 0.0,
    "mqtt_connected": False,
}


# ---- Module Instances ----
sensors = None
actuators = None
face_detector = None
pi_lcd = None
telegram_bot = None
mqtt_client = None


# ---- MQTT Cloud Bridge ----
class MQTTBridge:
    """MQTT client for AWS IoT Core — identical protocol to original pi/app.py."""

    def __init__(self):
        self.client = None
        self.connected = False

    def connect(self):
        if not config.MQTT_ENABLED:
            print("[MQTTBridge] MQTT disabled in config")
            return False
        try:
            import paho.mqtt.client as mqtt

            self.client = mqtt.Client(client_id=config.MQTT_CLIENT_ID)
            self.client.tls_set(
                ca_certs=config.MQTT_CA_PATH,
                certfile=config.MQTT_CERT_PATH,
                keyfile=config.MQTT_KEY_PATH,
            )
            self.client.on_connect = self._on_connect
            self.client.on_message = self._on_message
            self.client.connect(config.MQTT_ENDPOINT, config.MQTT_PORT, 60)
            self.client.loop_start()
            print("[MQTTBridge] Connecting to AWS IoT Core...")
            return True
        except ImportError:
            print("[MQTTBridge] paho-mqtt not installed")
            return False
        except Exception as e:
            print(f"[MQTTBridge] Connection error: {e}")
            return False

    def _on_connect(self, client, userdata, flags, rc):
        if rc == 0:
            self.connected = True
            shared_state["mqtt_connected"] = True
            print("[MQTTBridge] Connected to AWS IoT Core")
            client.subscribe("smart-home/+/command")
        else:
            print(f"[MQTTBridge] Connection failed, rc={rc}")

    def _on_message(self, client, userdata, msg):
        try:
            payload = json.loads(msg.payload.decode())
            print(f"[MQTTBridge] Received: {msg.topic} -> {payload}")
            if payload.get("action") == "lock":
                actuators.lock_door()
                shared_state["door_locked"] = True
                log_event("DOOR_LOCK", "Locked via cloud")
            elif payload.get("action") == "unlock":
                actuators.unlock_door()
                shared_state["door_locked"] = False
                log_event("DOOR_UNLOCK", "Unlocked via cloud")
        except Exception as e:
            print(f"[MQTTBridge] Message error: {e}")

    def publish(self, topic, data):
        if self.client and self.connected:
            try:
                self.client.publish(topic, json.dumps(data), qos=1, retain=False)
            except Exception as e:
                print(f"[MQTTBridge] Publish error: {e}")

    def disconnect(self):
        if self.client:
            self.client.loop_stop()
            self.client.disconnect()


# ---- LCD Helpers ----

def build_lcd_lines(state):
    door_dist = state.get("door_dist", 999)
    door_locked = state.get("door_locked", True)

    line0 = "Door: "
    if door_dist < config.DOOR_THRESHOLD:
        line0 += "Person!"
    else:
        line0 += "Clear "

    line1 = "Locked" if door_locked else "Unlocked"
    return line0, line1


def update_lcd(line0, line1):
    if pi_lcd:
        pi_lcd.write_both(line0, line1)


# ---- Event Processing ----

def process_sensor_update(state):
    global shared_state

    prev_door_dist = shared_state.get("door_dist", 999)
    prev_ir = shared_state.get("ir_motion", 0)
    prev_locked = shared_state.get("door_locked", True)
    prev_occupied = shared_state.get("room_occupied", False)

    shared_state.update(state)
    # Sync door_locked from actuators
    if actuators:
        shared_state["door_locked"] = actuators.door_locked

    l0, l1 = build_lcd_lines(state)
    update_lcd(l0, l1)

    door_occupied_now = state.get("door_dist", 999) < config.DOOR_THRESHOLD
    room_occupied_now = state.get("room_dist", 999) < config.ROOM_THRESHOLD
    ir_now = state.get("ir_motion", 0)

    door_occupied_before = prev_door_dist < config.DOOR_THRESHOLD
    ir_before = prev_ir

    if door_occupied_now and not door_occupied_before:
        log_event("MOTION_DOOR", f"Person detected at door — distance: {state['door_dist']} cm")
        shared_state["last_event"] = "Person at door!"
        update_lcd("Door: Person!", "Checking...")
        if telegram_bot:
            telegram_bot.send_alert(
                f"Person detected at front door! Distance: {state['door_dist']} cm"
            )
        threading.Thread(target=process_face_detection, daemon=True).start()

    if ir_now and not ir_before:
        log_event("MOTION_IR", "Motion detected in entryway")
        shared_state["last_event"] = "Motion in entryway!"

    if room_occupied_now and not prev_occupied:
        log_event("ROOM_OCCUPIED", "Room is now occupied")
        shared_state["last_event"] = "Room occupied"
        shared_state["room_occupied"] = True
        if shared_state["lights_auto"] and actuators:
            actuators.led_on("red")
            actuators.led_on("green")
            shared_state["lights_on"] = True
            shared_state["led_red"] = 1
            shared_state["led_green"] = 1
        if telegram_bot:
            telegram_bot.send_alert("Room is now occupied")

    if not room_occupied_now and prev_occupied:
        log_event("ROOM_EMPTY", "Room is now empty")
        shared_state["last_event"] = "Room empty"
        shared_state["room_occupied"] = False
        if shared_state["lights_auto"] and actuators:
            actuators.leds_off()
            shared_state["lights_on"] = False
            shared_state["led_red"] = 0
            shared_state["led_green"] = 0
            shared_state["led_yellow"] = 0
        if telegram_bot:
            telegram_bot.send_alert("Room is now empty")

    if state.get("door_locked") != prev_locked:
        action = "DOOR_LOCK" if state["door_locked"] else "DOOR_UNLOCK"
        log_event(action, f"Door {'locked' if state['door_locked'] else 'unlocked'}")
        shared_state["last_event"] = (
            f"Door {'locked' if state['door_locked'] else 'unlocked'}"
        )
        l0, l1 = build_lcd_lines(state)
        update_lcd(l0, l1)


def process_face_detection():
    if face_detector is None:
        log_event("FACE_NONE", "Face detector not initialized")
        return

    result, confidence = face_detector.detect_faces()
    if result is None:
        log_event("FACE_NONE", "Face detection server unreachable")
        return

    if result == "no_face":
        log_event("FACE_NONE", "No face detected in frame")
        return

    if result == "Unknown":
        log_event("FACE_UNKNOWN", f"Unknown person — confidence: {confidence:.2f}")
        log_face_detection("Unknown", confidence, "")
        shared_state["last_face"] = "Unknown person detected!"
        if actuators:
            actuators.led_on("red")
            shared_state["led_red"] = 1
        update_lcd("Door: Unknown!", "Alert!")
        if telegram_bot:
            telegram_bot.send_alert("Unknown person detected at door!")
    else:
        log_event("FACE_KNOWN", f"Recognized: {result} — confidence: {confidence:.2f}")
        log_face_detection(result, confidence, "")
        shared_state["last_face"] = f"Welcome, {result}!"
        if actuators:
            actuators.led_on("green")
            shared_state["led_green"] = 1
        update_lcd("Door: Person!", f"Welcome {result}")
        if telegram_bot:
            telegram_bot.send_alert(f"Welcome home, {result}!")


# ---- Background Sensor Polling ----

def sensor_polling_loop():
    last_log_time = 0
    while True:
        if sensors is not None:
            state = sensors.read_all()

            # Sync actuator state
            if actuators:
                state["door_locked"] = actuators.door_locked

            process_sensor_update(state)

            now = time.time()
            if now - last_log_time >= config.DB_LOG_INTERVAL:
                log_sensor_data(
                    state.get("door_dist", 999),
                    state.get("room_dist", 999),
                    state.get("ir_motion", 0),
                    state.get("door_locked", True),
                )
                last_log_time = now

            socketio.emit(
                "sensor_update",
                {
                    "door_dist": state.get("door_dist", 999),
                    "room_dist": state.get("room_dist", 999),
                    "ir_motion": state.get("ir_motion", 0),
                    "door_locked": state.get("door_locked", True),
                    "sensors_connected": True,
                    "room_occupied": shared_state.get("room_occupied", False),
                    "lights_on": shared_state.get("lights_on", False),
                    "last_event": shared_state.get("last_event", ""),
                    "last_face": shared_state.get("last_face", ""),
                    "mqtt_connected": shared_state.get("mqtt_connected", False),
                    "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                },
            )

            if mqtt_client and mqtt_client.connected:
                mqtt_client.publish(
                    "smart-home/pi/sensors",
                    {
                        "door_dist": state.get("door_dist", 999),
                        "room_dist": state.get("room_dist", 999),
                        "ir_motion": state.get("ir_motion", 0),
                        "door_locked": state.get("door_locked", True),
                        "timestamp": datetime.now().isoformat(),
                    },
                )

        time.sleep(config.CLOUD_PUBLISH_INTERVAL)


# ---- Flask Routes ----

@app.route("/")
def index():
    return render_template("dashboard.html")


@app.route("/api/status")
def api_status():
    return jsonify(
        {
            "door_dist": shared_state.get("door_dist", 999),
            "room_dist": shared_state.get("room_dist", 999),
            "ir_motion": shared_state.get("ir_motion", 0),
            "door_locked": shared_state.get("door_locked", True),
            "room_occupied": shared_state.get("room_occupied", False),
            "lights_on": shared_state.get("lights_on", False),
            "lights_auto": shared_state.get("lights_auto", True),
            "sensors_connected": shared_state.get("sensors_connected", False),
            "mqtt_connected": shared_state.get("mqtt_connected", False),
            "last_event": shared_state.get("last_event", ""),
            "last_face": shared_state.get("last_face", ""),
            "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        }
    )


@app.route("/api/events")
def api_events():
    limit = request.args.get("limit", 50, type=int)
    events = get_recent_events(limit)
    return jsonify(events)


@app.route("/api/sensor_history")
def api_sensor_history():
    minutes = request.args.get("minutes", 60, type=int)
    history = get_sensor_history(minutes)
    return jsonify(history)


@app.route("/api/face_log")
def api_face_log():
    limit = request.args.get("limit", 20, type=int)
    faces = get_face_log(limit)
    return jsonify(faces)


@app.route("/api/door/lock", methods=["POST"])
def api_door_lock():
    if actuators:
        actuators.lock_door()
    shared_state["last_event"] = "Door locked"
    shared_state["door_locked"] = True
    update_lcd("Door: Clear ", "Locked")
    log_event("DOOR_LOCK", "Locked via dashboard")
    if telegram_bot:
        telegram_bot.send_alert("Door locked via dashboard")
    return jsonify({"success": True, "door_locked": True})


@app.route("/api/door/unlock", methods=["POST"])
def api_door_unlock():
    if actuators:
        actuators.unlock_door()
    shared_state["last_event"] = "Door unlocked"
    shared_state["door_locked"] = False
    update_lcd("Door: Clear ", "Unlocked")
    log_event("DOOR_UNLOCK", "Unlocked via dashboard")
    if telegram_bot:
        telegram_bot.send_alert("Door unlocked via dashboard")
    return jsonify({"success": True, "door_locked": False})


@app.route("/api/lights/toggle", methods=["POST"])
def api_lights_toggle():
    shared_state["lights_auto"] = not shared_state["lights_auto"]
    if shared_state["lights_auto"]:
        log_event("LIGHTS_AUTO", "Lights set to auto mode")
    else:
        log_event("LIGHTS_MANUAL", "Lights set to manual mode")
    return jsonify({"success": True, "lights_auto": shared_state["lights_auto"]})


@app.route("/api/lights/on", methods=["POST"])
def api_lights_on():
    if actuators:
        actuators.led_on("red")
        actuators.led_on("green")
    shared_state["lights_on"] = True
    shared_state["lights_auto"] = False
    log_event("LIGHTS_ON", "Lights turned on manually")
    return jsonify({"success": True, "lights_on": True})


@app.route("/api/lights/off", methods=["POST"])
def api_lights_off():
    if actuators:
        actuators.leds_off()
    shared_state["lights_on"] = False
    shared_state["lights_auto"] = False
    log_event("LIGHTS_OFF", "Lights turned off manually")
    return jsonify({"success": True, "lights_on": False})


@app.route("/api/detect_face", methods=["POST"])
def api_detect_face():
    threading.Thread(target=process_face_detection, daemon=True).start()
    return jsonify({"success": True, "message": "Face detection triggered"})


@app.route("/api/face_server_status", methods=["GET"])
def api_face_server_status():
    if face_detector:
        return jsonify({
            "available": face_detector.is_available(),
            "server_url": config.FACE_SERVER_URL,
        })
    return jsonify({"available": False, "error": "No face detector"})


# ---- WebSocket ----

@socketio.on("connect")
def ws_connect():
    emit(
        "sensor_update",
        {
            "door_dist": shared_state.get("door_dist", 999),
            "room_dist": shared_state.get("room_dist", 999),
            "ir_motion": shared_state.get("ir_motion", 0),
            "door_locked": shared_state.get("door_locked", True),
            "room_occupied": shared_state.get("room_occupied", False),
            "lights_on": shared_state.get("lights_on", False),
            "sensors_connected": shared_state.get("sensors_connected", False),
            "mqtt_connected": shared_state.get("mqtt_connected", False),
            "last_event": shared_state.get("last_event", ""),
            "last_face": shared_state.get("last_face", ""),
            "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        },
    )


@socketio.on("request_events")
def ws_events():
    events = get_recent_events(50)
    emit("events_update", events)


@socketio.on("request_sensor_history")
def ws_sensor_history(data):
    minutes = data.get("minutes", 60) if isinstance(data, dict) else 60
    history = get_sensor_history(minutes)
    emit("sensor_history", history)


@socketio.on("request_face_log")
def ws_face_log():
    faces = get_face_log(20)
    emit("face_log_update", faces)


# ---- Startup ----

def start_background_tasks():
    global sensors, actuators, face_detector, pi_lcd, telegram_bot, mqtt_client

    init_db()

    # Initialize GPIO sensors and actuators
    sensors = SensorController()
    actuators = ActuatorController()

    # Initialize LCD
    pi_lcd = StandaloneLCD()
    pi_lcd.write_both("Smart Home", "Standalone Ready")

    # Initialize face detection client (talks to laptop server)
    face_detector = FaceDetector()

    # Telegram bot
    telegram_bot = TelegramBot(
        state_ref=shared_state,
        actuator_ref=actuators,
        mqtt_ref=mqtt_client,
    )
    telegram_bot.start()

    # MQTT cloud bridge
    mqtt_client = MQTTBridge()
    mqtt_connected = mqtt_client.connect()
    shared_state["mqtt_connected"] = mqtt_connected

    # Start sensor polling
    poll_thread = threading.Thread(target=sensor_polling_loop, daemon=True)
    poll_thread.start()

    print("[App] Background tasks started")
    print(f"[App] Face server: {config.FACE_SERVER_URL}")
    print(f"[App] MQTT: {'enabled' if mqtt_connected else 'disabled'}")


if __name__ == "__main__":
    start_background_tasks()
    print(f"[App] Smart Home Standalone running at http://0.0.0.0:{config.FLASK_PORT}")
    socketio.run(
        app,
        host=config.FLASK_HOST,
        port=config.FLASK_PORT,
        debug=config.FLASK_DEBUG,
        allow_unsafe_werkzeug=True,
    )
