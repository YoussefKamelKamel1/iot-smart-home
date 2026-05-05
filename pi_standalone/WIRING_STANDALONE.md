# Smart Home Standalone - Wiring Guide
## Raspberry Pi Direct Wiring (No Arduino, No ESP32)

All sensors and actuators connect directly to the Raspberry Pi GPIO header. This eliminates the Arduino Uno/Nano and ESP32-CAM from the system.

---

## Table of Contents
1. [Raspberry Pi GPIO Map](#raspberry-pi-gpio-map)
2. [HC-SR04 Ultrasonic Sensors](#hc-sr04-ultrasonic-sensors)
3. [IR Motion Sensor (HC-SR501)](#ir-motion-sensor-hc-sr501)
4. [SG90 Servo Motor](#sg90-servo-motor)
5. [LEDs](#leds)
6. [HD44780 LCD 16x2](#hd44780-lcd-16x2)
7. [Power Considerations](#power-considerations)
8. [Complete Wiring Diagram](#complete-wiring-diagram)
9. [Quick Troubleshooting](#quick-troubleshooting)
10. [Assembly Order](#assembly-order)

---

## Raspberry Pi GPIO Map (40-pin Header)

```
                   +-----+-----+
             3.3V  |  1    2  |  5V
        GPIO2/SDA  |  3    4  |  5V
        GPIO3/SCL  |  5    6  |  GND
            GPIO4  |  7    8  |  GPIO14 (TXD)
              GND  |  9   10  |  GPIO15 (RXD)
           GPIO17  | 11   12  |  GPIO18 (PWM0)  ← Servo
           GPIO27  | 13   14  |  GND
           GPIO22  | 15   16  |  GPIO23
             3.3V  | 17   18  |  GPIO24         ← IR Sensor
          GPIO10   | 19   20  |  GND
           GPIO9   | 21   22  |  GPIO25         ← LCD RS
          GPIO11   | 23   24  |  GPIO8 (CE0)
              GND  | 25   26  |  GPIO7 (CE1)
       ID_SD/GPIO0 | 27   28  |  ID_SC/GPIO1
            GPIO5  | 29   30  |  GND
            GPIO6  | 31   32  |  GPIO12 (PWM0)  ← LCD EN
           GPIO13  | 33   34  |  GND
           GPIO19  | 35   36  |  GPIO16         ← LCD D4
           GPIO20  | 37   38  |  GPIO21         ← LCD D6
              GND  | 39   40  |  GPIO21         ← LCD D6 (* see note)
                   +-----+-----+
```

> **Note:** GPIO21 is on Pin 40. See full assignment table below.

### Full Pin Assignments

| Component          | GPIO (BCM) | Physical Pin | Notes                        |
|--------------------|------------|--------------|------------------------------|
| HC-SR04 #1 Door TRIG | GPIO17  | Pin 11       |                              |
| HC-SR04 #1 Door ECHO | GPIO27  | Pin 13       | **Voltage divider required** |
| HC-SR04 #2 Room TRIG | GPIO22  | Pin 15       |                              |
| HC-SR04 #2 Room ECHO | GPIO23  | Pin 16       | **Voltage divider required** |
| IR Motion Sensor   | GPIO24     | Pin 18       |                              |
| Servo SG90 Signal  | GPIO18     | Pin 12       | Hardware PWM capable         |
| LED Red            | GPIO5      | Pin 29       | 220Ω resistor in series      |
| LED Green          | GPIO6      | Pin 31       | 220Ω resistor in series      |
| LED Yellow         | GPIO13     | Pin 33       | 220Ω resistor in series      |
| LCD RS             | GPIO25     | Pin 22       |                              |
| LCD EN             | GPIO12     | Pin 32       |                              |
| LCD D4             | GPIO16     | Pin 36       |                              |
| LCD D5             | GPIO20     | Pin 38       |                              |
| LCD D6             | GPIO21     | Pin 40       |                              |
| LCD D7             | GPIO26     | Pin 37       |                              |

---

## HC-SR04 Ultrasonic Sensors

> **CRITICAL:** HC-SR04 operates at 5V. Raspberry Pi GPIO is **3.3V tolerant only**.
> The ECHO pin outputs 5V and **must** be stepped down with a voltage divider.

### Voltage Divider for ECHO Pins

```
HC-SR04 ECHO ----[ 1kΩ ]----+---- Pi GPIO (ECHO pin)
                             |
                            [ 2kΩ ]
                             |
                            GND
```

Use 1kΩ + 2kΩ resistors. This divides 5V → ~3.33V (safe for Pi).

### Wiring (Sensor #1 — Door)

```
HC-SR04 Pin       Raspberry Pi
-----------       -------------
VCC         ----> 5V  (Pin 2 or 4)
GND         ----> GND (Pin 6/9/14/etc.)
TRIG        ----> GPIO17 (Pin 11)
ECHO        ----> Voltage Divider → GPIO27 (Pin 13)
```

### Wiring (Sensor #2 — Room)

```
HC-SR04 Pin       Raspberry Pi
-----------       -------------
VCC         ----> 5V  (Pin 2 or 4)
GND         ----> GND
TRIG        ----> GPIO22 (Pin 15)
ECHO        ----> Voltage Divider → GPIO23 (Pin 16)
```

> **Placement Tips:**
> - Door sensor: Mount facing outward above the front door frame, angled slightly down.
> - Room sensor: Mount at ceiling height, facing the center of the room.
> - Keep sensors at least 15cm apart to avoid ultrasonic crosstalk.

---

## IR Motion Sensor (HC-SR501)

The HC-SR501 can operate at 5V or 3.3V (via onboard regulator). Wire for 5V with voltage divider on OUT, or use 3.3V directly if your module supports it.

### Option A: 5V Operation (more reliable range)

```
IR Sensor Pin     Raspberry Pi
-------------     -------------
VCC         ----> 5V  (Pin 2)
GND         ----> GND
OUT         ----> Voltage Divider (1k+2k) → GPIO24 (Pin 18)
```

### Option B: 3.3V Operation (simpler wiring, shorter range)

```
IR Sensor Pin     Raspberry Pi
-------------     -------------
VCC         ----> 3.3V (Pin 1 or 17)
GND         ----> GND
OUT         ----> GPIO24 (Pin 18)  — directly, safe at 3.3V
```

> **Adjustment:** Set both potentiometers (delay time + sensitivity) to ~50% for initial testing.

---

## SG90 Servo Motor

> **WARNING:** The SG90 can draw up to 750mA when stalling. The Pi's 5V pin cannot safely supply this.
> **Use an external 5V 2A power supply** with common ground to the Pi.

```
External PSU +5V ------> Servo Red (+)
External PSU GND ------> Servo Brown (-)
External PSU GND ------> Pi GND (Pin 6/14/etc.)  ← COMMON GROUND REQUIRED
Pi GPIO18 (Pin 12) ---> Servo Orange (Signal)
```

```
  ┌─────────────┐
  │ Ext 5V PSU  │── +5V ── Servo Red
  │             │── GND ──┬── Servo Brown
  └─────────────┘         ├── Pi GND (common!)
                          └── All other GNDs
```

> **Do NOT power the servo from the Pi's 5V pin** — it can cause Pi brownouts or permanent damage.

---

## LEDs

Each LED needs a current-limiting resistor in series. With 3.3V GPIO and 220Ω resistor, current is ~8mA (visible but Pi-safe).

```
GPIO5  (Pin 29) ----[ 220Ω ]---- LED Red Anode (+)    -- LED Cathode (-) ---- GND
GPIO6  (Pin 31) ----[ 220Ω ]---- LED Green Anode (+)  -- LED Cathode (-) ---- GND
GPIO13 (Pin 33) ----[ 220Ω ]---- LED Yellow Anode (+) -- LED Cathode (-) ---- GND
```

> Long leg = Anode (+), Short leg = Cathode (-).
> Use a common GND rail on your breadboard for all LED cathodes.

---

## HD44780 LCD 16x2 (4-bit mode)

```
LCD Pin   Label   ->  Raspberry Pi
--------  ------       -------------
 1        VSS      ->  GND  (Pin 6/14/20/25/30/34/39)
 2        VDD      ->  5V   (Pin 2 or 4)
 3        Vo       ->  10k Potentiometer wiper (contrast adjustment)
 4        RS       ->  GPIO25 (Pin 22)
 5        RW       ->  GND  (write-only — tie LOW)
 6        EN       ->  GPIO12 (Pin 32)
 7        D0       ->  (not connected — 4-bit mode)
 8        D1       ->  (not connected)
 9        D2       ->  (not connected)
10        D3       ->  (not connected)
11        D4       ->  GPIO16 (Pin 36)
12        D5       ->  GPIO20 (Pin 38)
13        D6       ->  GPIO21 (Pin 40)
14        D7       ->  GPIO26 (Pin 37)
15        LED+     ->  5V via 220Ω (backlight)
16        LED-     ->  GND
```

**Contrast Potentiometer:**
```
    5V ───[ 10k Pot ]─── GND
               │
              Wiper ─── LCD Pin 3 (Vo)
```

Rotate the pot until characters are clearly visible (usually near center).

---

## Power Considerations

| Device             | Voltage | Peak Current | Power Source              |
|--------------------|---------|--------------|---------------------------|
| Raspberry Pi 4/5   | 5V      | 3A           | Official Pi PSU (USB-C)   |
| HC-SR04 x2         | 5V      | 30mA         | Pi 5V Pin                 |
| IR Motion Sensor   | 5V/3.3V | 1mA          | Pi 5V or 3.3V Pin         |
| Servo SG90         | 5V      | 750mA        | **External 5V 2A PSU**    |
| LEDs x3            | 3.3V    | 24mA         | Pi GPIO (via 220Ω)        |
| LCD 16x2 Parallel  | 5V      | 25mA         | Pi 5V Pin                 |

### Power Supply Layout

```
  ┌──────────────────────────────────────┐
  │ Raspberry Pi 4/5                     │
  │   USB-C ─── Official 5V/3A PSU       │
  │   5V Pin 2 ─── HC-SR04 #1 VCC        │
  │   5V Pin 4 ─── HC-SR04 #2 VCC        │
  │   5V Pin   ─── IR Sensor VCC         │
  │   5V Pin   ─── LCD VDD + LED+ (220Ω) │
  │   GND Pins ─── All GNDs (common)     │
  └──────────────────────────────────────┘

  ┌──────────────────────────────────────┐
  │ External 5V 2A PSU                   │
  │   +5V ─── Servo Red (+5V)            │
  │   GND ───┬── Servo Brown (GND)       │
  │          └── Pi GND  (COMMON!)       │
  └──────────────────────────────────────┘
```

**ALL GROUNDS MUST BE TIED TOGETHER.** Without a common ground, the servo will not respond to Pi PWM signals.

---

## Complete Wiring Diagram

```
                       PI GPIO HEADER (40-pin)
                    ┌──────────────────────────────┐
                   │                                │
     Breadboard    │   Pin 2  (5V)  ─── VCC to both │
    ┌──────────┐   │                     HC-SR04s    │
    │HC-SR04#1 │   │   Pin 11 (GPIO17)── TRIG  #1  │
    │ Door     │   │   Pin 13 (GPIO27)── [Div] ECHO#1│
    │          │   │                                │
    │HC-SR04#2 │   │   Pin 15 (GPIO22)── TRIG  #2  │
    │ Room     │   │   Pin 16 (GPIO23)── [Div] ECHO#2│
    │          │   │                                │
    │ IR Sensor│   │   Pin 18 (GPIO24)── OUT        │
    │          │   │                                │
    │   Servo  │   │   Pin 12 (GPIO18)── Signal     │
    │          │   │   Ext PSU  +5V ─── Power       │
    │          │   │   Ext PSU  GND ─── GND         │
    │          │   │                                │
    │   LEDs   │   │   Pin 29 (GPIO5)──[220Ω] RED  │
    │          │   │   Pin 31 (GPIO6)──[220Ω] GRN  │
    │          │   │   Pin 33 (GPIO13)-[220Ω] YEL  │
    │          │   │                                │
    │   LCD    │   │   Pin 22 (GPIO25)── RS         │
    │  HD44780 │   │   Pin 32 (GPIO12)── EN         │
    │   16x2   │   │   Pin 36 (GPIO16)── D4         │
    │          │   │   Pin 38 (GPIO20)── D5         │
    │          │   │   Pin 40 (GPIO21)── D6         │
    │          │   │   Pin 37 (GPIO26)── D7         │
    │          │   │   Pin 6  (GND) ──── VSS,RW,LED-│
    │          │   │   Pin 2  (5V) ──── VDD,LED+/220│
    │          │   │                                │
    │  Legend: │   │  [Div] = 1kΩ+2kΩ voltage div. │
    │  ──── Wire │   │  [220Ω] = current limit R   │
    └──────────┘   └──────────────────────────────┘
```

---

## Quick Troubleshooting

| Symptom                          | Check                                              |
|----------------------------------|----------------------------------------------------|
| Ultrasonic reads 0 or 999        | Voltage divider on ECHO pin, TRIG/ECHO wiring      |
| IR sensor always LOW/HIGH        | Sensitivity pot adjustment, power to sensor        |
| Servo not moving                 | External 5V PSU connected, common GND to Pi        |
| Servo jittering/humming          | Set PWM duty to 0 after movement, external PSU     |
| LCD blank                       | Contrast pot position, GPIO connections            |
| LCD shows blocks (one row)       | Contrast pot, check D4-D7 wiring                   |
| LCD shows garbage                | Check RW tied to GND, wiring order                 |
| LED not lighting                 | LED polarity (long leg = +), 220Ω in series        |
| Pi overheats / crashes           | Servo powered from Pi 5V pin — use external PSU    |
| Face detection always fails      | Check laptop running face_camsvr.py on port 5001   |
| MQTT not connecting              | Check certs path, endpoint, network access         |

---

## Assembly Order (Recommended)

1. **Test the Pi alone** — boot, connect to WiFi, enable SSH
2. **Wire LEDs** (with resistors) — simplest test: blink via GPIO
3. **Wire LCD** — verify text displays with contrast pot adjusted
4. **Wire IR sensor** — test with simple script reading GPIO24
5. **Wire HC-SR04 sensors** (with voltage dividers) — test distance readings
6. **Wire Servo** (with external PSU and common GND) — test PWM sweep
7. **Start `app.py`** — verify sensor readings on dashboard at `http://<pi-ip>:5000`
8. **Set up laptop camera server** — run `face_camsvr.py` on laptop
9. **Test face detection** — verify Pi gets results from laptop
10. **Configure Telegram bot** — set token, send `/start`, test commands
11. **Configure MQTT/AWS IoT** — set endpoint, place certs, verify cloud data
