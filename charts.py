from __future__ import annotations

from datetime import datetime, timedelta

import plotly.graph_objects as go
import streamlit as st

ORANYE = "#f97316"
GRID = "rgba(128,128,128,0.16)"


def hitung(lewat: list[datetime], sekarang: datetime, jumlah: int, per_hari: bool) -> tuple[list[str], list[int]]:
    """Jumlah orang lewat per jam atau per hari, untuk `jumlah` periode terakhir."""
    if per_hari:
        akhir = sekarang.replace(hour=0, minute=0, second=0, microsecond=0)
        langkah, pola = timedelta(days=1), "%d/%m"
    else:
        akhir = sekarang.replace(minute=0, second=0, microsecond=0)
        langkah, pola = timedelta(hours=1), "%d/%m %H:00"
    mulai = [akhir - langkah * i for i in range(jumlah - 1, -1, -1)]
    nilai = [sum(1 for w in lewat if m <= w < m + langkah) for m in mulai]
    return [m.strftime(pola) for m in mulai], nilai


def grafik_lewat(label: list[str], nilai: list[int], judul: str) -> go.Figure:
    try:
        terang = st.context.theme.type == "light"
    except Exception:  # noqa: BLE001
        terang = False
    fig = go.Figure(go.Bar(x=label, y=nilai, marker_color=ORANYE, hovertemplate="%{x}: %{y} kali<extra></extra>"))
    fig.update_layout(title=dict(text=judul, x=0.01), height=320, margin=dict(l=10, r=10, t=50, b=10),
                      template="plotly_white" if terang else "plotly_dark",
                      paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
                      font=dict(color="#31333f" if terang else "#fafafa"), uirevision="tetap",
                      xaxis=dict(type="category", gridcolor=GRID),
                      yaxis=dict(title="Orang lewat", gridcolor=GRID, rangemode="tozero"))
    return fig
