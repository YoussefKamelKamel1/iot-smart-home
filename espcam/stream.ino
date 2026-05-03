/**
 * Smart Home Command Center - ESP32-CAM Firmware
 * ================================================
 *
 * Connects to WiFi and hosts:
 *   - MJPEG stream:  http://<ip>/stream
 *   - JPEG snapshot: http://<ip>/capture
 *
 * Upload via FTDI programmer:
 *   1. Connect FTDI: 5V→5V, GND→GND, TX→U0R, RX→U0T
 *   2. Short GPIO0 to GND (flash mode)
 *   3. Press RST or power-cycle
 *   4. Arduino IDE: Board = "AI Thinker ESP32-CAM"
 *   5. Upload, then REMOVE GPIO0-GND jumper and press RST
 */

#include <Arduino.h>
#include "esp_camera.h"
#include <WiFi.h>
#include <WebServer.h>

#include "board_config.h"

// ---- WiFi Credentials ----
const char* ssid     = "YOUR_WIFI_SSID";
const char* password = "YOUR_WIFI_PASSWORD";

// ---- Web Server on port 80 ----
WebServer server(80);

// ---- LED Flash Pin ----
#define LED_GPIO_NUM 4

// ───────────────────────────────────────────────
//  Flash LED helper (night illumination)
// ───────────────────────────────────────────────
void setupLedFlash() {
  pinMode(LED_GPIO_NUM, OUTPUT);
  digitalWrite(LED_GPIO_NUM, LOW);
  ledcAttach(LED_GPIO_NUM, 5000, 8);   // 5 kHz, 8-bit resolution
}

// ───────────────────────────────────────────────
//  Setup
// ───────────────────────────────────────────────
void setup() {
  Serial.begin(115200);
  Serial.setDebugOutput(true);
  Serial.println("\n[ESP32-CAM] Starting...");

  // ---- Camera Init ----
  camera_config_t config;
  config.ledc_channel = LEDC_CHANNEL_0;
  config.ledc_timer   = LEDC_TIMER_0;
  config.pin_d0       = Y2_GPIO_NUM;
  config.pin_d1       = Y3_GPIO_NUM;
  config.pin_d2       = Y4_GPIO_NUM;
  config.pin_d3       = Y5_GPIO_NUM;
  config.pin_d4       = Y6_GPIO_NUM;
  config.pin_d5       = Y7_GPIO_NUM;
  config.pin_d6       = Y8_GPIO_NUM;
  config.pin_d7       = Y9_GPIO_NUM;
  config.pin_xclk     = XCLK_GPIO_NUM;
  config.pin_pclk     = PCLK_GPIO_NUM;
  config.pin_vsync    = VSYNC_GPIO_NUM;
  config.pin_href     = HREF_GPIO_NUM;
  config.pin_sccb_sda = SIOD_GPIO_NUM;
  config.pin_sccb_scl = SIOC_GPIO_NUM;
  config.pin_pwdn     = PWDN_GPIO_NUM;
  config.pin_reset    = RESET_GPIO_NUM;

  config.xclk_freq_hz = 20000000;
  config.pixel_format = PIXFORMAT_JPEG;
  config.frame_size   = FRAMESIZE_QVGA;   // 320x240 — reliable, fits PSRAM
  config.jpeg_quality = 12;
  config.fb_count     = 1;

  // DRAM-safe fallback: if no PSRAM, use small RGB565 frames
  if (!psramFound()) {
    config.pixel_format = PIXFORMAT_RGB565;
    config.frame_size   = FRAMESIZE_QQVGA;  // 160x120
    config.fb_location  = CAMERA_FB_IN_DRAM;
    config.grab_mode    = CAMERA_GRAB_WHEN_EMPTY;
  }

  esp_err_t err = esp_camera_init(&config);
  if (err != ESP_OK) {
    Serial.printf("[ESP32-CAM] Camera init failed: 0x%x\n", err);
    return;
  }
  Serial.println("[ESP32-CAM] Camera initialized");

  // Adjust brightness after init
  sensor_t* s = esp_camera_sensor_get();
  if (s) {
    s->set_brightness(s, 1);
  }

  // Configure LED flash
  setupLedFlash();

  // ---- WiFi Connect ----
  WiFi.begin(ssid, password);
  WiFi.setSleep(false);

  Serial.print("[ESP32-CAM] Connecting to WiFi");
  int attempts = 0;
  while (WiFi.status() != WL_CONNECTED && attempts < 40) {
    delay(500);
    Serial.print(".");
    attempts++;
  }

  if (WiFi.status() == WL_CONNECTED) {
    Serial.println("\n[ESP32-CAM] WiFi connected");
    Serial.print("[ESP32-CAM] IP: ");
    Serial.println(WiFi.localIP());
  } else {
    Serial.println("\n[ESP32-CAM] WiFi FAILED — check SSID / password");
    return;
  }

  // ---- Web Server Routes ----
  server.on("/", handleRoot);
  server.on("/capture", HTTP_GET, handleCapture);
  server.on("/stream",  HTTP_GET, handleStream);
  server.begin();

  Serial.println("[ESP32-CAM] Ready — http://" + WiFi.localIP().toString() + "/");
}

// ───────────────────────────────────────────────
//  Main Loop
// ───────────────────────────────────────────────
void loop() {
  server.handleClient();
  delay(1);
}

// ───────────────────────────────────────────────
//  Route: Root page
// ───────────────────────────────────────────────
void handleRoot() {
  String html = R"rawliteral(
<!DOCTYPE html>
<html>
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width,initial-scale=1">
  <title>ESP32-CAM</title>
  <style>
    body { font-family: sans-serif; background: #0f1117; color: #e0e0e0;
           text-align: center; margin: 0; padding: 20px; }
    h2 { color: #4da6ff; }
    a { color: #4da6ff; display: block; margin: 16px 0; }
    img { max-width: 100%; border: 2px solid #2a2d37; border-radius: 8px; }
  </style>
</head>
<body>
  <h2>ESP32-CAM — Smart Home</h2>
  <img id="stream" src="">
  <a href="/stream" target="_blank">Open Stream</a>
  <a href="/capture" download="snapshot.jpg">Download Snapshot</a>
  <script>
    document.getElementById('stream').src = '/capture?' + Date.now();
  </script>
</body>
</html>
  )rawliteral";
  server.send(200, "text/html", html);
}

// ───────────────────────────────────────────────
//  Route: JPEG Snapshot
// ───────────────────────────────────────────────
void handleCapture() {
  camera_fb_t* fb = esp_camera_fb_get();
  if (!fb) {
    server.send(500, "text/plain", "Camera capture failed");
    return;
  }

  // If the frame is already JPEG, send as-is
  if (fb->format == PIXFORMAT_JPEG) {
    server.sendHeader("Content-Type", "image/jpeg");
    server.sendHeader("Content-Length", String(fb->len));
    server.sendHeader("Content-Disposition", "inline; filename=capture.jpg");
    server.send(200, "image/jpeg", "");

    WiFiClient client = server.client();
    client.write(fb->buf, fb->len);
  } else {
    // Convert RGB565 / other formats → JPEG
    uint8_t* jpg_buf = NULL;
    size_t   jpg_len = 0;

    bool ok = fmt2jpg(fb->buf, fb->len, fb->width, fb->height,
                      fb->format, 80, &jpg_buf, &jpg_len);
    if (ok && jpg_buf) {
      server.sendHeader("Content-Type", "image/jpeg");
      server.sendHeader("Content-Length", String(jpg_len));
      server.sendHeader("Content-Disposition", "inline; filename=capture.jpg");
      server.send(200, "image/jpeg", "");

      WiFiClient client = server.client();
      client.write(jpg_buf, jpg_len);
      free(jpg_buf);
    } else {
      server.send(500, "text/plain", "JPEG conversion failed");
    }
  }

  esp_camera_fb_return(fb);
}

// ───────────────────────────────────────────────
//  Route: MJPEG Stream
// ───────────────────────────────────────────────
void handleStream() {
  WiFiClient client = server.client();

  server.sendHeader("Content-Type",
                    "multipart/x-mixed-replace; boundary=frame");
  server.sendHeader("Access-Control-Allow-Origin", "*");
  server.send(200, "multipart/x-mixed-replace; boundary=frame", "");

  const char* boundary = "--frame\r\nContent-Type: image/jpeg\r\n\r\n";

  while (client.connected()) {
    camera_fb_t* fb = esp_camera_fb_get();
    if (!fb) {
      delay(50);
      continue;
    }

    client.write(boundary, strlen(boundary));

    if (fb->format == PIXFORMAT_JPEG) {
      client.write(fb->buf, fb->len);
    } else {
      uint8_t* jpg_buf = NULL;
      size_t   jpg_len = 0;
      bool ok = fmt2jpg(fb->buf, fb->len, fb->width, fb->height,
                        fb->format, 80, &jpg_buf, &jpg_len);
      if (ok && jpg_buf) {
        client.write(jpg_buf, jpg_len);
        free(jpg_buf);
      }
    }

    client.write("\r\n", 2);
    esp_camera_fb_return(fb);

    delay(40);  // ~25 FPS target
    server.handleClient();
  }
}
