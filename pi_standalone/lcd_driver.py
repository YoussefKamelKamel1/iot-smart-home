"""
Smart Home Standalone - LCD Driver (HD44780 via I2C backpack, e.g. PCF8574)
---------------------------------------------------------------------------
Drives a 16x2 HD44780 LCD through an I2C expander (PCF8574).
Only 4 wires needed: VCC, GND, SDA (GPIO2), SCL (GPIO3).

Default I2C address: 0x27 — override via LCD_I2C_ADDRESS in .env.
Run `sudo i2cdetect -y 1` to find your module's address (usually 0x27 or 0x3F).
"""

import threading
import os
import time

import config

LCD_WIDTH = 16
_MOCK    = False
_lcd     = None


def _init_lcd():
    global _lcd, _MOCK

    if os.name != "posix":
        _MOCK = True
        print("[LCD] Mock mode (not on Linux/Pi)")
        return

    try:
        from RPLCD.i2c import CharLCD
        _lcd = CharLCD(
            i2c_expander="PCF8574",
            address=config.LCD_I2C_ADDRESS,
            port=config.LCD_I2C_BUS,
            cols=16,
            rows=2,
            dotsize=8,
            charmap="A02",
            auto_linebreaks=False,
        )
        _lcd.clear()
        print(f"[LCD] I2C LCD ready at 0x{config.LCD_I2C_ADDRESS:02X} (bus {config.LCD_I2C_BUS})")
    except ImportError:
        _MOCK = True
        print("[LCD] RPLCD not installed — mock mode")
    except Exception as e:
        _MOCK = True
        print(f"[LCD] I2C init failed ({e}) — mock mode. "
              f"Check wiring and address (run: sudo i2cdetect -y 1)")


class StandaloneLCD:
    def __init__(self):
        _init_lcd()
        self.lock = threading.Lock()
        self.current_line0 = ""
        self.current_line1 = ""

    def write_line(self, row, text):
        if _MOCK or _lcd is None:
            return
        with self.lock:
            try:
                _lcd.cursor_pos = (row, 0)
                display_text = text[:LCD_WIDTH].ljust(LCD_WIDTH)
                _lcd.write_string(display_text)
                if row == 0:
                    self.current_line0 = text
                else:
                    self.current_line1 = text
            except Exception as e:
                print(f"[LCD] Write error: {e}")

    def write_both(self, line0, line1):
        if _MOCK:
            print(f"[LCD MOCK] L0: {line0} | L1: {line1}")
            return
        self.write_line(0, line0)
        self.write_line(1, line1)

    def clear(self):
        if _MOCK or _lcd is None:
            return
        with self.lock:
            try:
                _lcd.clear()
                self.current_line0 = ""
                self.current_line1 = ""
            except Exception as e:
                print(f"[LCD] Clear error: {e}")

    def cleanup(self):
        if _MOCK or _lcd is None:
            return
        try:
            _lcd.close(clear=True)
            print("[LCD] Closed")
        except Exception:
            pass
