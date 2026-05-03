"""
Smart Home Command Center - Parallel LCD Driver (Raspberry Pi)
----------------------------------------------------------------
Drives a standard HD44780 16x2 LCD via GPIO in 4-bit mode.
This LCD mirrors the Arduino I2C LCD display so both show the
same status (door state, motion alerts, welcome messages, etc.).

Wiring (Raspberry Pi GPIO):
    LCD Pin   ->  Pi GPIO (BCM)   Pi Physical Pin
    --------       ------------    --------------
    RS        ->  GPIO22            Pin 15
    EN        ->  GPIO23            Pin 16
    D4        ->  GPIO24            Pin 18
    D5        ->  GPIO25            Pin 22
    D6        ->  GPIO26            Pin 37
    D7        ->  GPIO27            Pin 13
    VCC       ->  5V                Pin 2/4
    GND       ->  GND               Pin 6/9/14/20/25/30/34/39
    Vo        ->  Potentiometer     10k pot wiper (contrast)
    LED+      ->  5V via 220Ω       Pin 2/4
    LED-      ->  GND               Pin 6/9/...

NOTE: RW (Read/Write) is tied to GND (write-only mode).
"""

import threading
import time
import os

# ---- GPIO setup (lazy import — works with mock if GPIO unavailable) ----
_GPIO = None
_GPIO_AVAILABLE = False

try:
    # Only try RPi.GPIO on Linux (Raspberry Pi)
    if os.name == "posix":
        import RPi.GPIO as GPIO
        _GPIO = GPIO
        GPIO.setmode(GPIO.BCM)
        _GPIO_AVAILABLE = True
except RuntimeError:
    pass
except ImportError:
    pass


# ---- LCD Pin Constants ----
LCD_RS = 22   # Register Select
LCD_EN = 23   # Enable
LCD_D4 = 24   # Data bit 4
LCD_D5 = 25   # Data bit 5
LCD_D6 = 26   # Data bit 6
LCD_D7 = 27   # Data bit 7

LCD_WIDTH = 16

# ---- HD44780 Commands ----
LCD_CLEAR       = 0x01
LCD_HOME        = 0x02
LCD_ENTRY_MODE  = 0x06   # increment cursor, no display shift
LCD_DISPLAY_ON  = 0x0C   # display on, cursor off, blink off
LCD_FUNCTION    = 0x28   # 4‑bit, 2‑line, 5x8 dots
LCD_SET_DDRAM   = 0x80   # set cursor position (base)


class ParallelLCD:
    def __init__(self):
        self.lock = threading.Lock()
        self._init_gpio()
        self.current_line0 = ""
        self.current_line1 = ""

    def _init_gpio(self):
        if not _GPIO_AVAILABLE:
            self._mock = True
            print("[Pi LCD] GPIO unavailable — running in mock mode")
            return

        self._mock = False
        bits = [LCD_D4, LCD_D5, LCD_D6, LCD_D7, LCD_RS, LCD_EN]
        _GPIO.setup(bits, _GPIO.OUT, initial=_GPIO.LOW)

        self._write_cmd(0x33)  # initialize 8‑bit→4‑bit sequence
        self._write_cmd(0x32)
        self._write_cmd(LCD_FUNCTION)
        self._write_cmd(LCD_DISPLAY_ON)
        self._write_cmd(LCD_CLEAR)
        time.sleep(0.002)
        self._write_cmd(LCD_ENTRY_MODE)

        print("[Pi LCD] Initialized successfully")

    def _pulse_enable(self):
        _GPIO.output(LCD_EN, _GPIO.HIGH)
        time.sleep(0.0005)
        _GPIO.output(LCD_EN, _GPIO.LOW)
        time.sleep(0.0001)

    def _write_nibble(self, nibble):
        _GPIO.output(LCD_D4, bool(nibble & 0x01))
        _GPIO.output(LCD_D5, bool(nibble & 0x02))
        _GPIO.output(LCD_D6, bool(nibble & 0x04))
        _GPIO.output(LCD_D7, bool(nibble & 0x08))
        self._pulse_enable()

    def _write_byte(self, value, is_data=True):
        if is_data:
            _GPIO.output(LCD_RS, _GPIO.HIGH)
        else:
            _GPIO.output(LCD_RS, _GPIO.LOW)

        self._write_nibble((value >> 4) & 0x0F)
        self._write_nibble(value & 0x0F)
        time.sleep(0.00005)

    def _write_cmd(self, cmd):
        self._write_byte(cmd, is_data=False)

    def _write_char(self, char):
        self._write_byte(ord(char), is_data=True)

    def clear(self):
        if self._mock:
            return
        with self.lock:
            self._write_cmd(LCD_CLEAR)
            time.sleep(0.003)
            self.current_line0 = ""
            self.current_line1 = ""

    def home(self):
        if self._mock:
            return
        with self.lock:
            self._write_cmd(LCD_HOME)
            time.sleep(0.002)

    def set_cursor(self, col, row):
        if self._mock:
            return
        addr = col + (0x40 if row == 1 else 0x00)
        self._write_cmd(LCD_SET_DDRAM | addr)

    def write_line(self, row, text):
        if self._mock:
            return
        with self.lock:
            self.set_cursor(0, row)

            # Pad or truncate to LCD_WIDTH
            display_text = text[:LCD_WIDTH].ljust(LCD_WIDTH)

            for ch in display_text:
                self._write_char(ch)

            if row == 0:
                self.current_line0 = text
            else:
                self.current_line1 = text

    def write_both(self, line0, line1):
        """Write both lines at once — mirrors Arduino LCD."""
        if self._mock:
            print(f"[Pi LCD MOCK] L0: {line0} | L1: {line1}")
            return
        with self.lock:
            self.write_line(0, line0)
            self.write_line(1, line1)

    def cleanup(self):
        if not self._mock and _GPIO_AVAILABLE:
            with self.lock:
                self.clear()
                _GPIO.cleanup(
                    [LCD_D4, LCD_D5, LCD_D6, LCD_D7, LCD_RS, LCD_EN]
                )
                print("[Pi LCD] GPIO cleaned up")
