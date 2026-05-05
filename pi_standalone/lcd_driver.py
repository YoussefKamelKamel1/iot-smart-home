"""
Smart Home Standalone - LCD Driver (HD44780 16x2, 4-bit mode)
---------------------------------------------------------------
Drives a standard HD44780 16x2 LCD character display via
Raspberry Pi GPIO in 4-bit mode. Pins are configurable via config.py.

Wiring (Raspberry Pi GPIO — BCM numbering):
    LCD Pin   ->  Pi GPIO
    --------       -------
    RS        ->   PIN_LCD_RS
    EN        ->   PIN_LCD_EN
    D4        ->   PIN_LCD_D4
    D5        ->   PIN_LCD_D5
    D6        ->   PIN_LCD_D6
    D7        ->   PIN_LCD_D7
    VCC       ->   5V (Pin 2/4)
    GND       ->   GND (Pin 6/9/14/20/25/30/34/39)
    Vo        ->   10k Pot wiper (contrast)
    RW        ->   GND (write-only mode)
    LED+      ->   5V via 220Ω
    LED-      ->   GND
"""

import threading
import time
import os

import config

# ---- GPIO lazy import ----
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
            _GPIO = GPIO
        else:
            _MOCK = True
    except (ImportError, RuntimeError):
        _MOCK = True


# ---- HD44780 Commands ----
LCD_CLEAR       = 0x01
LCD_HOME        = 0x02
LCD_ENTRY_MODE  = 0x06
LCD_DISPLAY_ON  = 0x0C
LCD_FUNCTION    = 0x28
LCD_SET_DDRAM   = 0x80

LCD_WIDTH = 16


class StandaloneLCD:
    def __init__(self):
        _init_gpio()
        self.lock = threading.Lock()
        self.current_line0 = ""
        self.current_line1 = ""

        if not _MOCK:
            pins = [
                config.PIN_LCD_D4, config.PIN_LCD_D5,
                config.PIN_LCD_D6, config.PIN_LCD_D7,
                config.PIN_LCD_RS, config.PIN_LCD_EN,
            ]
            _GPIO.setup(pins, _GPIO.OUT, initial=_GPIO.LOW)

            self._write_cmd(0x33)
            self._write_cmd(0x32)
            self._write_cmd(LCD_FUNCTION)
            self._write_cmd(LCD_DISPLAY_ON)
            self._write_cmd(LCD_CLEAR)
            time.sleep(0.002)
            self._write_cmd(LCD_ENTRY_MODE)
            print("[LCD] Initialized")
        else:
            print("[LCD] Mock mode")

    def _pulse_enable(self):
        _GPIO.output(config.PIN_LCD_EN, _GPIO.HIGH)
        time.sleep(0.0005)
        _GPIO.output(config.PIN_LCD_EN, _GPIO.LOW)
        time.sleep(0.0001)

    def _write_nibble(self, nibble):
        _GPIO.output(config.PIN_LCD_D4, bool(nibble & 0x01))
        _GPIO.output(config.PIN_LCD_D5, bool(nibble & 0x02))
        _GPIO.output(config.PIN_LCD_D6, bool(nibble & 0x04))
        _GPIO.output(config.PIN_LCD_D7, bool(nibble & 0x08))
        self._pulse_enable()

    def _write_byte(self, value, is_data=True):
        _GPIO.output(config.PIN_LCD_RS, _GPIO.HIGH if is_data else _GPIO.LOW)
        self._write_nibble((value >> 4) & 0x0F)
        self._write_nibble(value & 0x0F)
        time.sleep(0.00005)

    def _write_cmd(self, cmd):
        self._write_byte(cmd, is_data=False)

    def _write_char(self, char):
        self._write_byte(ord(char), is_data=True)

    def set_cursor(self, col, row):
        if _MOCK:
            return
        addr = col + (0x40 if row == 1 else 0x00)
        self._write_cmd(LCD_SET_DDRAM | addr)

    def write_line(self, row, text):
        if _MOCK:
            return
        with self.lock:
            self.set_cursor(0, row)
            display_text = text[:LCD_WIDTH].ljust(LCD_WIDTH)
            for ch in display_text:
                self._write_char(ch)
            if row == 0:
                self.current_line0 = text
            else:
                self.current_line1 = text

    def write_both(self, line0, line1):
        if _MOCK:
            print(f"[LCD MOCK] L0: {line0} | L1: {line1}")
            return
        self.write_line(0, line0)
        self.write_line(1, line1)

    def clear(self):
        if _MOCK:
            return
        with self.lock:
            self._write_cmd(LCD_CLEAR)
            time.sleep(0.003)
            self.current_line0 = ""
            self.current_line1 = ""

    def cleanup(self):
        if not _MOCK and _GPIO:
            _GPIO.cleanup()
            print("[LCD] GPIO cleaned up")
