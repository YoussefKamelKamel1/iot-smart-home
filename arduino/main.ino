/**
 * Smart Home Command Center - Arduino Firmware
 * ==============================================
 *
 * Handles all physical I/O:
 *   - 2x HC-SR04 ultrasonic sensors (door + room)
 *   - 1x IR motion sensor (entryway)
 *   - 1x SG90 Servo motor (door lock)
 *   - 3x LEDs (red, green, yellow)
 *   - 1x 16x2 I2C LCD display
 *
 * Outputs JSON over serial every 500ms to Raspberry Pi.
 * Accepts commands: LOCK, UNLOCK, LED_RED, LED_GRN, LED_YEL, LED_OFF, LCD:<msg>
 *
 * Wiring Guide:
 *   HC-SR04 #1 TRIG -> D2, ECHO -> D3 (Front door)
 *   HC-SR04 #2 TRIG -> D4, ECHO -> D5 (Room occupancy)
 *   IR Sensor OUT -> D6
 *   Servo Signal -> D9 (PWM)
 *   LED Red -> D10
 *   LED Green -> D11
 *   LED Yellow -> D12
 *   LCD SDA -> A4 (I2C)
 *   LCD SCL -> A5 (I2C)
 */

#include <Servo.h>
#include <Wire.h>
#include <LiquidCrystal_I2C.h>

// ---- Pin Definitions ----

// HC-SR04 Ultrasonic Sensors
#define TRIG_DOOR 2
#define ECHO_DOOR 3
#define TRIG_ROOM 4
#define ECHO_ROOM 5

// IR Motion Sensor
#define IR_SENSOR 6

// Servo Motor
#define SERVO_PIN 9

// LEDs
#define LED_RED    10
#define LED_GREEN  11
#define LED_YELLOW 12

// LCD (20x4 I2C address 0x27)
// NOTE: Adjust address 0x27 to 0x3F if common alternative
#define LCD_ADDRESS 0x27
#define LCD_COLS 16
#define LCD_ROWS 2

// ---- Thresholds ----
#define DOOR_THRESHOLD 50    // cm — someone at door
#define ROOM_THRESHOLD 100   // cm — room occupied

// ---- Servo Angles ----
#define SERVO_LOCKED   0
#define SERVO_UNLOCKED 90

// ---- Objects ----
Servo doorServo;
LiquidCrystal_I2C lcd(LCD_ADDRESS, LCD_COLS, LCD_ROWS);

// ---- State ----
bool doorLocked = true;
bool ledRedOn = false;
bool ledGreenOn = false;
bool ledYellowOn = false;
unsigned long lastSend = 0;
String lcdLine0 = "Smart Home";
String lcdLine1 = "System Ready";
unsigned long lcdScrollTimer = 0;
int lcdScrollIndex = 0;

void setup() {
  Serial.begin(9600);

  // HC-SR04 pins
  pinMode(TRIG_DOOR, OUTPUT);
  pinMode(ECHO_DOOR, INPUT);
  pinMode(TRIG_ROOM, OUTPUT);
  pinMode(ECHO_ROOM, INPUT);

  // IR sensor
  pinMode(IR_SENSOR, INPUT);

  // LEDs
  pinMode(LED_RED, OUTPUT);
  pinMode(LED_GREEN, OUTPUT);
  pinMode(LED_YELLOW, OUTPUT);

  // Servo
  doorServo.attach(SERVO_PIN);
  doorServo.write(SERVO_LOCKED);
  byte allOff = LOW;
  digitalWrite(LED_RED, LOW);
  digitalWrite(LED_GREEN, LOW);
  digitalWrite(LED_YELLOW, LOW);

  // LCD
  lcd.init();
  lcd.backlight();
  lcd.setCursor(0, 0);
  lcd.print("Smart Home");
  lcd.setCursor(0, 1);
  lcd.print("System Ready");

  delay(1000);
  lcd.clear();
}

void loop() {
  handleSerialCommands();
  handleLCDScroll();
  sendSensorData();
  delay(500);
}

// ---- Ultrasonic Distance ----
float readUltrasonic(int trigPin, int echoPin) {
  digitalWrite(trigPin, LOW);
  delayMicroseconds(2);
  digitalWrite(trigPin, HIGH);
  delayMicroseconds(10);
  digitalWrite(trigPin, LOW);

  long duration = pulseIn(echoPin, HIGH, 30000);
  float distance = duration * 0.034 / 2.0;

  if (distance <= 0 || distance > 400) {
    return 999;
  }
  return distance;
}

// ---- IR Sensor ----
int readIRSensor() {
  return digitalRead(IR_SENSOR);
}

void sendSensorData() {
  float doorDist = readUltrasonic(TRIG_DOOR, ECHO_DOOR);
  float roomDist = readUltrasonic(TRIG_ROOM, ECHO_ROOM);
  int irMotion = readIRSensor();

  // Auto LED logic for room occupancy
  static bool prevRoomOccupied = false;
  bool roomOccupied = roomDist < ROOM_THRESHOLD;

  if (roomOccupied && !prevRoomOccupied) {
    // Room became occupied — turn on lights
    digitalWrite(LED_RED, HIGH);
    digitalWrite(LED_GREEN, HIGH);
    ledRedOn = true;
    ledGreenOn = true;
  }
  if (!roomOccupied && prevRoomOccupied) {
    // Room became empty — turn off lights
    digitalWrite(LED_RED, LOW);
    digitalWrite(LED_GREEN, LOW);
    ledRedOn = false;
    ledGreenOn = false;
  }
  prevRoomOccupied = roomOccupied;

  // IR-triggered yellow LED
  if (irMotion) {
    digitalWrite(LED_YELLOW, HIGH);
    ledYellowOn = true;
  } else {
    digitalWrite(LED_YELLOW, LOW);
    ledYellowOn = false;
  }

  // Update LCD top line
  lcdLine0 = "Door: ";
  if (doorDist < DOOR_THRESHOLD) {
    lcdLine0 += "Person!";
  } else {
    lcdLine0 += "Clear ";
  }

  // Send JSON over serial
  Serial.print("{");
  Serial.print("\"door_dist\":");
  Serial.print(doorDist, 1);
  Serial.print(",\"room_dist\":");
  Serial.print(roomDist, 1);
  Serial.print(",\"ir_motion\":");
  Serial.print(irMotion);
  Serial.print(",\"door_locked\":");
  Serial.print(doorLocked ? "true" : "false");
  Serial.print(",\"led_red\":");
  Serial.print(ledRedOn ? 1 : 0);
  Serial.print(",\"led_green\":");
  Serial.print(ledGreenOn ? 1 : 0);
  Serial.print(",\"led_yellow\":");
  Serial.print(ledYellowOn ? 1 : 0);
  Serial.println("}");
}

void handleSerialCommands() {
  if (Serial.available() > 0) {
    String cmd = Serial.readStringUntil('\n');
    cmd.trim();

    if (cmd == "LOCK") {
      doorServo.write(SERVO_LOCKED);
      doorLocked = true;
      digitalWrite(LED_YELLOW, HIGH);
      delay(300);
      digitalWrite(LED_YELLOW, LOW);
      lcdLine1 = "Door: LOCKED";
    }
    else if (cmd == "UNLOCK") {
      doorServo.write(SERVO_UNLOCKED);
      doorLocked = false;
      digitalWrite(LED_YELLOW, HIGH);
      delay(300);
      digitalWrite(LED_YELLOW, LOW);
      lcdLine1 = "Door: UNLOCKED";
    }
    else if (cmd == "LED_RED") {
      digitalWrite(LED_RED, HIGH);
      ledRedOn = true;
    }
    else if (cmd == "LED_GRN") {
      digitalWrite(LED_GREEN, HIGH);
      ledGreenOn = true;
    }
    else if (cmd == "LED_YEL") {
      digitalWrite(LED_YELLOW, HIGH);
      ledYellowOn = true;
    }
    else if (cmd == "LED_OFF") {
      digitalWrite(LED_RED, LOW);
      digitalWrite(LED_GREEN, LOW);
      digitalWrite(LED_YELLOW, LOW);
      ledRedOn = false;
      ledGreenOn = false;
      ledYellowOn = false;
    }
    else if (cmd.startsWith("LCD:")) {
      String msg = cmd.substring(4);
      lcdLine1 = msg;
    }
  }
}

void handleLCDScroll() {
  unsigned long now = millis();

  // Refresh LCD display every 500ms
  if (now - lcdScrollTimer < 500) return;
  lcdScrollTimer = now;

  lcd.setCursor(0, 0);
  lcd.print("                "); // Clear line
  lcd.setCursor(0, 0);

  // Scroll long messages on first line
  String line0 = lcdLine0;
  if (line0.length() > LCD_COLS) {
    int start = (lcdScrollIndex / 3) % (line0.length() - LCD_COLS + 1);
    lcd.print(line0.substring(start, start + LCD_COLS));
  } else {
    lcd.print(line0);
  }

  lcd.setCursor(0, 1);
  lcd.print("                "); // Clear line
  lcd.setCursor(0, 1);
  lcd.print(lcdLine1.substring(0, LCD_COLS));

  lcdScrollIndex++;
}
