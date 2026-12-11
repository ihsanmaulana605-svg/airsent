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

# Perangkat AirSent (ESP32 + ESP32-CAM). Harus sama persis dengan TOPIC_PREFIX di secrets.h.
# Sengaja tidak ada nilai bawaan: repository ini publik.
AIRSENT_PREFIX = _rahasia("SENTINEL_AIRSENT_PREFIX").strip().strip("/")
AIRSENT_STALE_SECONDS = float(_env("SENTINEL_AIRSENT_STALE_SECONDS", "15"))
MAX_FOTO = 12

REFRESH_SECONDS = float(_env("SENTINEL_REFRESH_SECONDS", "1"))          # interval refresh UI
MAX_LOG = 500          # kejadian teknis yang disimpan
MAX_LEWAT = 10000      # catatan orang lewat yang disimpan

WIB = ZoneInfo("Asia/Jakarta")
