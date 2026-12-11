// AirSent - camera node (AI-Thinker ESP32-CAM, OV2640)
// Takes a photo when the main ESP32 asks over UART and uploads it over Wi-Fi/MQTT.
#include <WiFi.h>
#include <PubSubClient.h>
#include "esp_camera.h"
#include "secrets.h"

// ---------------- UART to main ESP32 ----------------
const int PIN_LINK_RX = 14;  // <- main GPIO17
const int PIN_LINK_TX = 13;  // -> main GPIO16
const int PIN_FLASH = 4;     // on-board flash LED, kept off

// ---------------- AI-Thinker camera pins ----------------
#define PWDN_GPIO_NUM 32
#define RESET_GPIO_NUM -1
#define XCLK_GPIO_NUM 0
#define SIOD_GPIO_NUM 26
#define SIOC_GPIO_NUM 27
#define Y9_GPIO_NUM 35
#define Y8_GPIO_NUM 34
#define Y7_GPIO_NUM 39
#define Y6_GPIO_NUM 36
#define Y5_GPIO_NUM 21
#define Y4_GPIO_NUM 19
#define Y3_GPIO_NUM 18
#define Y2_GPIO_NUM 5
#define VSYNC_GPIO_NUM 25
#define HREF_GPIO_NUM 23
#define PCLK_GPIO_NUM 22

const unsigned long CAMERA_RETRY_MS = 10000;
const unsigned long WIFI_RETRY_MS = 15000;
const unsigned long MQTT_RETRY_MS = 5000;
const unsigned long STATUS_MS = 10000;

const char *T_CAM_STATUS = TOPIC_PREFIX "/cam/status";

WiFiClient net;
PubSubClient mqtt(net);

bool cameraOk = false;
uint8_t captureFailures = 0;
unsigned long lastCameraTry = 0;
unsigned long lastWifiTry = 0;
unsigned long lastMqttTry = 0;
unsigned long lastStatus = 0;

char linkLine[48];
uint8_t linkLineLen = 0;

bool startCamera() {
  camera_config_t config = {};
  config.ledc_channel = LEDC_CHANNEL_0;
  config.ledc_timer = LEDC_TIMER_0;
  config.pin_d0 = Y2_GPIO_NUM;
  config.pin_d1 = Y3_GPIO_NUM;
  config.pin_d2 = Y4_GPIO_NUM;
  config.pin_d3 = Y5_GPIO_NUM;
  config.pin_d4 = Y6_GPIO_NUM;
  config.pin_d5 = Y7_GPIO_NUM;
  config.pin_d6 = Y8_GPIO_NUM;
  config.pin_d7 = Y9_GPIO_NUM;
  config.pin_xclk = XCLK_GPIO_NUM;
  config.pin_pclk = PCLK_GPIO_NUM;
  config.pin_vsync = VSYNC_GPIO_NUM;
  config.pin_href = HREF_GPIO_NUM;
  config.pin_sccb_sda = SIOD_GPIO_NUM;
  config.pin_sccb_scl = SIOC_GPIO_NUM;
  config.pin_pwdn = PWDN_GPIO_NUM;
  config.pin_reset = RESET_GPIO_NUM;
  config.xclk_freq_hz = 20000000;
  config.pixel_format = PIXFORMAT_JPEG;

  if (psramFound()) {
    config.frame_size = FRAMESIZE_VGA;
    config.jpeg_quality = 12;
    config.fb_count = 2;
    config.fb_location = CAMERA_FB_IN_PSRAM;
    config.grab_mode = CAMERA_GRAB_LATEST;
  } else {
    config.frame_size = FRAMESIZE_QVGA;
    config.jpeg_quality = 15;
    config.fb_count = 1;
    config.fb_location = CAMERA_FB_IN_DRAM;
    config.grab_mode = CAMERA_GRAB_WHEN_EMPTY;
  }

  esp_err_t err = esp_camera_init(&config);
  if (err != ESP_OK) {
    Serial.printf("Camera init failed: 0x%x\n", err);
    return false;
  }
  Serial.println("Camera: OK");
  return true;
}

void publishStatus() {
  if (!mqtt.connected()) return;
  char json[96];
  snprintf(json, sizeof(json), "{\"online\":true,\"kamera\":%s,\"ip\":\"%s\"}",
           cameraOk ? "true" : "false", WiFi.localIP().toString().c_str());
  mqtt.publish(T_CAM_STATUS, json, true);
  lastStatus = millis();
}

// Returns nullptr on success, otherwise a short reason
const char *captureAndSend(unsigned long id) {
  if (!cameraOk) return "no_camera";
  if (!mqtt.connected()) return "no_network";

  camera_fb_t *fb = esp_camera_fb_get();  // first frame can be old: throw it away
  if (fb) esp_camera_fb_return(fb);
  fb = esp_camera_fb_get();
  if (!fb) {
    if (++captureFailures >= 3) {
      esp_camera_deinit();
      cameraOk = false;
      captureFailures = 0;
      publishStatus();
    }
    return "capture_failed";
  }
  captureFailures = 0;

  char topic[128];
  snprintf(topic, sizeof(topic), "%s/cam/foto/%lu", TOPIC_PREFIX, id);
  bool ok = mqtt.beginPublish(topic, fb->len, false);
  size_t sent = 0;
  while (ok && sent < fb->len) {
    size_t chunk = min((size_t)1024, fb->len - sent);
    size_t written = mqtt.write(fb->buf + sent, chunk);
    if (written == 0) ok = false;
    sent += written;
  }
  if (ok) ok = mqtt.endPublish();
  Serial.printf("Photo %lu: %u bytes, %s\n", id, (unsigned)fb->len, ok ? "sent" : "FAILED");
  esp_camera_fb_return(fb);
  if (!ok) {
    mqtt.disconnect();  // a half-sent packet corrupts the stream: reconnect
    return "upload_failed";
  }
  return nullptr;
}

void handleLine(const char *line) {
  unsigned long id = 0;
  if (strcmp(line, "PING") == 0) {
    Serial2.printf("PONG %d %d\n", cameraOk ? 1 : 0, mqtt.connected() ? 1 : 0);
  } else if (sscanf(line, "CAPTURE %lu", &id) == 1) {
    const char *error = captureAndSend(id);
    if (error) Serial2.printf("ERR %lu %s\n", id, error);
    else Serial2.printf("OK %lu\n", id);
  }
}

void serviceLink() {
  while (Serial2.available()) {
    char c = Serial2.read();
    if (c == '\n') {
      linkLine[linkLineLen] = '\0';
      handleLine(linkLine);
      linkLineLen = 0;
    } else if (c != '\r') {
      if (linkLineLen < sizeof(linkLine) - 1) linkLine[linkLineLen++] = c;
      else linkLineLen = 0;
    }
  }
}

void serviceNetwork() {
  if (WiFi.status() != WL_CONNECTED) {
    if (millis() - lastWifiTry >= WIFI_RETRY_MS) {
      lastWifiTry = millis();
      WiFi.disconnect();
      WiFi.begin(WIFI_SSID, WIFI_PASSWORD);
    }
    return;
  }
  if (!mqtt.connected()) {
    if (millis() - lastMqttTry < MQTT_RETRY_MS) return;
    lastMqttTry = millis();
    char clientId[32];
    snprintf(clientId, sizeof(clientId), "airsent-cam-%08lx", (unsigned long)(uint32_t)ESP.getEfuseMac());
    if (!mqtt.connect(clientId, T_CAM_STATUS, 1, true, "{\"online\":false}")) {
      Serial.printf("MQTT failed, state=%d\n", mqtt.state());
      return;
    }
    Serial.println("MQTT: OK");
    publishStatus();
  }
  mqtt.loop();
  if (millis() - lastStatus >= STATUS_MS) publishStatus();
}

void setup() {
  pinMode(PIN_FLASH, OUTPUT);
  digitalWrite(PIN_FLASH, LOW);
  Serial.begin(115200);
  Serial2.begin(115200, SERIAL_8N1, PIN_LINK_RX, PIN_LINK_TX);

  cameraOk = startCamera();
  lastCameraTry = millis();

  WiFi.mode(WIFI_STA);
  WiFi.setSleep(false);
  WiFi.setAutoReconnect(true);
  WiFi.begin(WIFI_SSID, WIFI_PASSWORD);
  lastWifiTry = millis();

  mqtt.setServer(MQTT_HOST, MQTT_PORT);
  mqtt.setSocketTimeout(5);
}

void loop() {
  if (!cameraOk && millis() - lastCameraTry >= CAMERA_RETRY_MS) {
    lastCameraTry = millis();
    esp_camera_deinit();
    cameraOk = startCamera();
    publishStatus();
  }
  serviceNetwork();
  serviceLink();
  delay(10);
}
