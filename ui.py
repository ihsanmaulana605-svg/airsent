from __future__ import annotations

import functools
import html
import math
import random

import pandas as pd
import streamlit as st

import config
from data_manager import STATUS_VALID, DataStore, format_wib, teks_usia
from mqtt_client import get_service

WARNA_STATUS = {"AMAN": "#16a34a", "WASPADA": "#d97706", "BAHAYA": "#dc2626"}
WARNA_TONE = {"ok": "#16a34a", "warn": "#d97706", "bad": "#dc2626", "idle": "#64748b", "info": "#0ea5e9"}
RENTANG = {"5 menit": 5, "15 menit": 15, "1 jam": 60, "Semua": None}
TEMA_OPSI = [":material/light_mode: Terang", ":material/computer: Sistem", ":material/dark_mode: Gelap"]

PREF_BAWAAN = {
    "live": True, "pref_tema": ":material/computer: Sistem", "pref_refresh": 1, "pref_titik": 300, "pref_ma": 1,
    "pref_notif": True, "pref_ambang": True, "pref_anim": True,
    "f_status": list(STATUS_VALID), "f_rentang": "Semua", "f_baris": 100, "f_invalid": False,
    "a_rentang": "15 menit",
}

CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Outfit:wght@300;400;500;600;700&display=swap');
/* ============ DASAR ============ */
header[data-testid="stHeader"] {background: transparent !important; pointer-events: none;}
header[data-testid="stHeader"] [data-testid="stToolbar"], header[data-testid="stHeader"] [data-testid="stStatusWidget"] {pointer-events: auto;}
[data-testid="stAppDeployButton"] {display: none !important;}
.block-container {padding-top: 1rem !important; padding-bottom: 3rem; max-width: 1360px;}
[data-testid="stToastContainer"] {top: auto !important; bottom: 1.2rem !important; right: 1.2rem !important;}
html body .stApp {background: #0d1116; isolation: isolate;}
[data-testid="stAppViewContainer"], [data-testid="stMain"], [data-testid="stHeader"] {background: transparent !important;}
/* Streamlit meredupkan elemen selama rerun/refresh fragment -> terlihat berkedip tiap detik. Dimatikan. */
[data-stale="true"], .stale-element, [data-testid="stElementContainer"][data-stale="true"] {opacity: 1 !important; transition: none !important;}
/* satu keluarga huruf untuk seluruh aplikasi (ikon Material dikecualikan agar tidak rusak) */
.stApp, .stApp *:not([data-testid="stIconMaterial"]):not([class*="material-symbols"]):not(code):not(pre) {
  font-family: 'Outfit', 'Source Sans Pro', system-ui, sans-serif !important;}
.stApp {letter-spacing: .005em;}

/* ============ LATAR: LANGIT MALAM, PLANET, ORBIT, PEGUNUNGAN ============ */
.langit {position: fixed; inset: 0; z-index: -1; pointer-events: none; overflow: hidden;
  background:
    radial-gradient(70% 45% at 50% 32%, rgba(214,226,236,.42), transparent 70%),
    radial-gradient(55% 25% at 18% 42%, rgba(190,204,216,.22), transparent 70%),
    radial-gradient(50% 22% at 85% 30%, rgba(190,204,216,.18), transparent 70%),
    linear-gradient(180deg, #3e4955 0%, #66737f 30%, #7d8a95 48%, #4a5560 66%, #161b21 100%);}
.langit::after {content: ""; position: absolute; inset: 0; background: var(--haze);}
.langit > div, .langit > svg {position: absolute; inset: 0; width: 100%; height: 100%;}
.langit svg {display: block;}
.lg-l {will-change: opacity;}
.lg-l.s1 {animation: twinkle 7s ease-in-out infinite;}
.lg-l.s2 {animation: twinkle 9s 2s ease-in-out infinite;}
.lg-l.s3 {animation: twinkle 11s 4s ease-in-out infinite;}
.lg-ring {transform-origin: 800px 380px; animation: putar 140s linear infinite;}
.lg-ring.r2 {animation-duration: 210s; animation-direction: reverse;}
.lg-orbit {stroke-dasharray: 2 5; animation: alir 30s linear infinite;}
.lg-orbit.o2 {animation-duration: 46s; animation-direction: reverse;}
.lg-orbit.o3 {animation-duration: 62s;}
.lg-ombak {animation: ombak 9s ease-in-out infinite alternate;}
@keyframes twinkle {0%, 100% {opacity: 1;} 50% {opacity: .6;}}
@keyframes putar {to {transform: rotate(360deg);}}
@keyframes alir {to {stroke-dashoffset: -280;}}
@keyframes ombak {from {transform: translateX(-14px);} to {transform: translateX(14px);}}

/* ============ KEYFRAMES UI ============ */
@keyframes pulse {0% {box-shadow: 0 0 0 0 var(--pc, rgba(220,38,38,.55));} 70% {box-shadow: 0 0 0 12px rgba(0,0,0,0);}
                  100% {box-shadow: 0 0 0 0 rgba(0,0,0,0);}}
@keyframes fadeUp {from {opacity: 0; transform: translateY(14px) scale(.985);} to {opacity: 1; transform: none;}}
@keyframes fadeIn {from {opacity: 0;} to {opacity: 1;}}
@keyframes grow {from {transform: scaleX(0);} to {transform: scaleX(1);}}
@keyframes ripple {0% {box-shadow: 0 0 0 0 var(--rc);} 100% {box-shadow: 0 0 0 .9em transparent;}}
@keyframes railIn {from {opacity: 0; transform: translateX(-40px) scale(.96);} to {opacity: 1; transform: none;}}
@keyframes dockIn {from {opacity: 0; transform: translateY(40px);} to {opacity: 1; transform: none;}}

/* ============ PERMUKAAN KACA ============ */
.st-key-navbar, .kartu, .ind, .hero, .chip, .log-item, .footer,
[data-testid="stPlotlyChart"], [data-testid="stExpander"] details, [data-baseweb="tab-list"], [data-testid="stToast"] {
  background: var(--g-bg); border: 1px solid var(--g-brd); box-shadow: var(--g-shadow), var(--g-inset);
  -webkit-backdrop-filter: blur(var(--g-blur)) saturate(140%); backdrop-filter: blur(var(--g-blur)) saturate(140%);}

/* panel kaca besar yang membungkus isi halaman (seperti referensi) */
.st-key-halaman {position: relative; padding: 26px 28px 30px; margin-top: .2rem;}
.st-key-halaman::before {content: ""; position: absolute; inset: 0; z-index: -1; border-radius: 34px; pointer-events: none;
  background: linear-gradient(160deg, rgba(255,255,255,.10), transparent 45%), var(--panel-bg); border: 1px solid var(--g-brd);
  box-shadow: 0 40px 90px -40px rgba(0,0,0,.65), var(--g-inset);
  -webkit-backdrop-filter: blur(14px) saturate(120%); backdrop-filter: blur(14px) saturate(120%);}

/* ============ BAR ATAS ============ */
.st-key-navbar {position: sticky; top: .6rem; z-index: 100; margin: 0 0 1rem 0; padding: 10px 14px 10px 10px;
  border-radius: 999px; background: var(--g-bg-strong); overflow: hidden; animation: fadeIn .6s ease both;}
.brand {display: flex; align-items: center; gap: 12px;}
/* rapikan perataan vertikal/horizontal isi bar atas */
.st-key-navbar [data-testid="stMarkdownContainer"], .st-key-navbar [data-testid="stMarkdownContainer"] p {margin: 0 !important;}
.st-key-navbar [data-testid="stColumn"] > div, .st-key-navbar [data-testid="stColumn"] [data-testid="stVerticalBlock"] {justify-content: center;}
.st-key-navbar [data-testid="stHorizontalBlock"] {align-items: center !important;}
.st-key-pref_tema, .st-key-pref_tema > div {display: flex !important; justify-content: flex-end;}
.st-key-live, .st-key-live > div, .st-key-live label {display: flex !important; justify-content: center; align-items: center; margin: 0 !important;}
.brand-logo {width: 40px; height: 40px; border-radius: 50%; display: grid; place-items: center; flex: none; background: #f5f5f4; color: #1c1917;}
.brand-logo svg {width: 24px; height: 24px;}
.brand-t {font-weight: 600; font-size: 1rem; line-height: 1.15; color: var(--txt);}
.brand-s {color: var(--txt-dim); font-size: .74rem;}
.chips {display: flex; gap: 8px; flex-wrap: wrap; align-items: center; justify-content: center;}
.chip {display: inline-flex; align-items: center; gap: 7px; padding: 6px 13px; border-radius: 999px; font-size: .78rem;
  font-weight: 700; white-space: nowrap; color: var(--txt); transition: transform .2s ease, background .2s ease;}
.chip:hover {transform: translateY(-1px); background: var(--g-bg-strong);}
.dot {width: 7px; height: 7px; border-radius: 50%; display: inline-block; --pc: rgba(22,163,74,.5);}
.dot.pulse {animation: pulse 1.8s infinite;}
/* pemilih tema: pil putih untuk yang aktif, seperti tombol Light/Dark di referensi */
.st-key-pref_tema [role="radiogroup"], .st-key-pref_tema > div {background: var(--g-bg); border-radius: 999px; padding: 3px; gap: 2px;}
.st-key-pref_tema button[role="radio"] {border-radius: 999px !important; font-weight: 600; border: none !important;
  background: transparent !important; color: var(--txt) !important; transition: background .3s ease, box-shadow .3s ease, transform .2s ease;}
.st-key-pref_tema button[role="radio"]:hover {background: var(--g-bg-strong) !important;}
.st-key-pref_tema button[aria-checked="true"] {background: #ffffff !important; box-shadow: 0 4px 14px rgba(0,0,0,.2);}
.st-key-pref_tema button[aria-checked="true"], .st-key-pref_tema button[aria-checked="true"] * {color: #1c1917 !important;}
.st-key-pref_tema button[aria-checked="true"] [data-testid="stIconMaterial"] {color: var(--acc) !important;}

/* ============ RAIL MENU KIRI ============ */
.st-key-siderail {position: fixed !important; left: 18px; top: 50%; translate: 0 -50%; z-index: 200;
  width: 70px !important; max-height: calc(100vh - 32px); padding: 11px; gap: 7px !important; border-radius: 40px;
  overflow: hidden; flex-wrap: nowrap !important; background: var(--rail-bg); border: 1px solid rgba(255,255,255,.18);
  box-shadow: 0 24px 60px -20px rgba(0,0,0,.6), inset 0 1px 0 rgba(255,255,255,.2);
  -webkit-backdrop-filter: blur(24px) saturate(140%); backdrop-filter: blur(24px) saturate(140%);
  transition: width .55s cubic-bezier(.34,1.25,.64,1), box-shadow .35s ease, border-radius .4s ease;
  animation: railIn .8s cubic-bezier(.2,.8,.2,1) both;}
.st-key-siderail:hover, .st-key-siderail:focus-within {width: 230px !important; border-radius: 30px;
  box-shadow: 0 30px 70px -20px rgba(0,0,0,.7), inset 0 1px 0 rgba(255,255,255,.25);}
.st-key-siderail > div {width: 100% !important; min-width: 0;}
.st-key-siderail [data-testid="stPageLink"], .st-key-siderail [data-testid="stPageLink"] > div {margin: 0 !important; width: 100%;}
.rail-top, .rail-bot {display: flex; align-items: center; gap: 14px; height: 44px; padding: 0 13px; white-space: nowrap; color: #fff;}
.rail-top {border-bottom: 1px solid rgba(255,255,255,.14); margin-bottom: 3px;}
.rail-bot {justify-content: center; padding: 0; height: 30px; opacity: .8;}
.rail-bot i {width: 9px; height: 9px; border-right: 2px solid #fff; border-bottom: 2px solid #fff; transform: rotate(-45deg);
  transition: transform .5s cubic-bezier(.34,1.56,.64,1);}
.st-key-siderail:hover .rail-bot i {transform: rotate(135deg);}
.rail-burger {position: relative; width: 20px; height: 14px; flex: none;}
.rail-burger i {position: absolute; left: 0; height: 2px; width: 100%; border-radius: 2px; background: #fff;
  transition: transform .45s cubic-bezier(.34,1.56,.64,1), width .3s ease;}
.rail-burger i:nth-child(1) {top: 0;} .rail-burger i:nth-child(2) {top: 6px; width: 70%;} .rail-burger i:nth-child(3) {top: 12px;}
.st-key-siderail:hover .rail-burger i:nth-child(1) {width: 60%; transform: translate(-1px, 3px) rotate(-40deg);}
.st-key-siderail:hover .rail-burger i:nth-child(2) {width: 100%;}
.st-key-siderail:hover .rail-burger i:nth-child(3) {width: 60%; transform: translate(-1px, -3px) rotate(40deg);}
.rail-name {font-weight: 700; letter-spacing: .16em; font-size: .74rem; opacity: 0; transform: translateX(-12px);
  transition: opacity .25s ease, transform .4s cubic-bezier(.2,.8,.2,1);}
.st-key-siderail:hover .rail-name, .st-key-siderail:focus-within .rail-name {opacity: .85; transform: none; transition-delay: .05s;}
.st-key-siderail [data-testid="stPageLink"] a {width: 100% !important; max-width: none !important; justify-content: flex-start;}
.st-key-siderail a {position: relative; overflow: hidden; display: flex !important; align-items: center; gap: 14px;
  height: 46px; padding: 0 12px !important; border-radius: 999px !important; white-space: nowrap; border: 1px solid transparent;
  color: #fff !important; transition: background .25s ease, box-shadow .25s ease, transform .3s cubic-bezier(.2,.8,.2,1);}
.st-key-siderail a, .st-key-siderail a * {color: #fff !important;}
.st-key-siderail a:hover {background: rgba(255,255,255,.16) !important; transform: translateX(3px);}
.st-key-siderail a [data-testid="stIconMaterial"] {font-size: 21px !important; flex: none;
  transition: transform .45s cubic-bezier(.34,1.56,.64,1), color .25s ease;}
.st-key-siderail a p {margin: 0 !important; font-weight: 600; opacity: 0; transform: translateX(-14px);
  transition: opacity .2s ease, transform .4s cubic-bezier(.2,.8,.2,1);}
.st-key-siderail:hover a p, .st-key-siderail:focus-within a p {opacity: 1; transform: none;}
.st-key-siderail:hover > div:nth-child(2) a p {transition-delay: .06s;} .st-key-siderail:hover > div:nth-child(3) a p {transition-delay: .10s;}
.st-key-siderail:hover > div:nth-child(4) a p {transition-delay: .14s;} .st-key-siderail:hover > div:nth-child(5) a p {transition-delay: .18s;}
.st-key-siderail:hover > div:nth-child(6) a p {transition-delay: .22s;} .st-key-siderail:hover > div:nth-child(7) a p {transition-delay: .26s;}
/* animasi klik: mengecil + riak tipis menyebar dari tengah */
.st-key-siderail a::after {content: ""; position: absolute; inset: 0; border-radius: inherit; pointer-events: none; opacity: 0;
  background: radial-gradient(circle, rgba(255,255,255,.35) 10%, transparent 10.5%) center / 1500% 1500% no-repeat;
  transition: background-size .7s ease, opacity 1s ease;}
.st-key-siderail a:active::after {background-size: 0% 0%; opacity: 1; transition: 0s;}
.st-key-siderail a:active {transform: scale(.95) !important; transition-duration: .08s;}
@media (min-width: 641px) {.block-container {padding-left: 112px !important; padding-right: 112px !important;}}
@media (min-width: 1700px) {.block-container {padding-left: 1rem !important; padding-right: 1rem !important;}}
@media (max-width: 640px) {
  .st-key-siderail, .st-key-siderail:hover {top: auto; bottom: 12px; left: 50%; translate: -50% 0; width: auto !important;
    max-width: calc(100vw - 24px); flex-direction: row !important; padding: 7px; border-radius: 999px; animation-name: dockIn;}
  .st-key-siderail > div {width: auto !important;}
  .st-key-siderail > div:first-child, .st-key-siderail > div:last-child {display: none;}
  .st-key-siderail a {height: 44px; padding: 0 11px !important;} .st-key-siderail a p {display: none;}
  .st-key-siderail a:hover {transform: translateY(-3px);}
  .block-container {padding-bottom: 6.5rem !important;}
  .st-key-halaman {padding: 16px 14px 20px;} .st-key-halaman::before {border-radius: 24px;}
  .st-key-navbar {border-radius: 26px;}
  [data-testid="stToastContainer"] {bottom: 5.5rem !important;}
}

/* ============ JUDUL ============ */
.judul {font-size: 2rem !important; font-weight: 600; letter-spacing: -.02em; margin: 0; line-height: 1.2; color: var(--txt);}
.sub {color: var(--txt-dim); margin: .15rem 0 .9rem 0;}
.stMain h3 {font-weight: 700 !important; letter-spacing: -.01em;}

/* ============ GRID & KARTU ============ */
.grid {display: grid; gap: 14px; align-items: stretch;}
.grid4 {grid-template-columns: repeat(4, minmax(0, 1fr));}
.grid3 {grid-template-columns: repeat(3, minmax(0, 1fr));}
.grid2 {grid-template-columns: repeat(2, minmax(0, 1fr));}
@media (max-width: 1000px) {.grid4 {grid-template-columns: repeat(2, minmax(0, 1fr));}}
@media (max-width: 640px) {.grid4, .grid3, .grid2 {grid-template-columns: 1fr;} .brand-s {display: none;}}
.kartu {--ak: rgba(128,128,128,.4); position: relative; overflow: hidden; border-radius: 24px; padding: 16px 18px;
  transition: transform .35s cubic-bezier(.2,.8,.2,1), box-shadow .35s ease, background .35s ease;}
.kartu:hover {transform: translateY(-2px); background: var(--g-bg-strong);}
.k-head {display: flex; align-items: center; gap: 10px; margin-bottom: 6px;}
.k-judul {color: var(--txt-dim); font-size: .78rem; font-weight: 500;}
.k-nilai {font-size: 2.1rem; font-weight: 500; line-height: 1.15; margin: 4px 0; font-variant-numeric: tabular-nums; letter-spacing: -.01em;
  transition: color .5s ease;}
.k-sub {color: var(--txt-dim); font-size: .84rem;}
.bar {background: var(--g-bg-strong); border-radius: 999px; height: 6px; margin: 10px 0 6px 0; overflow: hidden;}
.bar > div {--bw: #f97316; position: relative; height: 100%; border-radius: 999px; transform-origin: left;
  background: var(--bw);
  transition: width .9s cubic-bezier(.2,.8,.2,1), background .5s ease;;}
.badge {display: inline-block; padding: 2px 10px; border-radius: 6px; font-weight: 600; font-size: .74rem; letter-spacing: .02em;
  border: 0 !important;}
.ind {border-radius: 20px; padding: 13px 15px; transition: transform .3s cubic-bezier(.2,.8,.2,1), background .3s ease;}
.ind:hover {transform: translateY(-3px); background: var(--g-bg-strong);}
.ind-l {color: var(--txt-dim); font-size: .76rem; font-weight: 600; margin-bottom: 7px;}

/* ============ HERO STATUS ============ */
.hero {--hw: #64748b; --pc: rgba(220,38,38,.5); position: relative; border-radius: 20px; padding: 18px 22px 18px 24px; margin-bottom: 14px;
  border-left: 4px solid var(--hw) !important; transition: border-color .6s ease;}
.hero.alarm {animation: pulse 1.6s infinite;}
.hdot {--rc: color-mix(in srgb, var(--hw) 70%, transparent); display: inline-block; border-radius: 50%;
  margin-right: .5em; vertical-align: .05em; width: .55em; height: .55em;}
.hero.alarm .hdot {animation: ripple 1.6s ease-out infinite;}
.hero-t {font-size: 1.45rem; font-weight: 700; letter-spacing: -.01em; line-height: 1.25;}
.hero-s {color: var(--txt-dim); margin-top: 2px;}

/* ============ LOG PERUBAHAN STATUS ============ */
.log-list {display: flex; flex-direction: column; gap: 8px;}
.log-item {--lw: #64748b; display: flex; align-items: center; gap: 12px; padding: 10px 16px; border-radius: 999px;
  transition: transform .25s ease, background .25s ease;}
.log-item:hover {transform: translateX(4px); background: var(--g-bg-strong);}
.log-dot {width: 10px; height: 10px; border-radius: 50%; flex: none; background: var(--lw); box-shadow: 0 0 0 4px color-mix(in srgb, var(--lw) 25%, transparent);}
.log-t {font-weight: 700;} .log-w {color: var(--txt-dim); font-size: .84rem; margin-left: auto; white-space: nowrap;}

/* ============ KOMPONEN STREAMLIT ============ */
[data-testid="stPlotlyChart"] {border-radius: 24px; overflow: hidden;
  transition: box-shadow .3s ease, background .3s ease;}
[data-testid="stPlotlyChart"]:hover {background: var(--g-bg-strong);}
[data-testid="stPlotlyChart"] .modebar {background: transparent !important;}
[data-testid="stDataFrame"] {border-radius: 16px; overflow: hidden; border: 1px solid var(--g-brd); box-shadow: var(--g-shadow);}
[data-testid="stExpander"] details {border-radius: 20px !important; overflow: hidden; transition: background .3s ease;}
[data-testid="stExpander"] details:hover {background: var(--g-bg-strong);}
[data-testid="stExpander"] details[open] > div {animation: fadeIn .35s ease both;}
[data-baseweb="tab-list"] {gap: 4px; padding: 5px; border-radius: 999px; width: fit-content; max-width: 100%;}
[data-baseweb="tab-list"] button[role="tab"] {border-radius: 999px; padding: 6px 16px !important; transition: background .25s ease;}
[data-baseweb="tab-list"] button[role="tab"]:hover {background: var(--g-bg-strong);}
[data-baseweb="tab-list"] button[aria-selected="true"] {background: #fff; box-shadow: 0 4px 12px rgba(0,0,0,.18);}
[data-baseweb="tab-list"] button[aria-selected="true"] * {color: #1c1917 !important;}
[data-baseweb="tab-highlight"], [data-baseweb="tab-border"] {display: none;}
[data-baseweb="tab-panel"] {animation: fadeIn .4s ease both;}
[data-testid="stAlert"] > div {border-radius: 18px; -webkit-backdrop-filter: blur(var(--g-blur)); backdrop-filter: blur(var(--g-blur));
  border: 1px solid var(--g-brd);}
[data-baseweb="select"] > div, [data-baseweb="input"] {background: var(--g-bg) !important; border-color: var(--g-brd) !important;
  border-radius: 14px !important; -webkit-backdrop-filter: blur(10px); backdrop-filter: blur(10px);}
[data-testid^="stBaseButton-secondary"] {background: var(--g-bg) !important; border: 1px solid var(--g-brd) !important; border-radius: 999px !important;
  -webkit-backdrop-filter: blur(10px); backdrop-filter: blur(10px);
  transition: transform .2s cubic-bezier(.2,.8,.2,1), box-shadow .2s ease, background .2s ease !important;}
[data-testid^="stBaseButton-secondary"]:hover {transform: translateY(-2px); background: var(--g-bg-strong) !important;
  box-shadow: 0 10px 24px -10px rgba(249,115,22,.6);}
[data-testid^="stBaseButton-secondary"]:active {transform: scale(.96);}
[data-testid="stToast"] {border-radius: 20px !important; background: var(--g-bg-strong) !important;}
.footer {color: var(--txt); opacity: .75; text-align: center; font-size: .8rem; margin: 2rem auto 0; width: fit-content; padding: 7px 18px;
  border-radius: 999px; animation: fadeIn 1s .4s ease both;}
::-webkit-scrollbar {width: 10px; height: 10px;}
::-webkit-scrollbar-thumb {background: rgba(255,255,255,.35); border-radius: 999px; border: 2px solid transparent; background-clip: padding-box;}
::-webkit-scrollbar-track {background: transparent;}

@media (max-width: 640px) {:root {--g-blur: 10px !important;}}
@media (prefers-reduced-motion: reduce) {
  *, *::before, *::after {animation-duration: .01ms !important; animation-iteration-count: 1 !important; transition-duration: .01ms !important;}
}
</style>
"""

_TOKEN = {
    # kaca berasap untuk tema gelap
    "dark": ("--g-bg: rgba(255,255,255,.10); --g-bg-strong: rgba(255,255,255,.17); --g-brd: rgba(255,255,255,.18);"
             "--g-shadow: 0 14px 40px -16px rgba(0,0,0,.6); --g-inset: inset 0 1px 0 rgba(255,255,255,.18); --g-blur: 22px;"
             "--panel-bg: rgba(24,28,34,.22); --rail-bg: rgba(12,14,18,.45); --haze: rgba(8,10,14,.18);"
             "--txt: #f5f5f4; --txt-dim: rgba(245,245,244,.66); --acc: #f97316;"),
    # kaca putih susu ala referensi untuk tema terang
    "light": ("--g-bg: rgba(255,255,255,.46); --g-bg-strong: rgba(255,255,255,.68); --g-brd: rgba(255,255,255,.62);"
              "--g-shadow: 0 14px 36px -18px rgba(30,25,20,.4); --g-inset: inset 0 1px 0 rgba(255,255,255,.9); --g-blur: 22px;"
              "--panel-bg: rgba(244,240,234,.34); --rail-bg: rgba(48,44,40,.40); --haze: rgba(255,255,255,.04);"
              "--txt: #1c1917; --txt-dim: rgba(28,25,23,.62); --acc: #f97316;"),
}

_TANPA_ANIMASI = ("*, *::before, *::after {animation: none !important; transition: none !important;}"
                  ".hero.alarm {animation: pulse 1.6s infinite !important;} .dot.pulse {animation: pulse 1.8s infinite !important;}"
                  "")


def _tema_dasar() -> str | None:
    """Tema yang sedang dipakai Streamlit (light/dark), atau None bila belum diketahui."""
    try:
        t = st.context.theme.type
        return t if t in ("light", "dark") else None
    except Exception:  # noqa: BLE001
        return None


def css_kaca() -> str:
    """Token warna efek kaca, mengikuti tema DASAR Streamlit (sebelum filter invert diterapkan).

    Bila tema dasar belum diketahui, dipakai media query prefers-color-scheme.
    Juga mematikan animasi bila preferensi 'Animasi & efek gerak' dimatikan.
    """
    dasar = _tema_dasar()
    if dasar:
        token = f":root {{{_TOKEN[dasar]}}}"
    else:
        token = (f":root {{{_TOKEN['dark']}}}"
                 f"@media (prefers-color-scheme: light) {{:root {{{_TOKEN['light']}}}}}")
    extra = "" if st.session_state.get("pref_anim", True) else _TANPA_ANIMASI
    return f"<style>{token}{extra}</style>"


def _bintang(rng: random.Random, n: int, y_maks: float) -> str:
    out = []
    for _ in range(n):
        x, y = rng.uniform(0, 1600), rng.uniform(0, y_maks) ** 1.15 / y_maks ** .15
        r = rng.choice((.6, .7, .8, .9, 1.0, 1.2, 1.5))
        out.append(f'<circle cx="{x:.0f}" cy="{y:.0f}" r="{r}" fill="#fff" opacity="{rng.uniform(.45, 1):.2f}"/>')
    return "".join(out)


def _debu(rng: random.Random, n: int, y_maks: float) -> str:
    """Debu bintang: titik sangat kecil dan samar, statis (memberi kesan langit yang dalam)."""
    return "".join(f'<circle cx="{rng.uniform(0, 1600):.0f}" cy="{rng.uniform(0, y_maks):.0f}" r=".45" fill="#fff" '
                   f'opacity="{rng.uniform(.15, .45):.2f}"/>' for _ in range(n))


def _buih(rng: random.Random, y0: float, y1: float, baris: int) -> str:
    """Buih ombak: beberapa baris gelombang yang berliku dan terputus-putus. Jarak antarbaris melebar ke depan
    (perspektif), garis makin tebal dan terang semakin dekat ke penonton."""
    out = []
    for b in range(baris):
        t = (b / (baris - 1)) ** 1.6                       # 0 = jauh, 1 = dekat
        y = y0 + (y1 - y0) * t
        amp, gel = 1.5 + t * 7, rng.uniform(140, 220) * (0.7 + t)
        fase = rng.uniform(0, 6.3)
        titik = []
        x = -40.0
        while x <= 1640:
            dy = amp * math.sin(x / gel * 6.283 + fase) + rng.uniform(-1, 1) * (0.5 + t * 2)
            titik.append(f"{x:.0f},{y + dy:.1f}")
            x += 18
        gores = rng.uniform(30, 90) * (0.6 + t)
        celah = rng.uniform(25, 120) * (0.6 + t)
        out.append(f'<polyline points="{" ".join(titik)}" fill="none" stroke="#eef3f7" stroke-linecap="round" '
                   f'stroke-linejoin="round" stroke-opacity="{.08 + t * .30:.2f}" stroke-width="{1 + t * 3.2:.1f}" '
                   f'stroke-dasharray="{gores:.0f} {celah:.0f}" stroke-dashoffset="{rng.uniform(0, 300):.0f}"/>')
    return "".join(out)


def _tinggi(rng: random.Random, amp: float, kasar: float, langkah: int = 8) -> list[float]:
    """Profil punggung gunung dengan midpoint displacement (lebih alami daripada poligon buatan tangan)."""
    n = 2 ** langkah
    h = [0.0] * (n + 1)
    h[0], h[n] = rng.uniform(-.3, .3) * amp, rng.uniform(-.3, .3) * amp
    jarak, a = n, amp
    while jarak > 1:
        for i in range(jarak // 2, n, jarak):
            h[i] = (h[i - jarak // 2] + h[i + jarak // 2]) / 2 + rng.uniform(-a, a)
        jarak //= 2
        a *= kasar
    return [abs(v) * (1.0 if v > 0 else .35) for v in h]


def _path(y: float, h: list[float]) -> str:
    n = len(h) - 1
    return "M0 1000 " + " ".join(f"L{i * 1600 / n:.0f} {y - v:.0f}" for i, v in enumerate(h)) + " L1600 1000 Z"


def _gunung(rng: random.Random, y: float, amp: float, kasar: float, warna: str, salju: float) -> str:
    """Satu lapis gunung. Salju = lapisan terang di atas, lalu batuan digambar sedikit lebih rendah di atasnya,
    sehingga yang terlihat adalah tudung salju yang mengikuti kontur puncak (lebih tebal di puncak tertinggi)."""
    h = _tinggi(rng, amp, kasar)
    puncak = max(h) or 1
    if not salju:
        return f'<path d="{_path(y, h)}" fill="{warna}"/>'
    # variasi ketebalan salju dihaluskan (rata-rata bergerak) agar tepinya tidak bergerigi
    acak = [rng.uniform(.35, 1.3) for _ in h]
    halus = [sum(acak[max(0, i - 6):i + 7]) / len(acak[max(0, i - 6):i + 7]) for i in range(len(acak))]
    batu = [v - salju * max(0.0, v / puncak - .45) ** 1.2 * k for v, k in zip(h, halus)]
    return (f'<path d="{_path(y, h)}" fill="url(#lgSalju)"/>'
            f'<path d="{_path(y, batu)}" fill="{warna}"/>')


def _svg(isi: str, defs: str = "") -> str:
    return (f'<svg viewBox="0 0 1600 1000" preserveAspectRatio="xMidYMid slice" xmlns="http://www.w3.org/2000/svg">'
            f'<defs>{defs}</defs>{isi}</svg>')


@functools.lru_cache(maxsize=1)
def latar_html() -> str:
    """Latar animasi: langit malam berkabut, bintang berkelip, orbit, planet gelap, pegunungan bersalju, dan laut.

    Dibuat sebagai beberapa lapisan SVG yang ditumpuk agar bagian yang beranimasi (bintang, orbit) terpisah dari
    bagian statis. Semua dalam satu baris tanpa baris kosong agar tidak dipotong parser Markdown.
    """
    rng = random.Random(7)
    lapis_bintang = (f'<div>{_svg(_debu(rng, 520, 700))}</div>'
                     + "".join(f'<div class="lg-l s{i}">{_svg(_bintang(rng, 95, 760))}</div>' for i in (1, 2, 3)))
    cx, cy = 800, 380
    orbit_belakang = "".join(
        f'<ellipse class="lg-orbit o{k}" cx="{cx}" cy="{cy}" rx="{rx}" ry="{ry}" fill="none" stroke="#fff" '
        f'stroke-opacity="{op}" stroke-width="{w}" stroke-linecap="round" transform="rotate({rot} {cx} {cy})"/>'
        for k, rx, ry, rot, op, w in ((1, 980, 210, -11, .55, 1.6), (2, 1250, 330, -15, .35, 1.2), (3, 760, 120, -7, .3, 1.1)))
    cincin = (f'<circle class="lg-ring" cx="{cx}" cy="{cy}" r="250" fill="none" stroke="#fff" stroke-opacity=".75" '
              f'stroke-width="2.6" stroke-linecap="round" stroke-dasharray="0.1 9"/>'
              f'<circle class="lg-ring r2" cx="{cx}" cy="{cy}" r="292" fill="none" stroke="#fff" stroke-opacity=".4" '
              f'stroke-width="2" stroke-linecap="round" stroke-dasharray="0.1 16"/>')
    defs_planet = (f'<clipPath id="lgC"><circle cx="{cx}" cy="{cy}" r="170"/></clipPath>'
                   '<radialGradient id="lgP" cx="38%" cy="32%" r="75%"><stop offset="0" stop-color="#1e2836"/>'
                   '<stop offset=".65" stop-color="#0b0f16"/><stop offset="1" stop-color="#04060a"/></radialGradient>'
                   '<radialGradient id="lgG"><stop offset=".55" stop-color="#e6eef5" stop-opacity=".0"/>'
                   '<stop offset=".62" stop-color="#e6eef5" stop-opacity=".18"/><stop offset="1" stop-color="#e6eef5" stop-opacity="0"/></radialGradient>'
                   '<linearGradient id="lgR1" x1="0" y1="400" x2="0" y2="860" gradientUnits="userSpaceOnUse">'
                   '<stop offset="0" stop-color="#7c8892"/><stop offset="1" stop-color="#46505a"/></linearGradient>'
                   '<linearGradient id="lgR2" x1="0" y1="420" x2="0" y2="880" gradientUnits="userSpaceOnUse">'
                   '<stop offset="0" stop-color="#2f363e"/><stop offset=".6" stop-color="#1f252b"/><stop offset="1" stop-color="#14181d"/></linearGradient>'
                   '<linearGradient id="lgR3" x1="0" y1="700" x2="0" y2="900" gradientUnits="userSpaceOnUse">'
                   '<stop offset="0" stop-color="#1a1e23"/><stop offset="1" stop-color="#0c0f12"/></linearGradient>'
                   '<linearGradient id="lgSalju" x1="0" y1="380" x2="0" y2="820" gradientUnits="userSpaceOnUse">'
                   '<stop offset="0" stop-color="#e3e9ee"/><stop offset="1" stop-color="#8b98a3"/></linearGradient>'
                   '<linearGradient id="lgF" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#aab5bf" stop-opacity="0"/>'
                   '<stop offset=".55" stop-color="#aab5bf" stop-opacity=".28"/><stop offset="1" stop-color="#aab5bf" stop-opacity="0"/></linearGradient>'
                   '<radialGradient id="lgK"><stop offset="0" stop-color="#dfe7ee" stop-opacity=".35"/>'
                   '<stop offset="1" stop-color="#dfe7ee" stop-opacity="0"/></radialGradient>'
                   '<linearGradient id="lgS" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#3a444f"/>'
                   '<stop offset=".35" stop-color="#1a1f26"/><stop offset="1" stop-color="#07090c"/></linearGradient>')
    bintik = "".join(f'<circle cx="{cx + rng.uniform(-150, 150):.0f}" cy="{cy + rng.uniform(-150, 150):.0f}" r="{rng.choice((.6, .8, 1))}" '
                     f'fill="#fff" opacity="{rng.uniform(.2, .6):.2f}"/>' for _ in range(28))
    planet = (f'<g class="lg-planet"><circle cx="{cx}" cy="{cy}" r="240" fill="url(#lgG)"/>'
              f'<circle cx="{cx}" cy="{cy}" r="172" fill="url(#lgP)"/>'
              f'<g clip-path="url(#lgC)">{bintik}</g>'
              f'<circle cx="{cx}" cy="{cy}" r="172" fill="none" stroke="#cfd9e3" stroke-opacity=".10" stroke-width="2"/></g>')
    orbit_depan = (f'<path class="lg-orbit" d="M -100 640 Q {cx} 330 1700 300" fill="none" stroke="#fff" stroke-opacity=".6" '
                   'stroke-width="1.6" stroke-linecap="round"/>')
    gunung = (_gunung(rng, 700, 300, .6, "url(#lgR1)", 40)
              + '<rect x="0" y="640" width="1600" height="200" fill="url(#lgF)"/>'
              + _gunung(rng, 800, 330, .62, "url(#lgR2)", 75)
              + '<rect x="0" y="770" width="1600" height="120" fill="url(#lgF)" opacity=".6"/>'
              + _gunung(rng, 850, 100, .55, "url(#lgR3)", 0))
    # kabut tipis memanjang di langit
    kabut = "".join(f'<ellipse cx="{x}" cy="{y}" rx="{rx}" ry="{ry}" fill="url(#lgK)" opacity="{o}"/>'
                    for x, y, rx, ry, o in ((300, 470, 520, 40, .5), (1250, 420, 600, 34, .45), (820, 560, 760, 46, .5), (180, 250, 420, 22, .25)))
    laut = ('<rect x="0" y="840" width="1600" height="160" fill="url(#lgS)"/>'
            # pantulan cahaya planet di air, bergeser pelan
            f'<g class="lg-ombak"><ellipse cx="{cx}" cy="880" rx="260" ry="10" fill="#dfe7ee" opacity=".10"/>'
            f'<ellipse cx="{cx + 40}" cy="912" rx="170" ry="6" fill="#dfe7ee" opacity=".07"/>'
            f'{_buih(rng, 876, 995, 9)}</g>')
    return ('<div class="langit" aria-hidden="true">' + lapis_bintang
            + _svg(kabut + orbit_belakang + cincin, defs_planet) + _svg(planet + orbit_depan + gunung + laut, defs_planet)
            + '</div>')


def css_tema() -> str:
    """Tema Terang/Gelap/Sistem milik aplikasi, tidak bergantung pada menu Settings Streamlit.

    Bila pilihan berbeda dari tema dasar Streamlit, seluruh aplikasi (termasuk grafik, tabel, dan popup)
    dibalik dengan filter invert + hue-rotate (popup/tooltip/toast yang berada di luar .stApp ikut difilter). Latar dasar dipilih agar hasilnya tidak hitam/putih murni.
    """
    pilihan = st.session_state.get("pref_tema", PREF_BAWAAN["pref_tema"])
    target = {TEMA_OPSI[0]: "light", TEMA_OPSI[2]: "dark"}.get(pilihan)
    dasar = _tema_dasar()
    if target is None or dasar is None or target == dasar:
        return ""
    filt = "invert(1) hue-rotate(180deg)"
    if dasar == "light":   # -> gelap: #e7eefc dibalik+diputar warna menjadi navy #0b1220
        latar_app, latar_body = "#e7eefc", "#0b1220"
    else:                  # -> terang: #080a0e menjadi #f3f5f9
        latar_app, latar_body = "#080a0e", "#f3f5f9"
    return (f"<style>html, body {{background: {latar_body} !important;}}"
            f".stApp {{filter: {filt}; background: {latar_app} !important;}}"
            f".langit {{filter: {filt};}}"   # dibalik lagi supaya latar tetap seperti aslinya
            f"div[role='tooltip'], [data-testid='stSelectboxVirtualDropdown'], [data-testid='stToast'] {{filter: {filt};}}</style>")


@st.cache_resource(show_spinner=False)
def get_store() -> DataStore:
    store, _ = get_service()  # satu koneksi MQTT untuk seluruh sesi/rerun
    return store


def init_state() -> None:
    """Isi default dan jaga agar nilai widget tidak hilang saat pindah halaman."""
    for k, v in PREF_BAWAAN.items():
        st.session_state.setdefault(k, v)
        st.session_state[k] = st.session_state[k]


def reset_pref() -> None:
    for k, v in PREF_BAWAAN.items():
        st.session_state[k] = v


def live(func) -> None:
    """Jalankan `func` sebagai fragment yang menyegarkan diri (atau statis saat dijeda)."""
    aktif = st.session_state.get("live", True)
    interval = float(st.session_state.get("pref_refresh", config.REFRESH_SECONDS))
    st.fragment(run_every=interval if aktif else None)(func)()


def esc(x) -> str:
    return html.escape(str(x))


def angka(x, desimal=1, satuan="") -> str:
    if x is None or pd.isna(x):
        return "Tidak tersedia"
    return f"{x:.{desimal}f}".replace(".", ",") + satuan


def badge(teks: str, tone: str) -> str:
    w = WARNA_TONE[tone]
    return f'<span class="badge" style="color:{w};border-color:{w};background:{w}22">{esc(teks)}</span>'


def kartu(judul, nilai, sub="", warna="inherit", bar=None, aksen=None) -> str:
    b = ""
    if bar is not None:
        b = f'<div class="bar"><div style="width:{max(0, min(100, bar))}%;--bw:{warna}"></div></div>'
    ak = aksen or (warna if warna != "inherit" else "rgba(128,128,128,.4)")
    ik = ""   # ikon dihapus: emoji membuat tampilan terkesan template
    return (f'<div class="kartu" style="--ak:{ak}"><div class="k-head">{ik}<div class="k-judul">{esc(judul)}</div></div>'
            f'<div class="k-nilai" style="color:{warna}">{esc(nilai)}</div>{b}<div class="k-sub">{sub}</div></div>')


def indikator(label, teks, tone, catatan="") -> str:
    return (f'<div class="ind"><div class="ind-l">{esc(label)}</div>{badge(teks, tone)}'
            f'<div class="k-sub" style="margin-top:6px">{catatan}</div></div>')


def grid(items: list[str], kolom: int = 4) -> None:
    """Tampilkan kartu dalam grid CSS (tinggi sama, otomatis 2 kolom di layar sedang, 1 di ponsel)."""
    st.markdown(f'<div class="grid grid{kolom}">{"".join(items)}</div>', unsafe_allow_html=True)


def judul_halaman(judul: str, sub: str) -> None:
    st.markdown(f'<div class="judul">{esc(judul)}</div><div class="sub">{esc(sub)}</div>', unsafe_allow_html=True)


def data_basi(s: dict) -> bool:
    """True bila nilai terakhir tidak bisa dianggap kondisi saat ini."""
    return (s["kesegaran"] != "DATA TERKINI") or s["device_status"] == "offline" or not s["mqtt_connected"]


def status_esp(s: dict) -> tuple[str, str, str]:
    """(teks, tone, catatan) status perangkat ESP32 — terpisah dari status broker."""
    ds, dt = s["device_status"], s["device_status_time"]
    cat = f"Status diterima: {esc(format_wib(dt))}" if dt else "Belum ada pesan status"
    if not s["mqtt_connected"]:
        return "TIDAK DIKETAHUI", "idle", "Dashboard tidak terhubung ke broker"
    if ds is None:
        return "BELUM ADA STATUS", "idle", cat
    if ds == "offline":
        return "OFFLINE", "bad", cat
    if s["usia"] is None or s["usia"] > config.DEVICE_STALE_SECONDS:
        return "ONLINE (DATA TIDAK MASUK)", "warn", cat + "<br>Status retained bisa kedaluwarsa atau dari perangkat lain."
    return "ONLINE", "ok", cat


def _chip(teks: str, tone: str, pulse: bool = False) -> str:
    w = WARNA_TONE[tone]
    return (f'<span class="chip"><i class="dot{" pulse" if pulse else ""}" style="background:{w};--pc:{w}88"></i>'
            f'{esc(teks)}</span>')


def render_navbar(store: DataStore) -> None:
    """Bar atas: merek, status ringkas langsung, pemilih tema, dan tombol live. Menu ada di rail kiri."""
    with st.container(key="navbar"):
        c1, c2, c3, c4 = st.columns([3.1, 4.2, 3.3, 1.1], vertical_alignment="center", gap="small")
        c1.markdown('<div class="brand"><div class="brand-logo"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" '
                    'stroke-width="1.6"><circle cx="12" cy="12" r="5.2" fill="currentColor" stroke="none"/>'
                    '<ellipse cx="12" cy="12" rx="10.5" ry="3.6" transform="rotate(-18 12 12)"/></svg></div><div>'
                    '<div class="brand-t">Smart Air Sentinel</div>'
                    '<div class="brand-s">Real-Time Air Quality Monitoring</div></div></div>', unsafe_allow_html=True)

        def _chips() -> None:
            s = store.snapshot()
            r = s["last_record"]
            teks_esp, tone_esp, _ = status_esp(s)
            chips = []
            if r is not None:
                tone = {"AMAN": "ok", "WASPADA": "warn", "BAHAYA": "bad"}[r["status"]]
                chips.append(_chip(f"{r['status']} · {r['asap']:g}%", tone, pulse=r["status"] == "BAHAYA"))
            else:
                chips.append(_chip("MENUNGGU DATA", "idle"))
            chips.append(_chip("MQTT", "ok" if s["mqtt_connected"] else "bad"))
            chips.append(_chip("ESP32 " + teks_esp.split(" ")[0], tone_esp))
            st.markdown(f'<div class="chips">{"".join(chips)}</div>', unsafe_allow_html=True)

        with c2:
            live(_chips)
        with c3:
            st.segmented_control("Tema", TEMA_OPSI, key="pref_tema", required=True, label_visibility="collapsed")
        with c4:
            st.toggle("Live", key="live", help="Matikan untuk menjeda semua tampilan.")


def render_siderail(halaman: list, aktif: int = 0) -> None:
    """Menu vertikal di kiri (dock bawah di ponsel). Melebar dengan animasi slide saat disorot kursor.

    Nama keyframes diberi akhiran indeks halaman aktif. Saat pindah halaman nama animasinya berubah,
    sehingga browser memutar ulang animasi masuk halaman + "pop" item aktif. Saat refresh data
    (fragment) halaman tidak berubah, jadi animasinya tidak terulang.
    """
    n = aktif
    sel = f".st-key-siderail > div:nth-child({aktif + 2}) a"   # anak ke-1 = kepala rail
    gaya = (
        f"@keyframes navPop{n} {{0% {{transform: scale(.55);}} 55% {{transform: scale(1.1);}} 100% {{transform: none;}}}}"
        f"@keyframes pageIn{n} {{from {{opacity: 0; transform: translateY(22px);}} to {{opacity: 1; transform: none;}}}}"
        f"{sel} {{background: #ffffff !important; border-color: #fff;"
        " box-shadow: 0 6px 16px -6px rgba(0,0,0,.45);"
        f" animation: navPop{n} .6s cubic-bezier(.34,1.56,.64,1) both;}}"
        f"{sel}:hover {{background: #ffffff !important;}}"
        f"{sel}, {sel} * {{color: #1c1917 !important;}}"
        f"{sel} [data-testid='stIconMaterial'] {{color: #f97316 !important;}}"
        f".st-key-halaman {{animation: pageIn{n} .6s cubic-bezier(.2,.8,.2,1) both;}}"
    )
    with st.container(key="siderail"):
        st.markdown(f'<style>{gaya}</style><div class="rail-top"><span class="rail-burger"><i></i><i></i><i></i></span>'
                    '<span class="rail-name">MENU</span></div>', unsafe_allow_html=True)
        for p in halaman:
            st.page_link(p)
        st.markdown('<div class="rail-bot"><i></i></div>', unsafe_allow_html=True)


def render_waktu(s: dict) -> None:
    mqtt_b = badge("MQTT TERHUBUNG", "ok") if s["mqtt_connected"] else badge("MQTT TERPUTUS", "bad")
    kes = {"DATA TERKINI": "ok", "DATA TERLAMBAT": "warn", "TIDAK ADA DATA": "idle"}[s["kesegaran"]]
    jeda = badge("DIJEDA", "warn") if not st.session_state.get("live", True) else ""
    if s["last_data_time"] is None:
        info = "<b>Terakhir diperbarui:</b> belum ada data sensor yang diterima"
    else:
        info = (f"<b>Terakhir diperbarui:</b> {esc(format_wib(s['last_data_time']))} "
                f"<span style='opacity:.7'>· data diterima {esc(teks_usia(s['usia']))}</span>")
    st.markdown(f"{mqtt_b} &nbsp;{badge(s['kesegaran'], kes)} &nbsp;{jeda}<div style='margin:8px 0 2px 0'>{info}</div>",
                unsafe_allow_html=True)
    if not s["mqtt_connected"] and s["mqtt_error"]:
        st.error(f"Tidak terhubung ke broker: {s['mqtt_error']}. Mencoba menyambung ulang otomatis…")


def render_hero(s: dict) -> None:
    r = s["last_record"]
    alarm = False
    if r is None:
        w, judul, sub = WARNA_TONE["idle"], "MENUNGGU DATA", "Belum ada data sensor dari ESP32."
    else:
        w = WARNA_STATUS[r["status"]]
        judul = {"AMAN": "UDARA AMAN", "WASPADA": "WASPADA", "BAHAYA": "BAHAYA — ASAP PEKAT"}[r["status"]]
        sub = {"AMAN": "Kadar asap rendah, tidak ada tindakan diperlukan.",
               "WASPADA": "Kadar asap meningkat. Periksa sumber asap dan siapkan ventilasi.",
               "BAHAYA": "Kadar asap tinggi. Periksa ruangan segera dan pastikan ventilasi/purifier aktif."}[r["status"]]
        if data_basi(s):
            sub = "(Data terakhir, bukan kondisi saat ini) " + sub
        else:
            alarm = r["status"] == "BAHAYA"
    st.markdown(f'<div class="hero{" alarm" if alarm else ""}" style="--hw:{w}">'
                f'<div class="hero-t" style="color:{w}"><span class="hdot" style="background:{w}"></span>{esc(judul)}</div>'
                f'<div class="hero-s">{esc(sub)}</div></div>', unsafe_allow_html=True)


def render_metrik(s: dict) -> None:
    r = s["last_record"]
    if r is None:
        grid([kartu("Kadar Asap", "Tidak tersedia", "Menunggu data dari ESP32"),
              kartu("Suhu", "Tidak tersedia"), kartu("Kelembapan", "Tidak tersedia"),
              kartu("Status Udara", "Menunggu data")])
        return
    kategori = {"AMAN": f"AMAN (< {config.BATAS_WASPADA:g}%)",
                "WASPADA": f"WASPADA ({config.BATAS_WASPADA:g}–{config.BATAS_BAHAYA:g}%)",
                "BAHAYA": f"BAHAYA (> {config.BATAS_BAHAYA:g}%)"}[r["status_hitung"]]
    adc = f" · ADC {r['adc']}" if r.get("adc") is not None else ""
    grid([
        kartu("Kadar Asap", f"{r['asap']:g}%", f"Kategori: {kategori}{adc}", WARNA_STATUS[r["status_hitung"]], bar=r["asap"]),
        kartu("Suhu", angka(r["suhu"], 1, " °C"), "" if r["suhu"] is not None else "Pembacaan DHT22 gagal / tidak valid",
              aksen="#f43f5e"),
        kartu("Kelembapan", angka(r["lembab"], 0, "% RH"), "" if r["lembab"] is not None else "Pembacaan DHT22 gagal / tidak valid",
              aksen="#2563eb"),
        kartu("Status Udara", r["status"], "Status dari ESP32", WARNA_STATUS[r["status"]]),
    ])
    if r["status"] != r["status_hitung"]:
        st.warning(f"Ketidaksesuaian status: ESP32 mengirim **{r['status']}**, tetapi perhitungan dari "
                   f"kadar asap {r['asap']:g}% menghasilkan **{r['status_hitung']}**. "
                   "Dashboard tetap menampilkan status asli dari ESP32.")


def render_indikator(s: dict, kolom: int = 4) -> None:
    r = s["last_record"]
    t, tone, cat = status_esp(s)
    item = [
        indikator("Koneksi broker MQTT", "TERHUBUNG" if s["mqtt_connected"] else "TERPUTUS",
                  "ok" if s["mqtt_connected"] else "bad", esc(config.MQTT_HOST)),
        indikator("Perangkat ESP32", t, tone, cat),
    ]
    if r is None or r["relay"] is None:
        item.append(indikator("Relay (purifier/kipas)", "TIDAK DIKETAHUI" if r else "-", "idle"))
    elif data_basi(s):
        item.append(indikator("Relay (purifier/kipas)", f"TERAKHIR: {'AKTIF' if r['relay'] else 'NONAKTIF'}", "idle",
                              "Kondisi sekarang tidak diketahui (data tidak terkini)"))
    elif r["relay"]:
        item.append(indikator("Relay (purifier/kipas)", "AKTIF", "info", "Purifier/kipas menyala"))
    else:
        item.append(indikator("Relay (purifier/kipas)", "NONAKTIF", "ok"))
    if r is None:
        item.append(indikator("Kondisi sensor", "BELUM ADA DATA", "idle"))
    else:
        buruk = [n for n, k in (("suhu", "suhu"), ("kelembapan", "lembab")) if r[k] is None]
        item.append(indikator("Kondisi sensor", "SEBAGIAN TIDAK VALID" if buruk else "VALID",
                              "warn" if buruk else "ok", ("Tidak valid: " + ", ".join(buruk)) if buruk else ""))
    grid(item, kolom)
    if s["invalid_count"]:
        st.caption(f"{s['invalid_count']} pesan data ditolak karena format tidak valid (lihat log teknis).")
