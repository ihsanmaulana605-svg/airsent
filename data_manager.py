"""Fungsi bantu waktu (WIB)."""
from __future__ import annotations

from datetime import datetime
from typing import Optional

import config

BULAN = ["Januari", "Februari", "Maret", "April", "Mei", "Juni", "Juli",
         "Agustus", "September", "Oktober", "November", "Desember"]


def now_wib() -> datetime:
    return datetime.now(config.WIB)


def format_wib(dt: Optional[datetime], dengan_tanggal: bool = True) -> str:
    if dt is None:
        return "-"
    dt = dt.astimezone(config.WIB)
    jam = dt.strftime("%H:%M:%S")
    if not dengan_tanggal:
        return f"{jam} WIB"
    return f"{dt.day} {BULAN[dt.month - 1]} {dt.year}, {jam} WIB"


def teks_usia(detik: Optional[float]) -> str:
    if detik is None:
        return "Belum ada"
    d = int(detik)
    if d < 60:
        return f"{d} detik yang lalu"
    m, s = divmod(d, 60)
    if m < 60:
        return f"{m} menit {s} detik yang lalu"
    j, m = divmod(m, 60)
    return f"{j} jam {m} menit yang lalu"


def teks_durasi(detik: float) -> str:
    d = int(detik)
    h, sisa = divmod(d, 3600)
    m, sc = divmod(sisa, 60)
    if h:
        return f"{h} j {m} m"
    if m:
        return f"{m} m {sc} d"
    return f"{sc} d"
