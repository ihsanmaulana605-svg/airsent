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
