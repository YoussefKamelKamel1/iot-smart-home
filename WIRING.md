# Smart Home Command Center - Wiring Guide

## Table of Contents
1. [Arduino Uno/Nano Wiring](#arduino-uno--nano-wiring)
2. [ESP32-CAM Wiring](#esp32-cam-wiring)
3. [Raspberry Pi Connections](#raspberry-pi-connections)
4. [Power Considerations](#power-considerations)
5. [Complete Wiring Diagram (ASCII)](#complete-wiring-diagram)

---

## Arduino Uno / Nano Wiring

### Pin Mapping Overview

| Arduino Pin | Component          | Wire Color (suggested) |
|-------------|--------------------|------------------------|
| D2          | HC-SR04 #1 TRIG    | Orange                 |
| D3          | HC-SR04 #1 ECHO    | Yellow                 |
| D4          | HC-SR04 #2 TRIG    | Orange                 |
| D5          | HC-SR04 #2 ECHO    | Yellow                 |
| D6          | IR Sensor OUT      | White                  |
| D9          | Servo SG90 Signal  | Blue                   |
| D10         | LED Red Anode      | Red                    |
| D11         | LED Green Anode    | Green                  |
| D12         | LED Yellow Anode   | Yellow                 |
| A4 (SDA)    | LCD I2C SDA        | Blue                   |
| A5 (SCL)    | LCD I2C SCL        | Purple                 |
| 5V          | HC-SR04 VCC x2     | Red                    |
| 5V          | IR Sensor VCC      | Red                    |
| 5V          | Servo VCC          | Red                    |
| 5V          | LCD VCC            | Red                    |
| GND         | ALL GNDs           | Black                  |

---

### 1. HC-SR04 Ultrasonic Sensor #1 (Front Door)

```
HC-SR04          Arduino
--------         -------
VCC      ----->  5V
GND      ----->  GND
TRIG     ----->  D2
ECHO     ----->  D3 (via voltage divider*)
```

> ***IMPORTANT:** The HC-SR04 is a 5V device. Its ECHO pin outputs 5V.
> Arduino Uno/Nano 5V logic is compatible directly.
> If using a 3.3V Arduino, use a **voltage divider** on ECHO:
>
> ```
>   ECHO ----[ 1kΩ ]----+---- D3
>                        |
>                       [ 2kΩ ]
>                        |
>                       GND
> ```
>
> This divides 5V down to ~3.3V.

---

### 2. HC-SR04 Ultrasonic Sensor #2 (Room Occupancy)

```
HC-SR04          Arduino
--------         -------
VCC      ----->  5V
GND      ----->  GND
TRIG     ----->  D4
ECHO     ----->  D5 (via voltage divider*)
```

Same voltage divider note as sensor #1 applies.

---

### 3. IR Motion Sensor (HC-SR501 or similar)

```
IR Sensor        Arduino
---------        -------
VCC      ----->  5V
GND      ----->  GND
OUT      ----->  D6
```

> The HC-SR501 has two adjustment potentiometers:
> - **Delay Time:** How long output stays HIGH after motion (clockwise = longer)
> - **Sensitivity:** Detection range (clockwise = more sensitive, up to ~7m)
>
> Set both to ~50% for initial testing.

---

### 4. Servo Motor (SG90)

```
SG90 Servo       Arduino
---------        -------
Brown    ----->  GND
Red      ----->  5V     (external 5V PSU recommended if servo draws >500mA)
Orange   ----->  D9 (PWM)
```

> **WARNING:** The SG90 can draw up to 750mA when stalling. If powered from Arduino's 5V pin, it may cause brownouts.
> **Recommendation:** Use an external 5V 2A power supply for the servo, with common GND to Arduino.
>
> ```
>   External 5V PSU:
>     +5V ---- Servo Red
>     GND ---- Servo Brown
>     GND ---- Arduino GND (common ground!)
> ```


---

### 5. LEDs

```
LED Red:
  Arduino D10 ----[ 220Ω ]---- LED Anode (+)
  LED Cathode (-) -----------> GND

LED Green:
  Arduino D11 ----[ 220Ω ]---- LED Anode (+)
  LED Cathode (-) -----------> GND

LED Yellow:
  Arduino D12 ----[ 220Ω ]---- LED Anode (+)
  LED Cathode (-) -----------> GND
```

> Resistor value: 220Ω provides ~13mA at 5V (safe for standard LEDs).
> Long leg = Anode (+), Short leg = Cathode (-).

---

### 6. LCD 16x2 I2C

```
LCD I2C Module    Arduino
--------------    -------
VCC        -----> 5V
GND        -----> GND
SDA        -----> A4
SCL        -----> A5
```

> **I2C Address:** Default is `0x27`. Some modules use `0x3F`.
> If the LCD shows nothing, run an I2C scanner sketch to find the correct address:
>
> ```cpp
> #include <Wire.h>
> void setup() {
>   Wire.begin();
>   Serial.begin(9600);
>   for (byte addr = 1; addr < 127; addr++) {
>     Wire.beginTransmission(addr);
>     if (Wire.endTransmission() == 0) {
>       Serial.print("Device at 0x");
>       Serial.println(addr, HEX);
>     }
>   }
> }
> void loop() {}
> ```
>
> Update `LCD_ADDRESS` in `main.ino` to match your module.

---

## ESP32-CAM Wiring

The ESP32-CAM (AI-Thinker) has the camera module pre-wired on the PCB. The only connections are for power and programming.

### Programming via FTDI Adapter (USB-to-Serial)

```
FTDI              ESP32-CAM
----              ---------
5V          -----> 5V       (NOT 3.3V — the board has an onboard regulator)
GND         -----> GND
TX          -----> U0R      (GPIO3 / RX)
RX          -----> U0T      (GPIO1 / TX)
```

### Upload Procedure

```
1. Connect FTDI as above
2. Short GPIO0 to GND (puts ESP32 in flash mode)
3. Press RST button (or cycle power while GPIO0 is grounded)
4. Upload sketch in Arduino IDE: Board = "AI Thinker ESP32-CAM"
5. After upload: REMOVE the GPIO0-GND jumper
6. Press RST to run the new firmware
```

### Camera Pin Assignments (on PCB)

The camera is soldered directly to the ESP32-CAM board. For reference, the internal connections are:

```
Camera Pin    ESP32 GPIO
-----------   ----------
Y2            5
Y3            18
Y4            19
Y5            21
Y6            36 (input only — no internal pullup/down)
Y7            39 (input only)
Y8            34 (input only)
Y9            35 (input only)
XCLK          0
PCLK          22
VSYNC         25
HREF          23
SIOD          26
SIOC          27
PWDN          32
RESET         -1 (not connected)
```

### Optional: External Antenna

The ESP32-CAM has an onboard PCB antenna and a U.FL connector for an external antenna. The 0Ω resistor near the connector selects which one:
- **As shipped:** Resistor bridges PCB antenna pads → uses PCB antenna
- **For external antenna:** Move the 0Ω resistor to bridge the U.FL pads, then connect a 2.4GHz antenna to the U.FL connector.

---

## Raspberry Pi Connections

The Raspberry Pi is the hub. It connects to both the Arduino and ESP32-CAM, plus receives the camera stream via WiFi.

### Pi to Arduino (USB Serial)

```
Raspberry Pi          Arduino
-------------         -------
USB Port       -----> USB Port (via USB-B cable)
```

> The Arduino appears as a serial device at `/dev/ttyUSB0` (or `/dev/ttyACM0` for Nano).
> Verify with: `ls /dev/tty*`

### Pi to ESP32-CAM (WiFi)

```
Raspberry Pi ~~~~ WiFi ~~~~ ESP32-CAM
```

No physical connection needed. Both connect to the same WiFi network.
The Pi polls `http://<ESP32_IP>/capture` for snapshots and proxies `http://<ESP32_IP>:81/stream` for the live video.

### Pi to Parallel LCD (HD44780 16x2)

This LCD mirrors the Arduino I2C LCD — both displays show the same door status, alerts, and welcome messages. The Pi drives it in 4‑bit mode via GPIO.

```
LCD Pin    Label    ->  Raspberry Pi
--------   ------       -------------
1          VSS      ->  GND              (Pin 6/9/14/20/25/30/34/39)
2          VDD      ->  5V               (Pin 2 or 4)
3          Vo       ->  Potentiometer    10k pot: outer pins to 5V & GND, wiper to Vo
4          RS       ->  GPIO22           (Pin 15)
5          RW       ->  GND              (write‑only — tie low)
6          EN       ->  GPIO23           (Pin 16)
7          D0       ->  (not connected)
8          D1       ->  (not connected)
9          D2       ->  (not connected)
10         D3       ->  (not connected)
11         D4       ->  GPIO24           (Pin 18)
12         D5       ->  GPIO25           (Pin 22)
13         D6       ->  GPIO26           (Pin 37)
14         D7       ->  GPIO27           (Pin 13)
15         LED+     ->  5V via 220Ω      (Pin 2 or 4, through resistor)
16         LED-     ->  GND              (Pin 6/9/14/...)
```

> **4‑bit mode:** Only D4–D7 are connected (D0–D3 are left floating).
> **Contrast:** Connect a 10k potentiometer between 5V and GND, wiper to Vo (pin 3). Adjust until characters are clearly visible.
> **Backlight:** The 220Ω resistor on LED+ limits backlight current to ~13mA. Omit if you want the backlight off.
> **RW pin:** Tied to GND for write‑only mode — we never read from the LCD.

```
                  ┌─────────────────────────────────────┐
                  │ Raspberry Pi GPIO Header (40‑pin)     │
                  │                                       │
  GPIO22 (Pin 15) ├──── RS ────────── LCD Pin 4          │
  GPIO23 (Pin 16) ├──── EN ────────── LCD Pin 6          │
  GPIO24 (Pin 18) ├──── D4 ────────── LCD Pin 11         │
  GPIO25 (Pin 22) ├──── D5 ────────── LCD Pin 12         │
  GPIO26 (Pin 37) ├──── D6 ────────── LCD Pin 13         │
  GPIO27 (Pin 13) ├──── D7 ────────── LCD Pin 14         │
      5V (Pin 2)  ├────┬───────────── LCD Pin 2  (VDD)   │
                  │    ├──[220Ω]──── LCD Pin 15 (LED+)   │
  GND (Pin 6/9)   ├────┼──────────── LCD Pin 1  (VSS)   │
                  │    ├──────────── LCD Pin 5  (RW)     │
                  │    ├──────────── LCD Pin 16 (LED-)   │
                  │    └──[Pot GND]─ 10k pot low side    │
      5V (Pin 4)  ├────[Pot +5V]── 10k pot high side    │
                  │    [Pot Wiper]── LCD Pin 3  (Vo)    │
                  └─────────────────────────────────────┘
```

### Optional: Pi GPIO for Additional Sensors

If you want to wire sensors directly to the Raspberry Pi GPIO (instead of through Arduino):

```
Sensor             Raspberry Pi GPIO
------             -----------------
DHT22 VCC           3.3V (Pin 1)
DHT22 DATA          GPIO4 (Pin 7)
DHT22 GND           GND (Pin 9)
PIR VCC             5V (Pin 2)
PIR OUT             GPIO17 (Pin 11)
PIR GND             GND (Pin 14)
```

---

## Power Considerations

| Device             | Voltage | Current (peak) | Recommended PSU |
|--------------------|---------|----------------|-----------------|
| Arduino Uno        | 5V      | 500mA          | Via Pi USB      |
| ESP32-CAM          | 5V      | 600mA          | Separate 5V/2A  |
| Servo SG90 x1      | 5V      | 750mA          | External 5V/2A  |
| HC-SR04 x2         | 5V      | 30mA           | Arduino 5V pin  |
| IR Sensor          | 5V      | 1mA            | Arduino 5V pin  |
| LEDs x3 (220Ω)     | 5V      | 40mA           | Arduino 5V pin  |
| LCD 16x2 I2C       | 5V      | 25mA           | Arduino 5V pin  |
| LCD 16x2 Parallel   | 5V      | 25mA           | Pi 5V pin       |
| Raspberry Pi 4     | 5V      | 3A             | Official Pi PSU |

### Power Supply Layout

```
          ┌──────────────────────────────────────┐
          │           Raspberry Pi               │
          │     USB Port  ──────── Arduino       │
          │              (provides 5V/500mA)      │
          └──────────────────────────────────────┘

          ┌──────────────────────────────────────┐
          │  External 5V 2A PSU                  │
          │    ├── Servo (Red)                   │
          │    ├── ESP32-CAM (5V pin)            │
          │    └── GND ───┬── Arduino GND        │
          │               ├── Servo GND          │
          │               └── ESP32-CAM GND      │
          └──────────────────────────────────────┘

          ALL GROUNDS TIED TOGETHER!
```

---

## Complete Wiring Diagram (ASCII)

```
                              ┌──────────────────────────────────────────────────────┐
                              │                  BREADBOARD LAYOUT                    │
                              └──────────────────────────────────────────────────────┘

    ARDUINO UNO/NANO
    ┌────────────────┐
    │                │
    │  D2  ──────────┐─────────── TRIG  ┌──────────────┐
    │  D3  ──────────│─────────── ECHO  │  HC-SR04 #1  │  Front Door
    │                │          ┌─────── 5V             │
    │  D4  ──────────│──────────│─────── GND            │
    │  D5  ──────────│──────────│────── TRIG  ┌────────┴─────┐
    │                │          │────── ECHO  │  HC-SR04 #2  │  Room
    │  D6  ─────────┐│          │───── 5V     └──────────────┘
    │               ││          │───── GND
    │  D9  ─────────││────────┐ │                   ★ Legend:
    │               ││   S ┌──┴─┴──┐                ─── Signal wire
    │  D10 ─────────││   G │ SG90  │                ═══ Power rail
    │  D11 ─────────││   C │ Servo │
    │  D12 ─────────││     └───────┘
    │               ││
    │  A4(SDA) ─────││──────── SDA  ┌──────────────┐
    │  A5(SCL) ─────││──────── SCL  │  LCD 16x2    │
    │               ││       ┌───── 5V    I2C       │
    │  5V ──────────││───────│───── GND └──────────────┘
    │  GND ─────────││───────│──┬── GND (common)
    │               ││───────│──│───────────────────────┐
    └───────────────┘        │  │                       │
                             │  │   ┌─────────────┐     │
    ┌──────────────┐         │  │   │ IR Sensor   │     │
    │ LED Red   ───│─────────│──│───│ OUT ── D6   │     │
    │    [220Ω] ───│─────────┘  │   │ VCC ── 5V   │     │
    │ LED Green ───│────────────│───│ GND ── GND  │     │
    │    [220Ω] ───│────────────│   └─────────────┘     │
    │ LED Yellow ──│────────────│                       │
    │    [220Ω] ───│────────────│   POWER RAIL           │
    └──────────────┘            │   ═══════════          │
                                └───────────────────────┘

                              ┌──────────────────────────────────┐
                              │    ESP32-CAM (separate board)    │
                              │                                  │
                              │   5V ── External PSU +5V         │
                              │   GND ── Common GND              │
                              │                                  │
                              │   Camera is pre-wired on PCB     │
                              └──────────────────────────────────┘

                              ┌──────────────────────────────────┐
                              │      RASPBERRY PI                │
                              │                                  │
                              │   USB ──────── Arduino USB       │
                              │   WiFi ~~~~~~ ESP32-CAM          │
                              │                                  │
                              │   GPIO22 ──── RS  ─── LCD Pin 4 │
                              │   GPIO23 ──── EN  ─── LCD Pin 6 │
                              │   GPIO24 ──── D4  ─── LCD Pin 11│
                              │   GPIO25 ──── D5  ─── LCD Pin 12│
                              │   GPIO26 ──── D6  ─── LCD Pin 13│
                              │   GPIO27 ──── D7  ─── LCD Pin 14│
                              │   5V ──── LCD VDD + LED+/220Ω   │
                              │   GND ─── LCD VSS,RW,LED-, Pot  │
                              │   Pot Wiper ─── LCD Vo (contrast)│
                              └──────────────────────────────────┘
```



---

## Quick Troubleshooting

| Symptom                       | Check                                           |
|-------------------------------|-------------------------------------------------|
| No serial data from Arduino   | USB cable, correct port in config.py           |
| ESP32-CAM not streaming       | WiFi credentials, IP address in serial monitor |
| Face detection not working    | Install `face_recognition`, check known_faces/ |
| LCD blank                     | I2C address (0x27 vs 0x3F), contrast pot       |
| Pi LCD blank / rows of blocks | Contrast pot, check GPIO wiring, 5V power       |
| Servo not moving              | External power for servo, common GND            |
| Ultrasonic reads 0 or 999     | Check TRIG/ECHO wiring, voltage divider on ECHO|
| LEDs not lighting             | Correct polarity (long leg = +), 220Ω resistor  |
| Telegram bot not responding   | Token in config.py, bot started with /start    |

---

## Assembly Order (Recommended)

1. Wire HC-SR04 sensors and test with simple sketch
2. Wire IR sensor and test
3. Wire LEDs (with resistors) and test
4. Wire Servo (with external power) and test
5. Wire LCD I2C (Arduino) and test with I2C scanner
6. Wire Parallel LCD (Raspberry Pi) and test contrast
7. Upload `arduino/main.ino` — verify JSON serial output
8. Upload `espcam/stream.ino` — verify stream in browser
9. Connect Arduino to Raspberry Pi via USB
10. Start `serial_reader.py` — verify state updates
11. Run `app.py` — open dashboard at http://raspberrypi.local:5000
