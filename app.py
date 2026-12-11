from __future__ import annotations

import streamlit as st

from halaman import analisis, bantuan, pengaturan, riwayat, ringkasan, sistem
from ui import CSS, css_kaca, latar_html, css_tema, get_store, init_state, render_navbar, render_siderail

st.set_page_config(page_title="AirSent", page_icon="🛰️", layout="wide",
                   initial_sidebar_state="collapsed")
init_state()
st.markdown(CSS, unsafe_allow_html=True)
st.markdown(css_kaca(), unsafe_allow_html=True)
st.markdown(latar_html(), unsafe_allow_html=True)
st.markdown(css_tema(), unsafe_allow_html=True)
store = get_store()

halaman = [
    st.Page(ringkasan, title="Ringkasan", icon=":material/dashboard:", url_path="ringkasan", default=True),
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
    batas = ss.get("seen_seq")
    ss["seen_seq"] = s["seq"]
    if batas is None or not ss.get("pref_notif", True):
        return
    if any(x["seq"] > batas and x["jenis"] == "gerak_mulai" for x in s["events"]):
        st.toast("Ada orang lewat", icon="🚶")


st.fragment(run_every=2)(_notifier)()

with st.container(key="halaman"):   # dibungkus agar bisa diberi animasi masuk tiap pindah halaman
    nav.run()

st.markdown('<div class="footer">AirSent · Kelompok Liminal · SMAN 1 Kota Bogor</div>', unsafe_allow_html=True)
