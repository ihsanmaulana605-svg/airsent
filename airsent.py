"""Penyimpanan data perangkat AirSent (PIR, relay, ESP32-CAM). Hanya di memori."""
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
    "gerak_mulai": "Orang lewat",
    "gerak_selesai": "Area kembali kosong",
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
        self._lewat: deque = deque(maxlen=config.MAX_LEWAT)
        self._seq = 0
        self.mqtt_connected = False
        self.mqtt_error: Optional[str] = None
        self.started = now_wib()
        self.status: Optional[str] = None
        self.state: Optional[dict] = None
        self.state_time: Optional[datetime] = None
        self.cam: Optional[dict] = None
        self.cam_time: Optional[datetime] = None
        self.invalid = 0

    def _catat(self, jenis: str, waktu: datetime, id_: Optional[int] = None) -> None:
        self._seq += 1
        self._events.append({"seq": self._seq, "waktu": waktu, "jenis": jenis, "id": id_})

    def set_mqtt_state(self, terhubung: bool, error: Optional[str] = None) -> None:
        with self._lock:
            self.mqtt_connected = terhubung
            self.mqtt_error = None if terhubung else error

    def hapus_riwayat(self) -> None:
        with self._lock:
            self._events.clear()
            self._lewat.clear()
            self._foto.clear()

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
        if data["jenis"] == "gerak_mulai":
            self._lewat.append(waktu)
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
                "now": now,
                "started": self.started,
                "mqtt_connected": self.mqtt_connected,
                "mqtt_error": self.mqtt_error,
                "lewat": list(self._lewat),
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
