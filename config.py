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
