"""
Smart Home Standalone - Sensor & Actuator Controller
-----------------------------------------------------
Direct GPIO control for all sensors and actuators.
No Arduino or ESP32 required — everything wired directly to Raspberry Pi.

Sensors:
  - HC-SR04 Ultrasonic x2 (door + room) — distance via pulse timing
  - HC-SR501 IR Motion Sensor — digital HIGH/LOW

Actuators:
  - SG90 Servo (door lock) — PWM at 50 Hz
  - LEDs x3 (red, green, yellow) — digital ON/OFF
"""

import time
import threading
import os

import config

# ---- GPIO Lazy Import ----
_GPIO = None
_MOCK = False


def _init_gpio():
    global _GPIO, _MOCK
    if _GPIO is not None:
        return
    try:
        if os.name == "posix":
            import RPi.GPIO as GPIO
            GPIO.setmode(GPIO.BCM)
            GPIO.setwarnings(False)
            _GPIO = GPIO
            print("[Sensors] RPi.GPIO initialized (BCM mode)")
        else:
            _MOCK = True
            print("[Sensors] Not on Linux — running in mock mode")
    except (ImportError, RuntimeError) as e:
        _MOCK = True
        print(f"[Sensors] GPIO unavailable ({e}) — mock mode")


class SensorController:
    """Reads HC-SR04 ultrasonic sensors and IR motion sensor via GPIO."""

    def __init__(self):
        _init_gpio()
        self.lock = threading.Lock()

        if not _MOCK:
            # Setup ultrasonic pin pairs
            pairs = [
                (config.PIN_DOOR_TRIG, config.PIN_DOOR_ECHO, "Door"),
                (config.PIN_ROOM_TRIG, config.PIN_ROOM_ECHO, "Room"),
            ]
            for trig, echo, name in pairs:
                _GPIO.setup(trig, _GPIO.OUT, initial=_GPIO.LOW)
                _GPIO.setup(echo, _GPIO.IN)

            # Setup IR motion sensor
            _GPIO.setup(config.PIN_IR_MOTION, _GPIO.IN)

            # Short delay for sensors to settle
            time.sleep(0.5)

    def _measure_distance(self, trig, echo):
        """Send trigger pulse and measure echo time → distance in cm."""
        if _MOCK:
            import random
            return round(random.uniform(30, 200), 1)

        with self.lock:
            # Send 10us HIGH pulse on TRIG
            _GPIO.output(trig, _GPIO.HIGH)
            time.sleep(0.00001)
            _GPIO.output(trig, _GPIO.LOW)

            # Wait for ECHO to go HIGH (with timeout)
            pulse_start = time.time()
            timeout = pulse_start + 0.1  # 100ms timeout ≈ 17m max range
            while _GPIO.input(echo) == _GPIO.LOW:
                pulse_start = time.time()
                if pulse_start > timeout:
                    return 999

            # Wait for ECHO to go LOW
            pulse_end = time.time()
            timeout = pulse_end + 0.1
            while _GPIO.input(echo) == _GPIO.HIGH:
                pulse_end = time.time()
                if pulse_end > timeout:
                    return 999

            pulse_duration = pulse_end - pulse_start
            distance = pulse_duration * 17150  # speed of sound / 2

            return min(round(distance, 1), config.SENSOR_MAX_DIST)

    def read_door_distance(self):
        return self._measure_distance(config.PIN_DOOR_TRIG, config.PIN_DOOR_ECHO)

    def read_room_distance(self):
        return self._measure_distance(config.PIN_ROOM_TRIG, config.PIN_ROOM_ECHO)

    def read_ir_motion(self):
        if _MOCK:
            import random
            return random.choice([0, 0, 0, 1])
        return 1 if _GPIO.input(config.PIN_IR_MOTION) else 0

    def read_all(self):
        """Read all sensors → dict matching the original Arduino JSON format."""
        return {
            "door_dist": self.read_door_distance(),
            "room_dist": self.read_room_distance(),
            "ir_motion": self.read_ir_motion(),
            "connected": True,
            "timestamp": time.time(),
        }


class ActuatorController:
    """Controls servo, LEDs via GPIO."""

    def __init__(self):
        _init_gpio()
        self.lock = threading.Lock()
        self.door_locked = True
        self.servo_pwm = None

        if not _MOCK:
            led_pins = [config.PIN_LED_RED, config.PIN_LED_GREEN, config.PIN_LED_YELLOW]
            _GPIO.setup(led_pins, _GPIO.OUT, initial=_GPIO.LOW)

            _GPIO.setup(config.PIN_SERVO, _GPIO.OUT)
            self.servo_pwm = _GPIO.PWM(config.PIN_SERVO, 50)  # 50 Hz for servo
            self.servo_pwm.start(self._angle_to_duty(config.SERVO_LOCKED_ANGLE))

    def _angle_to_duty(self, angle):
        """Convert angle (0-180) to PWM duty cycle for SG90."""
        # SG90: 0° ≈ 2.5%, 90° ≈ 7.5%, 180° ≈ 12.5%
        return 2.5 + (angle / 180.0) * 10.0

    def set_servo(self, angle):
        """Move servo to angle (0=locked, 90=unlocked)."""
        if _MOCK:
            print(f"[Actuator MOCK] Servo → {angle}°")
            return
        with self.lock:
            duty = self._angle_to_duty(angle)
            self.servo_pwm.ChangeDutyCycle(duty)
            time.sleep(0.3)  # let servo reach position
            self.servo_pwm.ChangeDutyCycle(0)  # stop jitter

    def lock_door(self):
        self.set_servo(config.SERVO_LOCKED_ANGLE)
        self.door_locked = True

    def unlock_door(self):
        self.set_servo(config.SERVO_UNLOCKED_ANGLE)
        self.door_locked = False

    def door_toggle(self):
        if self.door_locked:
            self.unlock_door()
        else:
            self.lock_door()

    def led_on(self, color):
        """Turn on a specific LED ('red', 'green', 'yellow')."""
        pin_map = {
            "red":    config.PIN_LED_RED,
            "green":  config.PIN_LED_GREEN,
            "yellow": config.PIN_LED_YELLOW,
        }
        pin = pin_map.get(color)
        if pin is None:
            return
        if not _MOCK:
            _GPIO.output(pin, _GPIO.HIGH)
        else:
            print(f"[Actuator MOCK] LED {color} ON")

    def led_off(self, color):
        pin_map = {
            "red":    config.PIN_LED_RED,
            "green":  config.PIN_LED_GREEN,
            "yellow": config.PIN_LED_YELLOW,
        }
        pin = pin_map.get(color)
        if pin is None:
            return
        if not _MOCK:
            _GPIO.output(pin, _GPIO.LOW)
        else:
            print(f"[Actuator MOCK] LED {color} OFF")

    def leds_off(self):
        for color in ("red", "green", "yellow"):
            self.led_off(color)

    def cleanup(self):
        if _MOCK:
            return
        with self.lock:
            if self.servo_pwm:
                self.servo_pwm.stop()
            _GPIO.cleanup()
            print("[Actuator] GPIO cleaned up")
