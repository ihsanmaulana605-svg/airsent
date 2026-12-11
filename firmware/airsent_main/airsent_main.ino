// AirSent - main controller (ESP32 DevKit, 30/38 pin, WROOM-32)
// Passer-by detector: PIR -> LED indicator + buzzer + OLED + MQTT + UART link to ESP32-CAM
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
const unsigned long PIR_WARMUP_MS = 10000;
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

bool soundOn = true;           // buzzer enabled; the LED always indicates
uint32_t passCount = 0;        // detections since power-up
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
unsigned long lastPrint = 0;
unsigned long camBytes = 0;    // bytes received from the camera (0 = nothing arrives on GPIO16)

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
    camBytes++;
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
    passCount++;
    pushEvent("gerak_mulai", id);
    if ((!hasAutoCaptured || millis() - lastAutoCapture >= CAPTURE_COOLDOWN_MS)) {
      hasAutoCaptured = true;
      lastAutoCapture = millis();
      requestCapture(id);
    }
  } else {
    pushEvent("gerak_selesai", id);
  }
}

void serviceOutputs() {
  bool led = motion;
  bool buzzer = soundOn && motion && millis() - motionStart < BUZZER_MS;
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
  if (strcmp(cmd, "ARM") == 0) soundOn = true;
  else if (strcmp(cmd, "DISARM") == 0) soundOn = false;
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
           motion ? "true" : "false", pirReady ? "true" : "false", soundOn ? "true" : "false",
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
  else oled.printf("Person: %s\n", motion ? "DETECTED" : "none");
  oled.printf("Passed: %lu\n", (unsigned long)passCount);
  oled.printf("Camera: %s\n", !camLinked() ? "NO LINK" : camSensorOk ? "OK" : "ERROR");
  oled.printf("LED:%s BUZ:%s\n", ledOn ? "ON " : "OFF", buzzerOn ? "ON" : "OFF");
  oled.printf("Sound: %s", soundOn ? "ON" : "MUTED");
  oled.display();
}

// One status line per second on the Serial Monitor (1 = on/OK, 0 = off/failed)
void serviceSerial() {
  if (millis() - lastPrint < 1000) return;
  lastPrint = millis();
  Serial.printf("WIFI:%d MQTT:%d CAM:%d CAM_SENSOR:%d CAM_RX_BYTES:%lu MOTION:%d LED:%d BUZZER:%d\n",
                WiFi.status() == WL_CONNECTED, mqtt.connected(), camLinked(),
                camLinked() && camSensorOk, camBytes, motion, ledOn, buzzerOn);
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
  serviceSerial();
  delay(10);
}
