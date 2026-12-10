# AirSent - passer-by detector

ESP32 + PIR + LED/buzzer relays + OLED + ESP32-CAM, with a Streamlit dashboard over MQTT.

## Wiring
| From | To |
|---|---|
| OLED VCC, GND, SDA, SCL | 3.3V, GND, GPIO21, GPIO22 |
| PIR VCC, OUT, GND | 5V, GPIO27, GND |
| Relay VCC, GND, IN1, IN2 | 5V, GND, GPIO26, GPIO25 |
| Relay CH1 COM, NO | 5V, 220 ohm -> LED(+); LED(-) -> GND |
| Relay CH2 COM, NO | 5V, active buzzer(+); buzzer(-) -> GND |
| ESP32-CAM GPIO14, GPIO13 | GPIO17, GPIO16 |
| ESP32-CAM 5V, GND | 5V, common GND |

## Setup
1. Arduino IDE: install the `esp32` boards, plus PubSubClient, Adafruit SSD1306 and Adafruit GFX.
2. In both firmware folders copy `secrets.example.h` to `secrets.h` and fill it in.
3. Upload `airsent_main` (ESP32 Dev Module) and `airsent_cam` (AI Thinker ESP32-CAM).
4. Create `.streamlit/secrets.toml` with `SENTINEL_AIRSENT_PREFIX = "..."` (same as `TOPIC_PREFIX`).
5. `pip install -r requirements.txt` then `streamlit run app.py`.

The MQTT broker is public: use a long random prefix. History is kept in memory only.
