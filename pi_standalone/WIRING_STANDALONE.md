# Smart Home Standalone — Full Wiring Guide

All sensors and actuators wire directly to Raspberry Pi GPIO.
No Arduino required. BCM numbering used throughout.

---

## Summary Table

| Component               | BCM GPIO | Physical Pin | Notes                        |
|-------------------------|----------|--------------|------------------------------|
| HC-SR04 #1 TRIG (door)  | GPIO17   | Pin 11       |                              |
| HC-SR04 #1 ECHO (door)  | GPIO27   | Pin 13       | Voltage divider required     |
| HC-SR04 #2 TRIG (room)  | GPIO22   | Pin 15       |                              |
| HC-SR04 #2 ECHO (room)  | GPIO23   | Pin 16       | Voltage divider required     |
| HC-SR501 IR Sensor      | GPIO24   | Pin 18       |                              |
| SG90 Servo PWM          | GPIO18   | Pin 12       | Hardware PWM, external 5V    |
| LED Red                 | GPIO5    | Pin 29       | 220 ohm resistor             |
| LED Green               | GPIO6    | Pin 31       | 220 ohm resistor             |
| LED Yellow              | GPIO13   | Pin 33       | 220 ohm resistor             |
| **LCD SDA (I2C)**       | **GPIO2**| **Pin 3**    | **I2C backpack (PCF8574)**   |
| **LCD SCL (I2C)**       | **GPIO3**| **Pin 5**    | **I2C backpack (PCF8574)**   |

---

## 1. HC-SR04 Ultrasonic Sensors

HC-SR04 runs at 5V but Pi GPIO is 3.3V — the ECHO pin needs a voltage divider.

### Voltage divider for ECHO
```
HC-SR04 ECHO ──┬── 1kΩ ──── Pi GPIO (ECHO)
               └── 2kΩ ──── GND
```

### Sensor 1 — Front Door

| HC-SR04 | Pi                              |
|---------|---------------------------------|
| VCC     | 5V (Pin 2 or 4)                 |
| GND     | GND (Pin 6)                     |
| TRIG    | GPIO17 (Pin 11)                 |
| ECHO    | voltage divider -> GPIO27 (Pin 13) |

### Sensor 2 — Room Occupancy

| HC-SR04 | Pi                              |
|---------|---------------------------------|
| VCC     | 5V (Pin 2 or 4)                 |
| GND     | GND (Pin 6)                     |
| TRIG    | GPIO22 (Pin 15)                 |
| ECHO    | voltage divider -> GPIO23 (Pin 16) |

---

## 2. HC-SR501 IR Motion Sensor

| HC-SR501 | Pi              |
|----------|-----------------|
| VCC      | 5V (Pin 2 or 4) |
| GND      | GND (Pin 6)     |
| OUT      | GPIO24 (Pin 18) |

---

## 3. SG90 Servo Motor

Power the servo from an **external 5V supply** — the Pi's onboard 5V rail cannot handle servo current.

| SG90 Wire         | Connect to                                   |
|-------------------|----------------------------------------------|
| Red (VCC)         | External 5V PSU positive                     |
| Brown/Black (GND) | External PSU GND + Pi GND (shared ground)    |
| Orange (Signal)   | GPIO18 (Pin 12)                              |

Door positions: 0deg = Locked (2.5% duty), 90deg = Unlocked (7.5% duty)

---

## 4. LEDs

Wire each LED through a 220 ohm resistor:

```
Pi GPIO -> 220 ohm -> LED (+) -> LED (-) -> GND
```

| LED    | GPIO  | Physical Pin |
|--------|-------|--------------|
| Red    | GPIO5 | Pin 29       |
| Green  | GPIO6 | Pin 31       |
| Yellow | GPIO13| Pin 33       |

---

## 5. HD44780 LCD 16x2 — I2C Backpack (PCF8574)

> Changed from parallel 4-bit mode to I2C — only 4 wires needed.

| I2C LCD Module | Pi              |
|----------------|-----------------|
| VCC            | 5V (Pin 2 or 4) |
| GND            | GND (Pin 6)     |
| SDA            | GPIO2 (Pin 3)   |
| SCL            | GPIO3 (Pin 5)   |

### Enable I2C on the Pi

```bash
sudo raspi-config
# Interface Options -> I2C -> Enable
sudo reboot
```

Or add to /boot/firmware/config.txt:
```
dtparam=i2c_arm=on
```

### Find the LCD I2C address

```bash
sudo apt-get install -y i2c-tools
sudo i2cdetect -y 1
```

Most PCF8574 modules show up at **0x27** or **0x3F**.
Set it in pi_standalone/.env:
```
LCD_I2C_ADDRESS=0x27
```

---

## 6. Power Plan

| Device          | Power Source       |
|-----------------|--------------------|
| HC-SR04 x2      | Pi 5V (Pin 2/4)    |
| HC-SR501        | Pi 5V (Pin 2/4)    |
| LCD (I2C)       | Pi 5V (Pin 2/4)    |
| LEDs            | Pi 3.3V via GPIO   |
| Servo SG90      | External 5V PSU    |

Always connect external PSU GND to Pi GND (Pin 6 or 14).

---

## 7. Full 40-Pin Header Reference

```
      3.3V [01][02] 5V
 SDA GPIO2 [03][04] 5V
 SCL GPIO3 [05][06] GND
           [07][08]
       GND [09][10]
 DOOR_T17  [11][12] SERVO GPIO18
 DOOR_E27  [13][14] GND
 ROOM_T22  [15][16] ROOM_E GPIO23
           [17][18] IR GPIO24
           [19][20] GND
           [21][22]
           [23][24]
       GND [25][26]
           [27][28]
   LED_R5  [29][30] GND
   LED_G6  [31][32]
  LED_Y13  [33][34] GND
           [35][36]
           [37][38]
       GND [39][40]
```

---

## 8. Troubleshooting

| Symptom                   | Cause                           | Fix                                     |
|---------------------------|---------------------------------|-----------------------------------------|
| Ultrasonic reads 999      | Missing voltage divider         | Add 1k/2k divider on ECHO              |
| LCD blank / no text       | Wrong I2C address               | Run i2cdetect -y 1, update .env        |
| LCD shows only black blocks | Contrast too low              | Turn potentiometer on I2C backpack     |
| i2cdetect shows nothing   | I2C not enabled or bad wiring   | Enable I2C in raspi-config, check SDA/SCL |
| Servo jitters / Pi resets | Servo on Pi 5V rail             | Use external 5V supply for servo       |
| IR always HIGH            | PIR sensitivity too high        | Adjust trim pot on HC-SR501            |
