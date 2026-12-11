from __future__ import annotations

from datetime import timedelta

import pandas as pd
import streamlit as st

import charts
import config
from airsent import LABEL_EVENT
from data_manager import format_wib, now_wib, teks_durasi, teks_usia
from mqtt_client import get_service
from ui import (get_store, grid, judul_halaman, kartu, live, render_hero, render_indikator, render_led,
                reset_pref, waktu_terakhir)

CFG = {"displaylogo": False}


def _kirim(perintah: str) -> None:
    _, service = get_service()
    if service.kirim_perintah(perintah):
        st.toast("Perintah dikirim", icon=":material/send:")
    else:
        st.toast("Gagal mengirim: perangkat belum dikonfigurasi atau broker terputus", icon=":material/error:")


def _belum_dikonfigurasi() -> None:
    if not config.AIRSENT_PREFIX:
        st.warning("Perangkat belum dikonfigurasi. Isi `SENTINEL_AIRSENT_PREFIX` di `.streamlit/secrets.toml` "
                   "(sama persis dengan `TOPIC_PREFIX` pada `secrets.h`), lalu jalankan ulang aplikasi.")


def _tabel(events: list[dict]) -> pd.DataFrame:
    baru = sorted(events, key=lambda e: e["waktu"], reverse=True)
    return pd.DataFrame({
        "Waktu (WIB)": [format_wib(e["waktu"]) for e in baru],
        "Kejadian": [LABEL_EVENT[e["jenis"]] for e in baru],
        "ID": ["-" if e["id"] is None else str(e["id"]) for e in baru],
    })


def ringkasan() -> None:
    store = get_store()
    judul_halaman("Ringkasan", "Apakah ada orang yang sedang lewat?")
    _belum_dikonfigurasi()
    st.button("Ambil foto sekarang", on_click=_kirim, args=("CAPTURE",), icon=":material/photo_camera:")

    def _isi() -> None:
        s = store.snapshot()
        kiri, kanan = st.columns([3, 1])
        with kiri:
            render_hero(s)
        with kanan:
            render_led(s)

        hari_ini = sum(1 for w in s["lewat"] if w.date() == s["now"].date())
        sejam = sum(1 for w in s["lewat"] if w >= s["now"] - timedelta(hours=1))
        usia = (s["now"] - max(s["lewat"])).total_seconds() if s["lewat"] else None
        grid([kartu("Lewat hari ini", str(hari_ini), "sejak dashboard berjalan", aksen="#f97316"),
              kartu("1 jam terakhir", str(sejam), aksen="#8b5cf6"),
              kartu("Terakhir lewat", waktu_terakhir(s), teks_usia(usia), aksen="#2563eb")], 3)
        st.write("")
        render_indikator(s)

        st.subheader("Foto terakhir")
        if s["foto"]:
            f = s["foto"][-1]
            st.image(f["jpg"], caption=format_wib(f["waktu"]))
        else:
            st.caption("Belum ada foto sejak dashboard berjalan.")

    live(_isi)


def analisis() -> None:
    store = get_store()
    judul_halaman("Analisis", "Kapan area paling ramai")

    def _isi() -> None:
        s = store.snapshot()
        jam, n_jam = charts.hitung(s["lewat"], s["now"], 24, False)
        hari, n_hari = charts.hitung(s["lewat"], s["now"], 7, True)
        puncak = jam[n_jam.index(max(n_jam))] if max(n_jam) else "Belum ada"
        grid([kartu("24 jam terakhir", str(sum(n_jam)), aksen="#f97316"),
              kartu("Jam tersibuk", puncak, aksen="#f43f5e"),
              kartu("7 hari terakhir", str(sum(n_hari)), aksen="#2563eb")], 3)
        st.plotly_chart(charts.grafik_lewat(jam, n_jam, "Per jam (24 jam)"), key="a_jam", config=CFG, theme=None)
        st.plotly_chart(charts.grafik_lewat(hari, n_hari, "Per hari (7 hari)"), key="a_hari", config=CFG, theme=None)
        st.caption(f"Hanya menghitung deteksi yang diterima sejak {format_wib(s['started'])}. "
                   "Data hilang bila aplikasi dijalankan ulang.")

    live(_isi)


def riwayat() -> None:
    store = get_store()
    judul_halaman("Riwayat", "Catatan kejadian dan foto")
    st.toggle("Hanya tampilkan orang lewat", key="f_hanya_lewat")
    hanya = st.session_state["f_hanya_lewat"]

    def _pilih(events: list[dict]) -> list[dict]:
        return [e for e in events if e["jenis"] == "gerak_mulai"] if hanya else events

    st.download_button("Unduh CSV", data=lambda: _tabel(_pilih(store.snapshot()["events"])).to_csv(index=False).encode("utf-8-sig"),
                       file_name=f"airsent_{now_wib().strftime('%Y%m%d_%H%M%S')}.csv",
                       mime="text/csv", on_click="ignore", icon=":material/download:")

    def _isi() -> None:
        s = store.snapshot()
        events = _pilih(s["events"])
        if events:
            st.dataframe(_tabel(events), hide_index=True)
        else:
            st.caption("Belum ada kejadian.")
        if s["foto"]:
            st.subheader("Foto tersimpan")
            kolom = st.columns(4)
            for i, f in enumerate(s["foto"][::-1]):
                kolom[i % 4].image(f["jpg"], caption=format_wib(f["waktu"], False))

    live(_isi)


def sistem() -> None:
    store = get_store()
    judul_halaman("Sistem", "Status koneksi dan uji perangkat")
    _belum_dikonfigurasi()
    st.button("Tes LED & buzzer", on_click=_kirim, args=("TEST",), icon=":material/bolt:")

    def _isi() -> None:
        s = store.snapshot()
        render_indikator(s)
        st.write("")
        uart = bool(s["segar"] and s["state"]["cam_uart"])
        for ok, teks in [(s["mqtt_connected"], f"Terhubung ke broker {config.MQTT_HOST}:{config.MQTT_PORT}"),
                         (s["segar"], "ESP32 mengirim data"),
                         (uart, "Kabel UART ESP32 ke ESP32-CAM"),
                         (s["cam_online"], "ESP32-CAM tersambung Wi-Fi")]:
            st.markdown(f"{':green[**OK**]' if ok else ':red[**GAGAL**]'} {teks}")
        st.caption(f"Dashboard aktif {teks_durasi((s['now'] - s['started']).total_seconds())} · "
                   f"{s['invalid']} pesan ditolak")

    live(_isi)


def pengaturan() -> None:
    store = get_store()
    judul_halaman("Pengaturan", "Buzzer dan preferensi tampilan")

    st.subheader("Buzzer perangkat")
    a, b = st.columns(2)
    a.button("Aktifkan suara", on_click=_kirim, args=("ARM",), icon=":material/volume_up:")
    b.button("Bisukan", on_click=_kirim, args=("DISARM",), icon=":material/volume_off:")
    st.caption("LED tetap menyala saat ada orang. Setelah ESP32 dinyalakan ulang, suara kembali aktif.")

    st.subheader("Tampilan")
    st.toggle("Animasi & efek gerak", key="pref_anim")
    st.select_slider("Interval penyegaran tampilan", [1, 2, 3, 5], key="pref_refresh",
                     format_func=lambda x: f"{x} detik")
    st.toggle("Notifikasi saat ada orang lewat", key="pref_notif")
    st.button("Kembalikan pengaturan bawaan", on_click=reset_pref, icon=":material/restart_alt:")

    with st.expander("Hapus riwayat di memori"):
        st.warning("Menghapus semua catatan dan foto untuk semua pengunjung. Tidak bisa dibatalkan.")
        yakin = st.checkbox("Saya yakin", key="yakin_hapus")
        if st.button("Hapus riwayat", disabled=not yakin, icon=":material/delete:"):
            store.hapus_riwayat()
            st.toast("Riwayat dihapus.", icon=":material/delete:")


def bantuan() -> None:
    judul_halaman("Bantuan", "Cara kerja dan masalah umum")
    with st.expander("Bagaimana sistem ini bekerja?", expanded=True):
        st.markdown("1. Sensor **PIR** mendeteksi orang yang bergerak.\n"
                    "2. **ESP32** menyalakan **LED**, membunyikan buzzer sebentar, dan meminta foto ke **ESP32-CAM**.\n"
                    "3. Data dikirim lewat **MQTT** dan tampil di dashboard ini.")
    with st.expander("Keterbatasan"):
        st.markdown("- PIR mendeteksi **gerakan benda hangat**, jadi hewan juga bisa terhitung.\n"
                    "- Beberapa orang yang lewat berdekatan bisa terhitung satu kali.\n"
                    "- Arah lewat (masuk/keluar) tidak bisa diketahui.")
    with st.expander("Dashboard kosong?"):
        st.markdown("- Buka halaman **Sistem** untuk melihat bagian yang gagal.\n"
                    "- `TOPIC_PREFIX` di ESP32 harus sama persis dengan `SENTINEL_AIRSENT_PREFIX`.\n"
                    "- Port 1883 bisa diblokir jaringan tertentu; coba hotspot HP.")
    with st.expander("Tentang"):
        st.markdown("**AirSent** — Kelompok Liminal, SMAN 1 Kota Bogor.")
