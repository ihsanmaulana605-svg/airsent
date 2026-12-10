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
