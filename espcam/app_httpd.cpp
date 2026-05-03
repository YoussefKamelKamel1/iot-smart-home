/**
 * app_httpd.cpp — minimal camera web server for ESP32-CAM
 *
 * Provides:
 *   GET  /          — simple HTML page with stream + snapshot links
 *   GET  /capture   — single JPEG snapshot
 *   GET  /stream    — MJPEG live stream
 *
 * The camera is initialised with PIXFORMAT_RGB565 (fits ESP32 DRAM).
 * Frames are converted to JPEG on-the-fly via fmt2jpg().
 *
 * Called from stream.ino:  startCameraServer();
 */

#include <WebServer.h>
#include <WiFi.h>

#include "esp_camera.h"
#include "img_converters.h"

#define LED_GPIO_NUM 4

static WebServer server(80);
static const char *BOUNDARY = "123456789000000000000987654321";

// ───────────────────────────────────────────────
//  LED flash (PWM)
// ───────────────────────────────────────────────
void setupLedFlash() {
  pinMode(LED_GPIO_NUM, OUTPUT);
  digitalWrite(LED_GPIO_NUM, LOW);
  ledcSetup(0, 5000, 8);
  ledcAttachPin(LED_GPIO_NUM, 0);
}

// ───────────────────────────────────────────────
//  Route: /
// ───────────────────────────────────────────────
static void handleRoot() {
  server.send(200, "text/html",
    "<!DOCTYPE html><html><head>"
    "<meta charset='UTF-8'><meta name='viewport' content='width=device-width,initial-scale=1'>"
    "<title>ESP32-CAM</title>"
    "<style>body{font-family:sans-serif;background:#111;color:#eee;text-align:center;margin:20px}"
    "h2{color:#4da6ff}a{display:block;margin:12px;color:#4da6ff}</style></head><body>"
    "<h2>ESP32-CAM — Smart Home</h2>"
    "<a href='/stream'>Live Stream</a>"
    "<a href='/capture'>Snapshot</a>"
    "</body></html>"
  );
}

// ───────────────────────────────────────────────
//  Route: /capture — single JPEG snapshot
// ───────────────────────────────────────────────
static void handleCapture() {
  camera_fb_t *fb = esp_camera_fb_get();
  if (!fb) {
    server.send(500, "text/plain", "Camera capture failed");
    return;
  }

  uint8_t *jpg_buf = NULL;
  size_t   jpg_len = 0;

  bool ok = fmt2jpg(fb->buf, fb->len, fb->width, fb->height,
                    fb->format, 80, &jpg_buf, &jpg_len);
  esp_camera_fb_return(fb);

  if (!ok || !jpg_buf) {
    server.send(500, "text/plain", "JPEG conversion failed");
    return;
  }

  server.sendHeader("Content-Type", "image/jpeg");
  server.sendHeader("Content-Disposition", "inline; filename=capture.jpg");
  server.send(200, "image/jpeg", (const char *)jpg_buf);
  free(jpg_buf);
}

// ───────────────────────────────────────────────
//  Route: /stream — MJPEG live feed
// ───────────────────────────────────────────────
static void handleStream() {
  WiFiClient client = server.client();

  String head =
    "--" + String(BOUNDARY) + "\r\n"
    "Content-Type: image/jpeg\r\n\r\n";
  String tail = "\r\n";

  server.sendHeader("Content-Type",
    "multipart/x-mixed-replace; boundary=" + String(BOUNDARY));
  server.sendHeader("Access-Control-Allow-Origin", "*");
  server.send(200,
    "multipart/x-mixed-replace; boundary=" + String(BOUNDARY), "");

  while (client.connected()) {
    camera_fb_t *fb = esp_camera_fb_get();
    if (!fb) {
      delay(50);
      continue;
    }

    uint8_t *jpg_buf = NULL;
    size_t   jpg_len = 0;

    bool ok = fmt2jpg(fb->buf, fb->len, fb->width, fb->height,
                      fb->format, 80, &jpg_buf, &jpg_len);
    esp_camera_fb_return(fb);

    if (ok && jpg_buf) {
      client.write((const char *)head.c_str(), head.length());
      client.write(jpg_buf, jpg_len);
      client.write((const char *)tail.c_str(), tail.length());
      free(jpg_buf);
    }

    delay(40);
    server.handleClient();
  }
}

// ───────────────────────────────────────────────
//  startCameraServer — called from stream.ino
// ───────────────────────────────────────────────
void startCameraServer() {
  server.on("/", handleRoot);
  server.on("/capture", HTTP_GET, handleCapture);
  server.on("/stream",  HTTP_GET, handleStream);
  server.begin();

  Serial.println("[CameraServer] HTTP server started on port 80");
  Serial.print("[CameraServer] Stream:  http://");
  Serial.print(WiFi.localIP());
  Serial.println("/stream");
  Serial.print("[CameraServer] Capture: http://");
  Serial.print(WiFi.localIP());
  Serial.println("/capture");
}
