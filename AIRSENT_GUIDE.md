# AirSent hardware integration

Repository inspected: `ihsanmaulana605-svg/airsent`, commit `ab70a90` (10 Dec 2026).
Status: **not compiled with the Arduino toolchain, not run on hardware, dashboard page not rendered in a real Streamlit.** See "What was verified" at the end.

## PART 1 - Repository analysis

| Item | What exists |
|---|---|
| App | Python + Streamlit (`app.py`), Plotly, Pandas. UI text in Indonesian |
| Backend | None separate. A paho-mqtt client thread inside Streamlit (`mqtt_client.py`) |
| Database | **None.** History is kept in memory (`DataStore`, max 1000 rows) and lost on restart |
| HTTP API | **None** |
| Transport | MQTT, `broker.hivemq.com:1883` (public, no password, no encryption) |
| Existing topics | `sentinel/liminal-ammar321/data` and `/status` |
| Existing payload | `{"asap":0-100,"status":"AMAN|WASPADA|BAHAYA","suhu","lembab","relay","adc"}` |
| Real-time | Streamlit fragments refresh every 1 s |
| Device firmware | Not in the repo. The app text describes a Wokwi simulation (potentiometer as smoke sensor + DHT22) |

**Main mismatch:** the dashboard monitors smoke, temperature and humidity. Your component list has no smoke sensor, and `asap` is mandatory in the existing payload. Sending PIR data on that topic would mean inventing smoke values. So the hardware uses **its own topics and its own page ("AirSent")**. The existing pages are unchanged, and they (including the status chips in the top bar) will keep waiting for the air-quality device.

**Changes:** new `airsent.py`, `halaman_airsent.py`, `firmware/`, `.gitignore`; small edits to `config.py`, `mqtt_client.py`, `app.py`. No new Python dependencies.

**Existing issues noticed (not changed):** `config.toml` is in the repo root, but Streamlit reads `.streamlit/config.toml`, so your theme colour is not applied. The app mentions a README that does not exist.

## PART 2 - Wiring validation

### Problems found in your photos

| # | Finding | Confidence | Action |
|---|---|---|---|
| 1 | Resistor bands read brown-black-red-gold = **1 kΩ, not 220 Ω** | High (check with a meter) | Use 220 Ω (red-red-brown). 1 kΩ is safe but the LED is dim |
| 2 | Resistor legs appear to sit **one column away** from the two jumpers, which would leave the LED circuit open | Medium | Each leg must share a column with its jumper |
| 3 | **ESP32-CAM power is missing** from your wiring table | Certain (table) | 5V → CAM `5V`, GND → CAM `GND` |
| 4 | The relay beside the **IN1** circuitry appears to be the one wired to the **buzzer** (CH1/CH2 swapped) | Medium | Run "Tes relay": the LED must fire first. If the buzzer does, swap `PIN_LED_RELAY` and `PIN_BUZZER_RELAY` |
| 5 | Relay terminals: your load wires appear to be on the middle (COM) screw and 5V on an outer screw, the reverse of your table | Medium | Electrically fine **only if the outer screw is NO**. Power off, meter on continuity: COM to that screw must NOT beep |
| 6 | A **DHT11 module** is connected but not in your list, with its middle pin empty (often VCC) | Certain it is there and one pin is empty | Not used by this firmware. Tell me if you want it |
| 7 | Breadboard power rails are **split in the middle** | Certain | Your power wires are all on the right half. Anything added on the left half gets no power without a bridge |

The photos cannot show: which rail is 5V and which 3.3V, where most jumpers end, LED polarity, or whether the buzzer is active or passive.

### Corrected wiring table

| From | To |
|---|---|
| OLED VCC / GND | 3.3V rail / GND |
| OLED SDA / SCL | GPIO21 / GPIO22 |
| PIR VCC / OUT / GND | 5V rail / GPIO27 / GND |
| Relay VCC / GND | 5V rail / GND |
| Relay IN1 / IN2 | GPIO26 / GPIO25 |
| Relay CH1 COM / NO | 5V rail / 220 Ω → LED long leg (+) |
| LED short leg (-) | GND |
| Relay CH2 COM / NO | 5V rail / buzzer (+) |
| Buzzer (-) | GND |
| ESP32-CAM GPIO14 (RX) | Main GPIO17 (TX) |
| ESP32-CAM GPIO13 (TX) | Main GPIO16 (RX) |
| **ESP32-CAM 5V** | **5V rail** |
| ESP32-CAM GND, main ESP32 GND, supply GND | One common GND |

### Compatibility checks

| Check | Result |
|---|---|
| GPIO conflicts | None. 21, 22, 25, 26, 27, 16, 17 are distinct and none is a boot strapping pin. (16/17 are unavailable on WROVER modules only) |
| PIR output | 3.3V logic, safe for ESP32. Needs at least 4.5V supply |
| Relay with 3.3V signals | **Unverified until tested.** These optocoupler boards are usually active-LOW and usually release at 3.3V HIGH with VCC = 5V, but not all do |
| If a relay never switches off | Remove the JD-VCC jumper; relay `VCC` → 3.3V, `JD-VCC` → 5V. If it then fails to switch on, use a 3.3V-compatible relay module |
| Buzzer | Must be an **active** buzzer. Test: 3.3V directly on it gives a continuous tone. A passive one only clicks on a relay |
| UART | Crossed correctly, both sides 3.3V |
| CAM GPIO13/14 | SD card pins. Free as long as you do not use an SD card |
| Power | Use a **5V, 2A** supply. A PC USB port can cause brownout resets with Wi-Fi, camera and relays together |

**Additional parts:** 220 Ω resistor, 5V 2A supply, USB-to-serial adapter or ESP32-CAM-MB board, 470-1000 µF capacitor across CAM 5V/GND (recommended).

Do not feed external 5V into the DevKit `VIN` while its USB cable is also plugged in, unless you know your board has a protection diode.

PIR settings: jumper on **H** (retrigger), time knob at minimum.

## PART 3 - System architecture

```
PIR ──GPIO27──> Main ESP32 ──> relays (LED, buzzer), OLED
                  │   │
                  │   └──Wi-Fi──> MQTT broker ──> Streamlit (memory) ──> AirSent page
                  │UART                 ^  │
                  v                     │  └── commands ──> Main ESP32
               ESP32-CAM ──Wi-Fi (JPEG)─┘
```

The camera uploads photos itself over Wi-Fi. UART carries only short commands:

| Direction | Message |
|---|---|
| Main → CAM | `PING`, `CAPTURE <id>` |
| CAM → Main | `PONG <camera_ok> <mqtt_ok>`, `OK <id>`, `ERR <id> <reason>` |

| MQTT topic (after your prefix) | Content |
|---|---|
| `/status` | `online` / `offline` (retained, Last Will) |
| `/state` | motion, relays, alarm mode, UART link, IP, RSSI; on change and every 5 s |
| `/event` | `gerak_mulai`, `gerak_selesai`, `foto_gagal` with id and age |
| `/cmd` | `ARM`, `DISARM`, `CAPTURE`, `TEST` |
| `/cam/status` | camera online and healthy (retained, Last Will) |
| `/cam/foto/<id>` | raw JPEG, VGA |

**Behaviour:** PIR ignored for 60 s at boot. On motion (alarm armed): LED on while motion lasts, buzzer 3 s, one photo (at most one automatic photo per 10 s). Alarm is armed after every reboot. Up to 16 events are held while offline.

**Limits you should know**
- **Privacy:** the broker is public and unencrypted. Anyone who learns your prefix can see photos and send commands. Use a long random prefix and do not photograph people without consent. For real security use a private broker with password and TLS (not implemented here).
- If your Streamlit app has a public URL, anyone with the link sees the photos.
- History and the last 12 photos are in memory only. Download the event CSV to keep it.
- While the broker is unreachable, the main loop can pause for a few seconds during each reconnect attempt, so a beep may run long.

## PART 4 - Complete source code

The same files are in the zip, in these folders.

### `firmware/airsent_main/airsent_main.ino`
Main ESP32 firmware.

```cpp
// AirSent - main controller (ESP32 DevKit, 30/38 pin, WROOM-32)
// PIR -> relays (LED + buzzer) + OLED + MQTT + UART link to ESP32-CAM
#include <WiFi.h>
#include <PubSubClient.h>
#include <Wire.h>
#include <Adafruit_GFX.h>
#include <Adafruit_SSD1306.h>
#include "secrets.h"

// ---------------- Pins ----------------
const uint8_t PIN_SDA = 21;
const uint8_t PIN_SCL = 22;
const uint8_t PIN_PIR = 27;
const uint8_t PIN_LED_RELAY = 26;     // relay IN1. Swap with the next line if TEST fires the buzzer first
const uint8_t PIN_BUZZER_RELAY = 25;  // relay IN2
const uint8_t PIN_CAM_RX = 16;        // <- ESP32-CAM GPIO13 (TX)
const uint8_t PIN_CAM_TX = 17;        // -> ESP32-CAM GPIO14 (RX)

// ---------------- Behaviour ----------------
const bool RELAY_ACTIVE_LOW = true;   // set false if relays are ON while idle
const unsigned long PIR_WARMUP_MS = 60000;
const unsigned long PIR_DEBOUNCE_MS = 100;
const unsigned long BUZZER_MS = 3000;           // beep length per new motion
const unsigned long CAPTURE_COOLDOWN_MS = 10000;
const unsigned long CAPTURE_TIMEOUT_MS = 20000;
const unsigned long PING_MS = 3000;
const unsigned long CAM_LINK_TIMEOUT_MS = 12000;
const unsigned long STATE_MS = 5000;
const unsigned long WIFI_RETRY_MS = 15000;
const unsigned long MQTT_RETRY_MS = 5000;

// ---------------- Topics ----------------
const char *T_STATUS = TOPIC_PREFIX "/status";
const char *T_STATE = TOPIC_PREFIX "/state";
const char *T_EVENT = TOPIC_PREFIX "/event";
const char *T_CMD = TOPIC_PREFIX "/cmd";

WiFiClient net;
PubSubClient mqtt(net);
Adafruit_SSD1306 oled(128, 64, &Wire, -1);
bool oledOk = false;

bool armed = true;
bool pirReady = false;
bool motion = false;
bool ledOn = false;
bool buzzerOn = false;
bool stateDirty = true;
unsigned long pirChangeSince = 0;
unsigned long motionStart = 0;
unsigned long testStart = 0;
bool testing = false;

bool camSeen = false;
bool camSensorOk = false;
unsigned long lastPong = 0;
unsigned long lastPing = 0;
bool camLinkShown = false;

uint32_t bootTag = 0;
uint16_t eventCounter = 0;
uint32_t pendingCapture = 0;
unsigned long pendingSince = 0;
unsigned long lastAutoCapture = 0;
bool hasAutoCaptured = false;

unsigned long lastWifiTry = 0;
unsigned long lastMqttTry = 0;
unsigned long lastState = 0;
unsigned long lastOled = 0;

// Events wait here while Wi-Fi/MQTT is down (oldest dropped when full)
struct Event {
  const char *type;
  uint32_t id;
  unsigned long at;
};
const uint8_t QUEUE_SIZE = 16;
Event queue[QUEUE_SIZE];
uint8_t queueHead = 0;
uint8_t queueCount = 0;

char camLine[64];
uint8_t camLineLen = 0;

uint32_t newId() {
  eventCounter = (eventCounter + 1) % 10000;
  return bootTag * 10000UL + eventCounter;
}

void pushEvent(const char *type, uint32_t id) {
  if (queueCount == QUEUE_SIZE) {
    queueHead = (queueHead + 1) % QUEUE_SIZE;
    queueCount--;
  }
  queue[(queueHead + queueCount) % QUEUE_SIZE] = {type, id, millis()};
  queueCount++;
}

void flushEvents() {
  while (queueCount > 0 && mqtt.connected()) {
    const Event &e = queue[queueHead];
    char json[96];
    snprintf(json, sizeof(json), "{\"jenis\":\"%s\",\"id\":%lu,\"usia_ms\":%lu}",
             e.type, (unsigned long)e.id, millis() - e.at);
    if (!mqtt.publish(T_EVENT, json)) return;
    queueHead = (queueHead + 1) % QUEUE_SIZE;
    queueCount--;
  }
}

void writeRelay(uint8_t pin, bool on) {
  digitalWrite(pin, (on != RELAY_ACTIVE_LOW) ? HIGH : LOW);
}

bool camLinked() {
  return camSeen && millis() - lastPong < CAM_LINK_TIMEOUT_MS;
}

void requestCapture(uint32_t id) {
  if (!camLinked() || pendingCapture != 0) {
    pushEvent("foto_gagal", id);
    return;
  }
  pendingCapture = id;
  pendingSince = millis();
  Serial2.printf("CAPTURE %lu\n", (unsigned long)id);
}

void handleCamLine(const char *line) {
  int cameraOk = 0, netOk = 0;
  unsigned long id = 0;
  if (sscanf(line, "PONG %d %d", &cameraOk, &netOk) == 2) {
    if (!camSeen || camSensorOk != (cameraOk == 1)) stateDirty = true;
    camSeen = true;
    camSensorOk = cameraOk == 1;
    lastPong = millis();
  } else if (sscanf(line, "OK %lu", &id) == 1) {
    if (id == pendingCapture) pendingCapture = 0;
    lastPong = millis();
  } else if (sscanf(line, "ERR %lu", &id) == 1) {
    Serial.printf("Camera error: %s\n", line);
    if (id == pendingCapture) {
      pendingCapture = 0;
      pushEvent("foto_gagal", id);
    }
    lastPong = millis();
  }
}

void serviceCamera() {
  while (Serial2.available()) {
    char c = Serial2.read();
    if (c == '\n') {
      camLine[camLineLen] = '\0';
      handleCamLine(camLine);
      camLineLen = 0;
    } else if (c != '\r') {
      if (camLineLen < sizeof(camLine) - 1) camLine[camLineLen++] = c;
      else camLineLen = 0;  // garbage: discard
    }
  }
  if (millis() - lastPing >= PING_MS) {
    lastPing = millis();
    Serial2.print("PING\n");
  }
  if (pendingCapture != 0 && millis() - pendingSince > CAPTURE_TIMEOUT_MS) {
    pushEvent("foto_gagal", pendingCapture);
    pendingCapture = 0;
  }
  if (camLinked() != camLinkShown) {
    camLinkShown = camLinked();
    stateDirty = true;
  }
}

void servicePir() {
  if (!pirReady) {
    if (millis() < PIR_WARMUP_MS) return;
    pirReady = true;
    stateDirty = true;
  }
  bool raw = digitalRead(PIN_PIR) == HIGH;
  if (raw == motion) {
    pirChangeSince = 0;
    return;
  }
  if (pirChangeSince == 0) pirChangeSince = millis();
  if (millis() - pirChangeSince < PIR_DEBOUNCE_MS) return;

  motion = raw;
  pirChangeSince = 0;
  stateDirty = true;
  uint32_t id = newId();
  if (motion) {
    motionStart = millis();
    pushEvent("gerak_mulai", id);
    if (armed && (!hasAutoCaptured || millis() - lastAutoCapture >= CAPTURE_COOLDOWN_MS)) {
      hasAutoCaptured = true;
      lastAutoCapture = millis();
      requestCapture(id);
    }
  } else {
    pushEvent("gerak_selesai", id);
  }
}

void serviceOutputs() {
  bool led = armed && motion;
  bool buzzer = armed && motion && millis() - motionStart < BUZZER_MS;
  if (testing) {  // LED 1 s, pause 0.5 s, buzzer 0.5 s
    unsigned long t = millis() - testStart;
    led = t < 1000;
    buzzer = t >= 1500 && t < 2000;
    if (t >= 2000) testing = false;
  }
  if (led != ledOn) {
    ledOn = led;
    writeRelay(PIN_LED_RELAY, ledOn);
    stateDirty = true;
  }
  if (buzzer != buzzerOn) {
    buzzerOn = buzzer;
    writeRelay(PIN_BUZZER_RELAY, buzzerOn);
    stateDirty = true;
  }
}

void onCommand(char *topic, byte *payload, unsigned int length) {
  char cmd[16];
  if (length >= sizeof(cmd)) return;
  memcpy(cmd, payload, length);
  cmd[length] = '\0';
  if (strcmp(cmd, "ARM") == 0) armed = true;
  else if (strcmp(cmd, "DISARM") == 0) armed = false;
  else if (strcmp(cmd, "CAPTURE") == 0) requestCapture(newId());
  else if (strcmp(cmd, "TEST") == 0) {
    testing = true;
    testStart = millis();
  } else return;
  stateDirty = true;
}

void publishState() {
  char ip[16];
  snprintf(ip, sizeof(ip), "%s", WiFi.localIP().toString().c_str());
  char json[220];
  snprintf(json, sizeof(json),
           "{\"gerak\":%s,\"pir_siap\":%s,\"aktif\":%s,\"led\":%s,\"buzzer\":%s,"
           "\"cam_uart\":%s,\"ip\":\"%s\",\"rssi\":%d}",
           motion ? "true" : "false", pirReady ? "true" : "false", armed ? "true" : "false",
           ledOn ? "true" : "false", buzzerOn ? "true" : "false",
           camLinked() ? "true" : "false", ip, (int)WiFi.RSSI());
  if (mqtt.publish(T_STATE, json)) {
    stateDirty = false;
    lastState = millis();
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
    snprintf(clientId, sizeof(clientId), "airsent-main-%08lx", (unsigned long)(uint32_t)ESP.getEfuseMac());
    if (!mqtt.connect(clientId, T_STATUS, 1, true, "offline")) {
      Serial.printf("MQTT failed, state=%d\n", mqtt.state());
      return;
    }
    mqtt.publish(T_STATUS, "online", true);
    mqtt.subscribe(T_CMD, 1);
    stateDirty = true;
    Serial.println("MQTT: OK");
  }
  mqtt.loop();
  flushEvents();
  if (stateDirty || millis() - lastState >= STATE_MS) publishState();
}

void serviceOled() {
  if (!oledOk || millis() - lastOled < 500) return;
  lastOled = millis();
  bool wifi = WiFi.status() == WL_CONNECTED;
  oled.clearDisplay();
  oled.setCursor(0, 0);
  oled.printf("WiFi: %s\n", wifi ? "connected" : "connecting");
  oled.printf("IP: %s\n", wifi ? WiFi.localIP().toString().c_str() : "-");
  oled.printf("MQTT: %s\n", mqtt.connected() ? "OK" : "offline");
  if (!pirReady) oled.printf("PIR: warm-up %lus\n", (PIR_WARMUP_MS - min(millis(), PIR_WARMUP_MS)) / 1000);
  else oled.printf("Motion: %s\n", motion ? "DETECTED" : "none");
  oled.printf("Camera: %s\n", !camLinked() ? "NO LINK" : camSensorOk ? "OK" : "ERROR");
  oled.printf("LED:%s BUZ:%s\n", ledOn ? "ON " : "OFF", buzzerOn ? "ON" : "OFF");
  oled.printf("Alarm: %s", armed ? "ARMED" : "DISARMED");
  oled.display();
}

bool i2cPresent(uint8_t address) {
  Wire.beginTransmission(address);
  return Wire.endTransmission() == 0;
}

void setup() {
  // Relays first, so they are driven OFF as early as possible
  pinMode(PIN_LED_RELAY, OUTPUT);
  writeRelay(PIN_LED_RELAY, false);
  pinMode(PIN_BUZZER_RELAY, OUTPUT);
  writeRelay(PIN_BUZZER_RELAY, false);
  pinMode(PIN_PIR, INPUT_PULLDOWN);  // reads "no motion" if the wire comes loose

  Serial.begin(115200);
  Serial2.begin(115200, SERIAL_8N1, PIN_CAM_RX, PIN_CAM_TX);

  Wire.begin(PIN_SDA, PIN_SCL);
  uint8_t address = i2cPresent(0x3C) ? 0x3C : (i2cPresent(0x3D) ? 0x3D : 0);
  if (address) oledOk = oled.begin(SSD1306_SWITCHCAPVCC, address, true, false);
  if (oledOk) {
    oled.setTextSize(1);
    oled.setTextColor(SSD1306_WHITE);
  } else {
    Serial.println("OLED not found - continuing without display");
  }

  bootTag = random(1, 60000);

  WiFi.mode(WIFI_STA);
  WiFi.setAutoReconnect(true);
  WiFi.begin(WIFI_SSID, WIFI_PASSWORD);
  lastWifiTry = millis();

  mqtt.setServer(MQTT_HOST, MQTT_PORT);
  mqtt.setCallback(onCommand);
  mqtt.setBufferSize(384);
  mqtt.setSocketTimeout(3);
}

void loop() {
  servicePir();
  serviceCamera();
  serviceOutputs();
  serviceNetwork();
  serviceOled();
  delay(10);
}
```

### `firmware/airsent_main/secrets.example.h`
Wi-Fi and device settings template. Copy to `secrets.h`.

```cpp
// Copy this file to "secrets.h" (same folder) and fill in your own values.
// secrets.h is listed in .gitignore. Never commit it.
#pragma once

#define WIFI_SSID     "YOUR_WIFI_NAME"      // 2.4 GHz network only
#define WIFI_PASSWORD "YOUR_WIFI_PASSWORD"

#define MQTT_HOST     "broker.hivemq.com"   // same as the dashboard
#define MQTT_PORT     1883

// Your private device identifier. Replace the random part with your own.
// Must be IDENTICAL in both secrets.h files and in the dashboard.
#define TOPIC_PREFIX  "airsent/change-me-x7k2q9"
```

### `firmware/airsent_cam/airsent_cam.ino`
ESP32-CAM firmware.

```cpp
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
```

### `firmware/airsent_cam/secrets.example.h`
Same template for the camera.

```cpp
// Copy this file to "secrets.h" (same folder) and fill in your own values.
// secrets.h is listed in .gitignore. Never commit it.
#pragma once

#define WIFI_SSID     "YOUR_WIFI_NAME"      // 2.4 GHz network only
#define WIFI_PASSWORD "YOUR_WIFI_PASSWORD"

#define MQTT_HOST     "broker.hivemq.com"   // same as the dashboard
#define MQTT_PORT     1883

// Your private device identifier. Replace the random part with your own.
// Must be IDENTICAL in both secrets.h files and in the dashboard.
#define TOPIC_PREFIX  "airsent/change-me-x7k2q9"
```

### `airsent.py`
New. Stores and validates hardware data.

```python
"""Penyimpanan data perangkat AirSent (PIR, relay, ESP32-CAM). Di memori, sama seperti DataStore."""
from __future__ import annotations

import json
import threading
from collections import deque
from datetime import datetime, timedelta
from typing import Optional

import config
from data_manager import now_wib

PERINTAH = ("ARM", "DISARM", "CAPTURE", "TEST")
LABEL_EVENT = {
    "gerak_mulai": "Gerakan terdeteksi",
    "gerak_selesai": "Gerakan berhenti",
    "foto_gagal": "Pengambilan foto gagal",
    "foto": "Foto diterima",
    "led_on": "Relay LED aktif",
    "led_off": "Relay LED nonaktif",
    "buzzer_on": "Relay buzzer aktif",
    "buzzer_off": "Relay buzzer nonaktif",
    "esp_online": "ESP32 online",
    "esp_offline": "ESP32 offline",
    "cam_online": "ESP32-CAM online",
    "cam_offline": "ESP32-CAM offline",
}
EVENT_PERANGKAT = ("gerak_mulai", "gerak_selesai", "foto_gagal")
KUNCI_BOOL = ("gerak", "pir_siap", "aktif", "led", "buzzer", "cam_uart")
MAKS_FOTO_BYTE = 300_000


def _objek(payload: bytes) -> Optional[dict]:
    try:
        data = json.loads(payload.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError):
        return None
    return data if isinstance(data, dict) else None


class HardwareStore:
    def __init__(self) -> None:
        self._lock = threading.RLock()
        self._events: deque = deque(maxlen=config.MAX_LOG)
        self._foto: deque = deque(maxlen=config.MAX_FOTO)
        self._seq = 0
        self.status: Optional[str] = None
        self.state: Optional[dict] = None
        self.state_time: Optional[datetime] = None
        self.cam: Optional[dict] = None
        self.cam_time: Optional[datetime] = None
        self.invalid = 0

    def _catat(self, jenis: str, waktu: datetime, id_: Optional[int] = None) -> None:
        self._seq += 1
        self._events.append({"seq": self._seq, "waktu": waktu, "jenis": jenis, "id": id_})

    def handle_message(self, sub: str, payload: bytes) -> None:
        """`sub` adalah topik tanpa prefix, mis. 'state' atau 'cam/foto/123'."""
        waktu = now_wib()
        with self._lock:
            if sub == "status":
                self._status(waktu, payload)
            elif sub == "state":
                self._state(waktu, payload)
            elif sub == "event":
                self._event(waktu, payload)
            elif sub == "cam/status":
                self._cam(waktu, payload)
            elif sub.startswith("cam/foto/"):
                self._simpan_foto(waktu, sub.rsplit("/", 1)[1], payload)

    def _status(self, waktu: datetime, payload: bytes) -> None:
        teks = payload.decode("utf-8", errors="replace").strip()
        if teks not in ("online", "offline"):
            self.invalid += 1
            return
        if teks != self.status:
            self._catat(f"esp_{teks}", waktu)
        self.status = teks

    def _state(self, waktu: datetime, payload: bytes) -> None:
        data = _objek(payload)
        if data is None or not all(isinstance(data.get(k), bool) for k in KUNCI_BOOL):
            self.invalid += 1
            return
        if self.state is not None:
            for k in ("led", "buzzer"):
                if data[k] != self.state[k]:
                    self._catat(f"{k}_{'on' if data[k] else 'off'}", waktu)
        self.state = data
        self.state_time = waktu

    def _event(self, waktu: datetime, payload: bytes) -> None:
        data = _objek(payload)
        if data is None or data.get("jenis") not in EVENT_PERANGKAT:
            self.invalid += 1
            return
        usia, id_ = data.get("usia_ms"), data.get("id")
        if isinstance(usia, int) and 0 <= usia <= 86_400_000:
            waktu -= timedelta(milliseconds=usia)   # kejadian yang tertunda saat offline
        self._catat(data["jenis"], waktu, id_ if isinstance(id_, int) else None)

    def _cam(self, waktu: datetime, payload: bytes) -> None:
        data = _objek(payload)
        if data is None or not isinstance(data.get("online"), bool):
            self.invalid += 1
            return
        if self.cam is None or data["online"] != self.cam["online"]:
            self._catat("cam_online" if data["online"] else "cam_offline", waktu)
        self.cam = data
        self.cam_time = waktu

    def _simpan_foto(self, waktu: datetime, id_teks: str, payload: bytes) -> None:
        if not (id_teks.isdigit() and len(payload) <= MAKS_FOTO_BYTE
                and payload[:2] == b"\xff\xd8" and payload[-2:] == b"\xff\xd9"):
            self.invalid += 1
            return
        self._foto.append({"waktu": waktu, "id": int(id_teks), "jpg": bytes(payload)})
        self._catat("foto", waktu, int(id_teks))

    def snapshot(self) -> dict:
        with self._lock:
            now = now_wib()
            usia = None if self.state_time is None else (now - self.state_time).total_seconds()
            usia_cam = None if self.cam_time is None else (now - self.cam_time).total_seconds()
            segar = usia is not None and usia <= config.AIRSENT_STALE_SECONDS and self.status != "offline"
            cam_online = bool(self.cam and self.cam["online"]
                              and usia_cam <= config.AIRSENT_STALE_SECONDS * 2)
            return {
                "status": self.status,
                "state": dict(self.state) if self.state else None,
                "state_time": self.state_time,
                "segar": segar,
                "cam": dict(self.cam) if self.cam else None,
                "cam_online": cam_online,
                "events": [dict(e) for e in self._events],
                "foto": list(self._foto),
                "invalid": self.invalid,
                "seq": self._seq,
            }


HW = HardwareStore()
```

### `halaman_airsent.py`
New. The AirSent dashboard page.

```python
"""Halaman dashboard untuk perangkat fisik AirSent."""
from __future__ import annotations

import pandas as pd
import streamlit as st

import config
from airsent import HW, LABEL_EVENT
from data_manager import format_wib, now_wib
from mqtt_client import get_service
from ui import esc, get_store, grid, indikator, judul_halaman, live


def _kirim(perintah: str) -> None:
    _, service = get_service()
    if service.kirim_perintah(perintah):
        st.toast(f"Perintah {perintah} dikirim", icon=":material/send:")
    else:
        st.toast("Gagal mengirim: broker belum terhubung", icon=":material/error:")


def _tabel(events: list[dict]) -> pd.DataFrame:
    baru = sorted(events, key=lambda e: e["waktu"], reverse=True)
    return pd.DataFrame({
        "Waktu (WIB)": [format_wib(e["waktu"]) for e in baru],
        "Kejadian": [LABEL_EVENT[e["jenis"]] for e in baru],
        "ID": ["-" if e["id"] is None else str(e["id"]) for e in baru],
    })


def _boolean(label: str, s: dict, kunci: str, ya: str, tidak: str, tone_ya: str) -> str:
    st_ = s["state"]
    if st_ is None:
        return indikator(label, "BELUM ADA DATA", "idle")
    teks = ya if st_[kunci] else tidak
    if not s["segar"]:
        return indikator(label, f"TERAKHIR: {teks}", "idle", "Kondisi sekarang tidak diketahui")
    return indikator(label, teks, tone_ya if st_[kunci] else "ok")


def airsent() -> None:
    store = get_store()
    judul_halaman("AirSent", "Sensor gerak, relay, dan kamera dari perangkat ESP32")

    if not config.AIRSENT_PREFIX:
        st.warning("Perangkat belum dikonfigurasi. Isi `SENTINEL_AIRSENT_PREFIX` di `.streamlit/secrets.toml` "
                   "(sama persis dengan `TOPIC_PREFIX` pada `secrets.h`), lalu jalankan ulang aplikasi.")
        return

    c1, c2, c3, c4 = st.columns(4)
    c1.button("Aktifkan alarm", on_click=_kirim, args=("ARM",), icon=":material/shield:")
    c2.button("Matikan alarm", on_click=_kirim, args=("DISARM",), icon=":material/notifications_off:")
    c3.button("Ambil foto", on_click=_kirim, args=("CAPTURE",), icon=":material/photo_camera:")
    c4.button("Tes relay", on_click=_kirim, args=("TEST",), icon=":material/bolt:")

    def _isi() -> None:
        s = HW.snapshot()
        terhubung = store.snapshot()["mqtt_connected"]
        st_ = s["state"]

        if not terhubung:
            esp = indikator("Perangkat ESP32", "TIDAK DIKETAHUI", "idle", "Dashboard tidak terhubung ke broker")
        elif s["status"] == "offline":
            esp = indikator("Perangkat ESP32", "OFFLINE", "bad")
        elif s["segar"]:
            esp = indikator("Perangkat ESP32", "ONLINE", "ok", f"IP {esc(st_.get('ip', '-'))} · RSSI {esc(st_.get('rssi', '-'))} dBm")
        else:
            esp = indikator("Perangkat ESP32", "BELUM ADA DATA TERKINI", "warn")

        if s["cam"] is None:
            cam = indikator("ESP32-CAM (Wi-Fi)", "BELUM ADA STATUS", "idle")
        elif not s["cam_online"]:
            cam = indikator("ESP32-CAM (Wi-Fi)", "OFFLINE", "bad")
        elif s["cam"].get("kamera") is not True:
            cam = indikator("ESP32-CAM (Wi-Fi)", "KAMERA ERROR", "bad", "Inisialisasi kamera gagal")
        else:
            cam = indikator("ESP32-CAM (Wi-Fi)", "ONLINE", "ok", f"IP {esc(s['cam'].get('ip', '-'))}")

        if st_ and s["segar"] and not st_["cam_uart"]:
            uart = indikator("Kabel UART ke kamera", "TERPUTUS", "bad")
        else:
            uart = _boolean("Kabel UART ke kamera", s, "cam_uart", "TERHUBUNG", "TERPUTUS", "ok")
        broker = indikator("Koneksi broker MQTT", "TERHUBUNG" if terhubung else "TERPUTUS",
                           "ok" if terhubung else "bad", esc(config.MQTT_HOST))
        grid([broker, esp, cam, uart])
        st.write("")

        if st_ and s["segar"] and not st_["pir_siap"]:
            gerak = indikator("Sensor gerak", "PEMANASAN", "warn", "PIR siap sekitar 60 detik setelah menyala")
        else:
            gerak = _boolean("Sensor gerak", s, "gerak", "ADA GERAKAN", "TIDAK ADA GERAKAN", "bad")
        grid([gerak,
              _boolean("Relay 1 · LED", s, "led", "AKTIF", "NONAKTIF", "info"),
              _boolean("Relay 2 · Buzzer", s, "buzzer", "AKTIF", "NONAKTIF", "info"),
              _boolean("Mode alarm", s, "aktif", "AKTIF", "DIMATIKAN", "info")])

        st.subheader("Foto terakhir")
        foto = s["foto"][::-1]
        if not foto:
            st.caption("Belum ada foto sejak dashboard berjalan.")
        else:
            st.image(foto[0]["jpg"], caption=f"{format_wib(foto[0]['waktu'])} · ID {foto[0]['id']}")
            if len(foto) > 1:
                for kolom, f in zip(st.columns(4), foto[1:5]):
                    kolom.image(f["jpg"], caption=format_wib(f["waktu"], False))

        st.subheader("Riwayat kejadian")
        if not s["events"]:
            st.caption("Belum ada kejadian.")
        else:
            st.dataframe(_tabel(s["events"]), hide_index=True)
        if s["invalid"]:
            st.caption(f"{s['invalid']} pesan perangkat ditolak karena format tidak valid.")

    live(_isi)

    st.download_button("Unduh riwayat kejadian (CSV)",
                       data=lambda: _tabel(HW.snapshot()["events"]).to_csv(index=False).encode("utf-8-sig"),
                       file_name=f"kejadian_airsent_{now_wib().strftime('%Y%m%d_%H%M%S')}.csv",
                       mime="text/csv", on_click="ignore", icon=":material/download:")
```

### `config.py`
Modified. Adds the device prefix.

```python
import os
from zoneinfo import ZoneInfo


def _env(nama: str, bawaan: str) -> str:
    return os.getenv(nama, bawaan)

def _rahasia(nama: str) -> str:
    """Env var, lalu .streamlit/secrets.toml (atau Secrets di Streamlit Cloud)."""
    nilai = os.getenv(nama)
    if nilai:
        return nilai
    try:
        import streamlit as st
        return str(st.secrets.get(nama, ""))
    except Exception:  # noqa: BLE001 - tidak ada file secrets
        return ""

MQTT_HOST = _env("SENTINEL_MQTT_HOST", "broker.hivemq.com")
MQTT_PORT = int(_env("SENTINEL_MQTT_PORT", "1883"))
TOPIC_DATA = _env("SENTINEL_TOPIC_DATA", "sentinel/liminal-ammar321/data")
TOPIC_STATUS = _env("SENTINEL_TOPIC_STATUS", "sentinel/liminal-ammar321/status")

# Perangkat AirSent (ESP32 + ESP32-CAM). Harus sama persis dengan TOPIC_PREFIX di secrets.h.
# Sengaja tidak ada nilai bawaan: repository ini publik.
AIRSENT_PREFIX = _rahasia("SENTINEL_AIRSENT_PREFIX").strip().strip("/")
AIRSENT_STALE_SECONDS = float(_env("SENTINEL_AIRSENT_STALE_SECONDS", "15"))
MAX_FOTO = 12

BATAS_WASPADA = float(_env("SENTINEL_BATAS_WASPADA", "40"))
BATAS_BAHAYA = float(_env("SENTINEL_BATAS_BAHAYA", "70"))

FRESH_SECONDS = float(_env("SENTINEL_FRESH_SECONDS", "5"))              # <= ini: DATA TERKINI
DEVICE_STALE_SECONDS = float(_env("SENTINEL_DEVICE_STALE_SECONDS", "15"))  # status online tapi data berhenti
REFRESH_SECONDS = float(_env("SENTINEL_REFRESH_SECONDS", "1"))          # interval refresh UI

MAX_HISTORY = 1000
MAX_LOG = 200

WIB = ZoneInfo("Asia/Jakarta")
```

### `mqtt_client.py`
Modified. Subscribes to device topics, sends commands.

```python
from __future__ import annotations

import atexit
import logging
import threading
import uuid

import paho.mqtt.client as mqtt

import config
from airsent import HW, PERINTAH
from data_manager import DataStore

log = logging.getLogger("sentinel.mqtt")


class MqttService:
    def __init__(self, store: DataStore) -> None:
        self.store = store
        self._lock = threading.Lock()
        self._started = False
        self.client = mqtt.Client(
            callback_api_version=mqtt.CallbackAPIVersion.VERSION2,
            client_id=f"sentinel-dashboard-{uuid.uuid4().hex[:10]}",
            protocol=mqtt.MQTTv311,
        )
        cid = self.client._client_id
        store.client_id = cid.decode() if isinstance(cid, bytes) else str(cid)
        self.client.on_connect = self._on_connect
        self.client.on_connect_fail = self._on_connect_fail
        self.client.on_disconnect = self._on_disconnect
        self.client.on_message = self._on_message
        self.client.reconnect_delay_set(min_delay=1, max_delay=30)

    def start(self) -> None:
        with self._lock:
            if self._started:         
                return
            self._started = True
        try:
            # connect_async + loop_start: tidak memblokir, dan otomatis mencoba ulang
            self.client.connect_async(config.MQTT_HOST, config.MQTT_PORT, keepalive=60)
            self.client.loop_start()
        except Exception as e:  # noqa: BLE001
            log.exception("Gagal memulai MQTT")
            self.store.set_mqtt_state(False, f"Gagal memulai: {e}")

    def stop(self) -> None:
        try:
            self.client.disconnect()
            self.client.loop_stop()
        except Exception:  # noqa: BLE001
            pass

    def kirim_perintah(self, perintah: str) -> bool:
        """Kirim perintah ke ESP32 AirSent. Tidak di-retain agar tidak terulang saat ESP32 reboot."""
        if not config.AIRSENT_PREFIX or perintah not in PERINTAH or not self.client.is_connected():
            return False
        info = self.client.publish(f"{config.AIRSENT_PREFIX}/cmd", perintah, qos=1, retain=False)
        return info.rc == mqtt.MQTT_ERR_SUCCESS

    def _on_connect(self, client, userdata, flags, reason_code, properties):
        if reason_code.is_failure:
            self.store.set_mqtt_state(False, f"Ditolak broker: {reason_code}")
            return

        topik = [(config.TOPIC_DATA, 1), (config.TOPIC_STATUS, 1)]
        if config.AIRSENT_PREFIX:
            topik += [(f"{config.AIRSENT_PREFIX}/{akhiran}", 1)
                      for akhiran in ("status", "state", "event", "cam/status", "cam/foto/+")]
        client.subscribe(topik)
        self.store.set_mqtt_state(True)

    def _on_connect_fail(self, client, userdata):
        self.store.set_mqtt_state(False, f"Tidak dapat menjangkau {config.MQTT_HOST}:{config.MQTT_PORT}")

    def _on_disconnect(self, client, userdata, disconnect_flags, reason_code, properties):
        self.store.set_mqtt_state(False, f"Koneksi ke broker terputus ({reason_code})")

    def _on_message(self, client, userdata, msg):
        try:
            if config.AIRSENT_PREFIX and msg.topic.startswith(config.AIRSENT_PREFIX + "/"):
                HW.handle_message(msg.topic[len(config.AIRSENT_PREFIX) + 1:], msg.payload)
            else:
                self.store.handle_message(msg.topic, msg.payload, bool(msg.retain))
        except Exception:  # noqa: BLE001
            log.exception("Error saat memproses pesan MQTT")


_singleton: tuple[DataStore, MqttService] | None = None
_singleton_lock = threading.Lock()


def get_service() -> tuple[DataStore, MqttService]:
    global _singleton
    with _singleton_lock:
        if _singleton is None:
            store = DataStore()
            service = MqttService(store)
            service.start()
            atexit.register(service.stop)
            _singleton = (store, service)
        return _singleton
```

### `app.py`
Modified. Registers the page and motion notification.

```python
from __future__ import annotations

import streamlit as st

from airsent import HW
from halaman import analisis, bantuan, pengaturan, riwayat, ringkasan, sistem
from halaman_airsent import airsent
from ui import CSS, css_kaca, latar_html, css_tema, get_store, init_state, render_navbar, render_siderail

st.set_page_config(page_title="Smart Air Sentinel", page_icon="🛰️", layout="wide",
                   initial_sidebar_state="collapsed")
init_state()
st.markdown(CSS, unsafe_allow_html=True)
st.markdown(css_kaca(), unsafe_allow_html=True)
st.markdown(latar_html(), unsafe_allow_html=True)
st.markdown(css_tema(), unsafe_allow_html=True)
store = get_store()

halaman = [
    st.Page(ringkasan, title="Ringkasan", icon=":material/dashboard:", url_path="ringkasan", default=True),
    st.Page(airsent, title="AirSent", icon=":material/videocam:", url_path="airsent"),
    st.Page(analisis, title="Analisis", icon=":material/monitoring:", url_path="analisis"),
    st.Page(riwayat, title="Riwayat", icon=":material/history:", url_path="riwayat"),
    st.Page(sistem, title="Sistem", icon=":material/memory:", url_path="sistem"),
    st.Page(pengaturan, title="Pengaturan", icon=":material/settings:", url_path="pengaturan"),
    st.Page(bantuan, title="Bantuan", icon=":material/help:", url_path="bantuan"),
]
nav = st.navigation(halaman, position="hidden")
aktif = next((i for i, p in enumerate(halaman) if p is nav), 0)
render_siderail(halaman, aktif)
render_navbar(store)


def _notifier() -> None:
    s = store.snapshot()
    ss = st.session_state
    if "seen_seq" not in ss:         
        ss["seen_seq"] = s["seq"]
        return
    batas = ss["seen_seq"]
    ss["seen_seq"] = s["seq"]
    if not ss.get("pref_notif", True):
        return
    kejadian = [("status", x) for x in s["status_log"] if x["seq"] > batas] + \
               [("device", x) for x in s["device_log"] if x["seq"] > batas]
    for jenis, x in sorted(kejadian, key=lambda k: k[1]["seq"]):
        if jenis == "status":
            ikon = {"AMAN": "🟢", "WASPADA": "🟡", "BAHAYA": "🚨"}[x["ke"]]
            st.toast(f"Status udara: {x['dari']} → {x['ke']} (asap {x['asap']:g}%)", icon=ikon)
        else:
            st.toast(f"ESP32 {x['status'].upper()}", icon="🟢" if x["status"] == "online" else "🔌")


def _notifier_airsent() -> None:
    h = HW.snapshot()
    ss = st.session_state
    batas = ss.get("seen_airsent")
    ss["seen_airsent"] = h["seq"]
    if batas is None or not ss.get("pref_notif", True):
        return
    for x in h["events"]:
        if x["seq"] > batas and x["jenis"] == "gerak_mulai":
            st.toast("Gerakan terdeteksi", icon="🚨")


st.fragment(run_every=2)(_notifier)()
st.fragment(run_every=2)(_notifier_airsent)()

with st.container(key="halaman"):   # dibungkus agar bisa diberi animasi masuk tiap pindah halaman
    nav.run()

st.markdown('<div class="footer">Smart Air Sentinel · Kelompok Liminal · SMAN 1 Kota Bogor</div>', unsafe_allow_html=True)
```

### `.gitignore`
New. Keeps credentials out of Git.

```text
firmware/*/secrets.h
.streamlit/secrets.toml
__pycache__/
```

## PART 5 - Installation

1. **Arduino IDE 2.x** → Boards Manager → install **esp32 by Espressif Systems** (3.x).
2. **Libraries:** `PubSubClient` (Nick O'Leary), `Adafruit SSD1306`, `Adafruit GFX Library` (accept dependencies). The camera sketch needs only PubSubClient; its camera driver comes with the ESP32 package.
3. **Wi-Fi:** in **both** `firmware/airsent_main/` and `firmware/airsent_cam/`, copy `secrets.example.h` to `secrets.h`. Fill in SSID, password and the same `TOPIC_PREFIX`. The network must be 2.4 GHz without a login web page.
4. **Main ESP32:** open `airsent_main.ino`, board **ESP32 Dev Module**, select the port, Upload (hold BOOT if it stays on "Connecting..."). Serial Monitor 115200.
5. **ESP32-CAM:** board **AI Thinker ESP32-CAM**. With an MB board, just plug in and upload. With a USB-serial adapter: adapter TX → `U0R`, RX → `U0T`, 5V → `5V`, GND → `GND`, and `IO0` → `GND`. Press RESET, upload, remove the `IO0` jumper, press RESET.
6. **Dashboard:** create `.streamlit/secrets.toml`:
   ```toml
   SENTINEL_AIRSENT_PREFIX = "airsent/your-own-random-text"
   ```
   On Streamlit Community Cloud put that line in the app's Settings → Secrets. If you changed the broker, also set `SENTINEL_MQTT_HOST` / `SENTINEL_MQTT_PORT` as environment variables.
7. **Add the code to your repo:** copy the zip contents over your clone, then `git add -A`, `git commit`, `git push`. Check that no `secrets.h` is listed.
8. **Run:** `pip install -r requirements.txt` then `streamlit run app.py`. Power the hardware and open the **AirSent** page.

## PART 6 - Testing and troubleshooting

Before power: check items 1-5 in Part 2, and measure the rails (5V and 3.3V never joined).

| Test | Pass when | If it fails |
|---|---|---|
| Wi-Fi | OLED shows `connected` and an IP | Check `secrets.h`, 2.4 GHz, signal |
| OLED | Seven status lines | Blank: check SDA/SCL, VCC. Shifted or noisy: it is an SH1106, needs another library |
| Relay idle | Both relays off after boot | Both on: set `RELAY_ACTIVE_LOW = false`. One stuck on: see JD-VCC fix |
| Relay CH1 | "Tes relay" lights the LED first | Buzzer first: swap the two pin constants. Clicks, no light: resistor columns, LED polarity, NO/NC |
| Relay CH2 | Short beep after the LED | Only clicks: passive buzzer |
| PIR | After 60 s, `Motion: DETECTED` on movement | Always detected: reduce sensitivity, keep away from the antenna and heat |
| UART | `Camera: OK` | `NO LINK`: swap check 13→16, 17→14, common GND, CAM powered |
| Camera init | CAM serial shows `Camera: OK` | `0x105` or similar: reseat the ribbon cable, improve power |
| Image capture | "Ambil foto" shows a photo | `ERR ... no_network`: CAM Wi-Fi. `upload_failed`: weak signal |
| Backend | Page shows broker, ESP32, CAM online | Prefix differs, or the network blocks port 1883 (try a phone hotspot) |
| Storage | Motion adds rows to "Riwayat kejadian" and the CSV | Restarting the app clears them by design |
| Live updates | Values change without reload | Turn on the **Live** toggle |
| Reconnect | Turn the router off, move, turn it on | Held events appear with their original times |
| Resets / "Brownout detector" | None | Better supply, shorter wires, add the capacitor |

## What was verified

- **Main firmware:** built with `g++` against stand-in Arduino/Adafruit headers and the real `PubSubClient.h`, then run on a simulated clock: warm-up, motion, relay timing, no repeated events, TEST, DISARM, offline queue, camera link loss.
- **Camera firmware:** same method; only ping, capture and upload.
- **Dashboard:** data handling, topic routing, commands and the existing air-data path tested with stand-in `streamlit` and `paho` modules.
- **Not verified:** real Arduino compile, real library calls for OLED and camera, page appearance (including the 7-item menu on phones), the public broker, and all hardware.

## Sources
- [HC-SR501 PIR](https://components101.com/sensors/hc-sr501-pir-sensor)
- [AI-Thinker ESP32-CAM pinout](https://randomnerdtutorials.com/esp32-cam-ai-thinker-pinout/)
- [PubSubClient](https://github.com/knolleary/pubsubclient)
