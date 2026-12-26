from pathlib import Path
from io import BytesIO
import html
import hashlib
import json
import re

import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

# =============================================================================
# PetroTrade Intelligence
# Supports one source CSV with unknown direction, or separate import/export CSVs.
# Source columns: HS Code, HS Description, Country Name, Month-Year_USD_Mn
# =============================================================================
st.set_page_config(
    page_title="PetroTrade Intelligence",
    page_icon="◈",
    layout="wide",
    initial_sidebar_state="collapsed",
)

PROJECT_DIR = Path(__file__).resolve().parent
DATA_FILE = PROJECT_DIR / "data" / "DGCIS_DATA.csv"
# External-data paths follow the user's current project folder structure exactly.
PPAC_MONTHLY_FILE = PROJECT_DIR / "data" / "processed" / "ppac" / "ppac_monthly_consumption.csv"
PPAC_ANNUAL_FILE = PROJECT_DIR / "data" / "processed" / "ppac" / "ppac_annual_consumption.csv"
PPAC_LPG_FILE = PROJECT_DIR / "data" / "processed" / "ppac" / "ppac_lpg_marketing.csv"
PPAC_STATE_PRODUCT_FILE = PROJECT_DIR / "data" / "processed" / "ppac" / "ppac_state_product_sales.csv"
PPAC_STATE_ANNUAL_FILE = PROJECT_DIR / "data" / "processed" / "ppac" / "ppac_state_annual_sales.csv"
WORLD_BANK_PRICE_FILE = PROJECT_DIR / "data" / "processed" / "worldbank" / "world_bank_monthly_prices.csv"
MONTH_RE = re.compile(r"^[A-Za-z]+-\d{4}_USD_Mn$")
MONTH_ORDER = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]

COMMODITY_INFO = {
    27: {
        "commodity": "Mineral fuels & oils",
        "category": "Petroleum & energy feedstocks",
        "description": "Mineral fuels, mineral oils and related distillation products. This is a broad HS chapter, not only petrochemicals.",
    },
    28: {
        "commodity": "Inorganic chemicals",
        "category": "Basic chemicals",
        "description": "Inorganic chemical elements, compounds and related products.",
    },
    29: {
        "commodity": "Organic chemicals",
        "category": "Chemical intermediates",
        "description": "Organic chemical compounds that may serve as industrial and chemical intermediates.",
    },
    39: {
        "commodity": "Plastics & articles",
        "category": "Polymers & plastics",
        "description": "Plastics in primary forms and articles made from plastics.",
    },
    40: {
        "commodity": "Rubber & articles",
        "category": "Rubber & elastomers",
        "description": "Rubber and articles of rubber, including a range of downstream products.",
    },
}

COUNTRY_ALIASES = {
    "U S A": "United States", "USA": "United States", "U ARAB EMTS": "United Arab Emirates",
    "NETHERLAND": "Netherlands", "SAUDI ARAB": "Saudi Arabia", "SRI LANKA DSR": "Sri Lanka",
    "YEMEN REPUBLC": "Yemen", "KYRGHYZSTAN": "Kyrgyzstan", "C AFRI REP": "Central African Republic",
    "BOSNIA-HRZGOVIN": "Bosnia and Herzegovina", "MACEDONIA": "North Macedonia",
    "CHINA P RP": "China", "TANZANIA REP": "Tanzania", "U S A": "United States",
}
EXCLUDED_MARKETS = {
    "TOTAL", "ALL COUNTRIES", "WORLD TOTAL", "UNSPECIFIED", "NOT SPECIFIED", "OTHERS", "OTHER", ""
}
FLOW_NAMES = ["Imports", "Exports", "Direction not verified"]
# Graphite & Electric Blue visual system
PALETTE = ["#5B8DEF", "#F2B84B", "#8FB5FF", "#62C6B8", "#B69CFF", "#D98BA8"]
TEAL = "#5B8DEF"  # Retained variable name for existing interactive chart highlighting.
NAVY = "#E8EEF8"
SLATE = "#9AAAC0"
GREEN = "#35C98A"
RED = "#FF7182"

st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=DM+Sans:wght@400;500;600;700;800&family=Space+Grotesk:wght@400;500;600;700&display=swap');
:root { color-scheme: light; }
html, body, [class*="css"], [data-testid="stAppViewContainer"] {
  font-family: 'DM Sans', 'Segoe UI', sans-serif !important;
}
[data-testid="stAppViewContainer"] { background: #F5F3EE; color: #172A3A; }
.block-container { padding-top: 1.1rem; padding-bottom: 3rem; max-width: 1660px; }
h1, h2, h3, h4, h5, h6, .hero-title, .section-title, .control-deck-title {
  font-family: 'Space Grotesk', 'DM Sans', 'Segoe UI', sans-serif !important;
  letter-spacing: -0.035em;
}
[data-testid="stSidebar"] { background: #ECE8E0; border-right: 1px solid #E3DED4; }
[data-testid="stSidebar"] > div { padding-top: 1.15rem; }
[data-testid="stSidebar"] [data-testid="stMarkdownContainer"] p { color: #53616D; }
[data-testid="stToolbar"], [data-testid="stDecoration"] { display: none !important; }
#MainMenu { visibility: hidden; }
footer { visibility: hidden; }
.eyebrow { font-size: .70rem; letter-spacing: .17em; font-weight: 800; color: #E46F4A; text-transform: uppercase; }

/* Landing / welcome page */
.landing-shell { max-width: 1500px; margin: 0 auto; }
.landing-topline { display:flex; align-items:center; justify-content:space-between; gap:1rem; margin:0 0 1rem; padding:.15rem .15rem; }
.landing-brand { display:flex; align-items:center; gap:.7rem; color:#172A3A; font-weight:850; letter-spacing:-.025em; }
.landing-brand-mark { width:36px; height:36px; display:flex; align-items:center; justify-content:center; border-radius:10px; background:#172A3A; color:#F2A78E; font-size:1rem; }
.landing-brand small { display:block; color:#7B858D; font-size:.64rem; letter-spacing:.13em; text-transform:uppercase; font-weight:800; margin-top:.08rem; }
.landing-top-status { color:#66727B; font-size:.74rem; letter-spacing:.06em; font-weight:700; text-transform:uppercase; }
.landing-question { padding:.85rem 0; border-bottom:1px solid rgba(255,255,255,.12); }
.landing-question:last-child { border-bottom:0; }
.landing-question-title { color:#FFFFFF; font-size:.89rem; font-weight:750; margin-bottom:.2rem; }
.landing-question-copy { color:#CCD8DC; font-size:.77rem; line-height:1.45; }
.landing-feature { min-height:150px; }
.landing-bottom { display:flex; align-items:center; justify-content:space-between; gap:1rem; flex-wrap:wrap; margin-top:.8rem; padding-top:.75rem; border-top:1px solid #DED9CF; color:#7B858D; font-size:.75rem; }
.landing-workflow { background:#FFFEFC; border:1px solid #DED9CF; border-radius:12px; padding:1rem 1.1rem; min-height:105px; }
.landing-workflow-num { color:#C95C3B; font-family:'Space Grotesk','DM Sans',sans-serif; font-size:1.35rem; font-weight:800; margin-bottom:.25rem; }
.landing-workflow-title { color:#172A3A; font-weight:800; font-size:.9rem; margin-bottom:.2rem; }
.landing-workflow-copy { color:#68727D; font-size:.78rem; line-height:1.5; }
.workspace-masthead { display:flex; align-items:center; justify-content:space-between; gap:1.2rem; padding:.65rem 0 .9rem; margin:0 0 .65rem; border-bottom:1px solid #DED9CF; }
.workspace-brandline { display:flex; align-items:center; gap:.75rem; min-width:0; }
.workspace-monogram { display:flex; align-items:center; justify-content:center; flex:0 0 42px; width:42px; height:42px; border-radius:12px; background:#172A3A; color:#F2A78E; font-family:'Space Grotesk',sans-serif; font-size:1rem; font-weight:800; letter-spacing:-.06em; }
.workspace-brandname { color:#172A3A; font-family:'Space Grotesk','DM Sans',sans-serif; font-size:1.12rem; line-height:1.2; font-weight:800; letter-spacing:-.045em; }
.workspace-brandname span { color:#C95C3B; }
.workspace-overline { color:#8A7066; font-size:.62rem; font-weight:850; letter-spacing:.15em; text-transform:uppercase; margin-top:.22rem; }
.workspace-current { flex:0 1 420px; text-align:right; }
.workspace-current-label { color:#C95C3B; font-size:.62rem; font-weight:850; letter-spacing:.15em; text-transform:uppercase; }
.workspace-current-title { color:#172A3A; font-family:'Space Grotesk','DM Sans',sans-serif; font-weight:750; font-size:1.05rem; line-height:1.2; margin-top:.18rem; }
.workspace-current-copy { color:#68727D; font-size:.75rem; margin-top:.2rem; line-height:1.4; }
.navbar-heading { margin:.15rem 0 .35rem; }
.navbar-hint { font-size:.70rem; }
@media (max-width:900px) { .workspace-masthead { align-items:flex-start; flex-direction:column; } .workspace-current { text-align:left; flex:auto; } .landing-topline { align-items:flex-start; flex-direction:column; } }

.landing-hero {
  position: relative; overflow: hidden; display: grid;
  grid-template-columns: minmax(0, 1.38fr) minmax(270px, .62fr); gap: 2.1rem;
  padding: clamp(1.8rem, 4vw, 3.6rem); min-height: 380px;
  border-radius: 16px 30px 16px 30px;
  background: linear-gradient(118deg, #172A3A 0%, #243847 60%, #344E5B 100%);
  color: #F5F3EE; border-left: 6px solid #E46F4A;
  box-shadow: 0 18px 45px rgba(23,42,58,.14); animation: fadeSlideIn .38s ease both;
}
.landing-hero:before { content:""; position:absolute; width:390px; height:390px; border-radius:50%; right:-105px; top:-170px; border:1px solid rgba(242,167,142,.25); box-shadow:0 0 0 42px rgba(242,167,142,.035),0 0 0 90px rgba(242,167,142,.025); pointer-events:none; }
.landing-main, .landing-aside { position:relative; z-index:1; }
.landing-kicker { color:#F2A78E; font-size:.7rem; font-weight:850; letter-spacing:.2em; text-transform:uppercase; margin-bottom:1.1rem; }
.landing-title { max-width:800px; font-family:'Space Grotesk','DM Sans','Segoe UI',sans-serif; font-size:clamp(2.4rem,4.8vw,4.45rem); line-height:1.02; font-weight:750; letter-spacing:-.065em; margin-bottom:1.15rem; }
.landing-title span { color:#F2A78E; }
.landing-copy { max-width:760px; color:#D7E1E4; font-size:1rem; line-height:1.75; }
.landing-chips { display:flex; flex-wrap:wrap; gap:.55rem; margin-top:1.35rem; }
.landing-chip { border:1px solid rgba(255,255,255,.20); background:rgba(255,255,255,.065); border-radius:7px; padding:.42rem .68rem; font-size:.76rem; color:#F4ECE8; }
.landing-aside { align-self:stretch; display:flex; flex-direction:column; justify-content:center; padding:1.3rem 1.4rem; border:1px solid rgba(255,255,255,.18); border-radius:14px; background:rgba(255,255,255,.055); backdrop-filter:blur(4px); }
.landing-aside-title { color:#F2A78E; font-size:.68rem; letter-spacing:.17em; font-weight:850; text-transform:uppercase; margin-bottom:1rem; }
.landing-route { display:grid; grid-template-columns:34px 1fr; gap:.8rem; padding:.9rem 0; border-bottom:1px solid rgba(255,255,255,.12); }
.landing-route:last-of-type { border-bottom:0; }
.landing-route-num { width:30px; height:30px; display:flex; align-items:center; justify-content:center; border-radius:8px; background:rgba(242,167,142,.15); color:#F2A78E; font-weight:850; font-size:.78rem; }
.landing-route-title { font-weight:750; font-size:.91rem; color:#FFFFFF; margin-bottom:.2rem; }
.landing-route-copy { color:#CCD8DC; font-size:.79rem; line-height:1.45; }
.landing-stat { min-height:100px; background:#FFFEFC; border:1px solid #DED9CF; border-radius:12px; padding:1rem 1.05rem; box-shadow:0 3px 10px rgba(23,42,58,.035); }
.landing-stat-label { color:#68727D; font-weight:750; font-size:.7rem; letter-spacing:.08em; text-transform:uppercase; margin-bottom:.55rem; }
.landing-stat-value { color:#172A3A; font-family:'Space Grotesk','DM Sans','Segoe UI',sans-serif; font-size:1.6rem; line-height:1.15; font-weight:750; letter-spacing:-.04em; }
.landing-stat-foot { color:#7B858D; font-size:.75rem; line-height:1.45; margin-top:.45rem; }
.landing-section-title { color:#172A3A; font-family:'Space Grotesk','DM Sans','Segoe UI',sans-serif; font-size:1.35rem; font-weight:750; letter-spacing:-.035em; margin:.35rem 0 .25rem; }
.landing-section-copy { color:#68727D; font-size:.9rem; line-height:1.6; margin-bottom:1rem; }
.landing-feature { height:100%; min-height:165px; padding:1.15rem; background:#FFFEFC; border:1px solid #DED9CF; border-radius:12px; transition:transform .2s ease, box-shadow .2s ease, border-color .2s ease; }
.landing-feature:hover { transform:translateY(-4px); box-shadow:0 12px 24px rgba(23,42,58,.07); border-color:#E5B19D; }
.landing-feature-icon { width:38px; height:38px; display:flex; align-items:center; justify-content:center; background:#FBE8DF; color:#A94328; border-radius:9px; font-size:1.1rem; margin-bottom:.8rem; }
.landing-feature-title { font-size:.98rem; font-weight:780; color:#172A3A; margin-bottom:.4rem; }
.landing-feature-copy { font-size:.82rem; color:#68727D; line-height:1.55; }
.landing-footnote { background:#FDF4E4; border:1px solid #EED7A7; color:#6E531F; border-radius:10px; padding:.8rem 1rem; font-size:.82rem; line-height:1.55; }
@media (max-width: 900px) { .landing-hero { grid-template-columns:1fr; gap:1.3rem; } .landing-title { font-size:2.55rem; } .landing-aside { padding:1rem; } }

.hero {
  background: linear-gradient(115deg, #172A3A 0%, #243847 68%, #344E5B 100%);
  color: white; padding: 1.9rem 2rem; border-radius: 13px 26px 13px 26px;
  margin: .1rem 0 1rem; border-left: 5px solid #E46F4A;
  box-shadow: 0 14px 32px rgba(23,42,58,.12); animation: fadeSlideIn .32s ease both;
}
.hero .hero-eyebrow { color: #F2A78E; font-size: .69rem; font-weight: 800; letter-spacing: .19em; text-transform: uppercase; margin-bottom: .6rem; }
.hero .hero-title { font-size: 2.45rem; font-weight: 750; line-height: 1.07; letter-spacing: -.055em; margin: 0 0 .55rem; }
.hero .hero-sub { max-width: 940px; color: #E0E7E9; font-size: .98rem; line-height: 1.65; }
.hero-meta { display: flex; gap: .55rem; flex-wrap: wrap; margin-top: 1.15rem; }
.hero-chip { display: inline-block; border: 1px solid rgba(255,255,255,.20); color: #F5F3EE; background: rgba(255,255,255,.075); padding: .35rem .68rem; border-radius: 6px; font-size: .73rem; }
/* Main application navigation bar */
.navbar-heading { display:flex; align-items:center; justify-content:space-between; gap:1rem; margin:.25rem 0 .45rem; }
.navbar-kicker { color:#A35A43; text-transform:uppercase; letter-spacing:.16em; font-size:.66rem; font-weight:850; }
.navbar-hint { color:#7B858D; font-size:.73rem; }
div[data-testid="stButton"] > button {
  min-height:2.65rem; white-space:normal; line-height:1.12; padding:.48rem .42rem;
  border-radius:9px; border:1px solid #DED9CF; background:#FFFEFC; color:#53616D;
  font-size:.78rem; font-weight:700; transition:transform .18s ease, box-shadow .18s ease, border-color .18s ease, background .18s ease;
}
div[data-testid="stButton"] > button:hover { transform:translateY(-2px); border-color:#E46F4A; color:#A94328; box-shadow:0 5px 14px rgba(23,42,58,.07); }
div[data-testid="stButton"] > button[kind="primary"] { background:#FBE8DF !important; border:1px solid #E46F4A !important; color:#A94328 !important; box-shadow:inset 0 0 0 1px rgba(228,111,74,.08); }
div[data-testid="stButton"] > button[kind="primary"]:hover { background:#F7DCCF !important; border-color:#C95C3B !important; }
.navbar-divider { height:1px; background:#DED9CF; margin:.6rem 0 .95rem; }
@media (max-width: 1050px) {
  div[data-testid="stButton"] > button { font-size:.70rem; padding:.42rem .25rem; min-height:2.8rem; }
}
div[data-testid="stButton"] > button:focus-visible,
[data-baseweb="select"] > div:focus-within,
[data-testid="stTextInput"] input:focus-visible {
  outline:2px solid #C95C3B !important;
  outline-offset:2px !important;
}
[data-testid="stFormSubmitButton"] button { min-height:2.55rem; }
/* Inputs and selections */
[data-baseweb="select"] > div { border-color:#DED9CF !important; border-radius:8px !important; }
[data-baseweb="tag"] { background:#E46F4A !important; border-radius:5px !important; }
[data-baseweb="tag"] span { color:#FFFFFF !important; }
button[kind="primary"] { background:#E46F4A !important; border-color:#E46F4A !important; }
button[kind="primary"]:hover { background:#C95C3B !important; border-color:#C95C3B !important; }
.section-kicker { font-size:.68rem; letter-spacing:.16em; text-transform:uppercase; font-weight:850; color:#C95C3B; margin:.25rem 0 .28rem; }
.section-title { font-size:1.4rem; letter-spacing:-.04em; font-weight:750; color:#172A3A; margin:0 0 .22rem; }
.section-note { font-size:.88rem; line-height:1.58; color:#68727D; margin:0 0 .9rem; }
.kpi-card { background:#FFFEFC; border:1px solid #E3DED4; border-top:3px solid #E46F4A; border-radius:10px 18px 10px 18px; padding:1.1rem 1.15rem 1rem; min-height:128px; box-shadow:0 4px 12px rgba(23,42,58,.035); animation:fadeSlideIn .32s ease both; transition:transform .2s ease,box-shadow .2s ease; }
.kpi-card:hover { transform:translateY(-3px); box-shadow:0 12px 25px rgba(23,42,58,.09); }
.kpi-label { color:#68727D; font-size:.75rem; font-weight:750; margin-bottom:.52rem; letter-spacing:.045em; cursor:help; text-decoration:underline dotted #A9A39A; text-underline-offset:3px; }
.kpi-value { color:#172A3A; font-family:'Space Grotesk','DM Sans',sans-serif; font-size:1.82rem; line-height:1.1; letter-spacing:-.045em; font-weight:700; }
.kpi-foot { color:#737C84; font-size:.76rem; margin-top:.6rem; line-height:1.4; }
.insight-grid-card { background:#FFFEFC; border:1px solid #E3DED4; border-radius:10px 16px 10px 16px; padding:1rem; min-height:118px; box-shadow:0 2px 8px rgba(23,42,58,.025); animation:fadeSlideIn .32s ease both; transition:transform .18s ease,box-shadow .18s ease; }
.insight-grid-card:hover { transform:translateY(-3px); box-shadow:0 10px 20px rgba(23,42,58,.065); }
.insight-mark { display:inline-flex; align-items:center; justify-content:center; width:31px; height:31px; background:#FBE8DF; color:#C95C3B; border-radius:8px; font-size:.9rem; font-weight:850; margin-bottom:.62rem; }
.insight-label { color:#68727D; text-transform:uppercase; letter-spacing:.11em; font-size:.65rem; font-weight:850; margin-bottom:.35rem; }
.insight-text { color:#263844; font-size:.88rem; line-height:1.55; }
.callout { background:#FFF5E7; border:1px solid #E7C98C; color:#74532B; border-radius:8px; padding:.75rem .95rem; font-size:.83rem; line-height:1.55; margin:.4rem 0 .85rem; }
/* Custom empty states */
.empty-state {
    display: flex;
    align-items: flex-start;
    gap: 14px;
    background: #FFFEFC;
    border: 1px dashed #D6CFC3;
    border-left: 4px solid #E46F4A;
    border-radius: 10px 16px 10px 16px;
    padding: 18px 20px;
    margin: 10px 0 18px;
    box-shadow: 0 3px 10px rgba(23,42,58,.025);
}

.empty-state-mark {
    display: flex;
    align-items: center;
    justify-content: center;
    flex: 0 0 36px;
    height: 36px;
    border-radius: 9px;
    background: #FBE8DF;
    color: #C95C3B;
    font-size: 17px;
    font-weight: 800;
}

.empty-state-content {
    flex: 1;
}

.empty-state-title {
    color: #172A3A;
    font-size: .95rem;
    font-weight: 750;
    margin-bottom: 4px;
}

.empty-state-message {
    color: #68727D;
    font-size: .84rem;
    line-height: 1.55;
}

.empty-state-action {
    color: #C95C3B;
    font-size: .78rem;
    font-weight: 650;
    margin-top: 8px;
    line-height: 1.5;
}
.empty-state-action-label {
    display: block;
    color: #68727D;
    font-size: .66rem;
    font-weight: 800;
    letter-spacing: .08em;
    text-transform: uppercase;
    margin-bottom: 2px;
}
.empty-state-warning { border-left-color: #C18A2C; }
.empty-state-warning .empty-state-mark { background: #F7EEDB; color: #946516; }
.empty-state-error { border-left-color: #C94B4B; }
.empty-state-error .empty-state-mark { background: #F8E4E2; color: #A93434; }
.empty-state[role="alert"] { outline: none; }
.info-panel { background:#F0EEE8; border:1px solid #E3DED4; border-left:3px solid #E46F4A; border-radius:8px 14px 8px 14px; padding:1rem 1.15rem; margin:.4rem 0 .95rem; color:#4B5D68; line-height:1.6; }
.info-panel b { color:#172A3A; }
.panel-note { color:#7A838B; font-size:.75rem; line-height:1.48; }
/* Chart cards */
div[data-testid="stPlotlyChart"] { background:#FFFEFC; border:1px solid #E3DED4; border-radius:10px 18px 10px 18px; padding:.38rem .42rem .08rem; box-shadow:0 3px 11px rgba(23,42,58,.025); animation:chartEnter .30s cubic-bezier(.2,.75,.3,1) both; transition:transform .2s ease,box-shadow .2s ease,border-color .2s ease; }
div[data-testid="stPlotlyChart"]:hover { transform:translateY(-1px); box-shadow:0 8px 18px rgba(23,42,58,.06); border-color:#E8B6A5; }
div[data-testid="stDataFrame"] { border:1px solid #E3DED4; border-radius:9px; overflow:hidden; }
.control-deck { background:linear-gradient(180deg,#FFFEFC 0%,#F8F6F1 100%); border:1px solid #E3DED4; border-radius:12px 20px 12px 20px; padding:1.1rem 1.2rem .5rem; margin:.7rem 0 1rem; box-shadow:0 6px 18px rgba(23,42,58,.04); }
.control-deck-title { color:#172A3A; font-size:1.08rem; font-weight:750; margin-bottom:.12rem; }
.control-deck-sub { color:#68727D; font-size:.82rem; margin-bottom:.8rem; line-height:1.5; }
.scope-strip { display:flex; align-items:center; flex-wrap:wrap; gap:.55rem; background:#F0EEE8; border:1px solid #E3DED4; color:#405461; border-radius:8px; padding:.62rem .85rem; margin:.65rem 0 .95rem; font-size:.79rem; }
.scope-pill { background:#FFFEFC; border:1px solid #DED9CF; border-radius:6px; padding:.27rem .58rem; color:#263844; font-weight:700; }
.scope-pill-status { background:#E7F0EA; border-color:#D4E2D8; color:#315D49; }
.scope-pill-muted { background:transparent; border-style:dashed; color:#68727D; font-weight:600; }
div[data-testid="stForm"] { background:#F8F6F1; border:1px solid #E3DED4; border-radius:10px; padding:.75rem; }
hr { border-color:#E3DED4; }
@keyframes fadeSlideIn { from { opacity:0; transform:translateY(8px); } to { opacity:1; transform:translateY(0); } }
@keyframes chartEnter { from { opacity:.35; transform:translateY(8px) scale(.996); } to { opacity:1; transform:translateY(0) scale(1); } }
@media (prefers-reduced-motion:reduce) { *,*::before,*::after { animation-duration:.01ms !important; transition-duration:.01ms !important; } }
@media (max-width:900px) { .hero .hero-title { font-size:1.85rem; } .kpi-value { font-size:1.48rem; } }

/* COMMIT 14: MODERN DARK VISUAL REFRESH */
:root {
  color-scheme: dark;
  --pt-page: #0A1020;
  --pt-panel: #111C30;
  --pt-panel-raised: #16243A;
  --pt-soft: #0E192B;
  --pt-border: #263750;
  --pt-text: #E8EEF7;
  --pt-muted: #91A1B7;
  --pt-accent: #55D7C4;
  --pt-accent-strong: #35BFAE;
  --pt-accent-soft: rgba(85, 215, 196, .12);
  --pt-violet: #9A8CFF;
}
html, body, [class*="css"], [data-testid="stAppViewContainer"],
[data-testid="stMarkdownContainer"], input, textarea, button, label {
  font-family: 'DM Sans', 'Segoe UI', sans-serif !important;
}
html, body { background: var(--pt-page) !important; color: var(--pt-text) !important; }
[data-testid="stAppViewContainer"], .main, section.main, [data-testid="stMain"] {
  background:
    radial-gradient(ellipse at 8% 0%, rgba(65, 103, 173, .19), transparent 34%),
    radial-gradient(ellipse at 94% 7%, rgba(119, 89, 194, .13), transparent 30%),
    linear-gradient(180deg, #0A1020 0%, #0D1728 55%, #0A1221 100%) !important;
  color: var(--pt-text) !important;
}
[data-testid="stHeader"] { background: rgba(10,16,32,.72) !important; }
[data-testid="stToolbar"], [data-testid="stDecoration"] { display: none !important; }
#MainMenu, footer { visibility: hidden; }
.block-container { padding-top: 1.15rem; padding-bottom: 3rem; max-width: 1660px; }
[data-testid="stSidebar"] {
  background: linear-gradient(180deg, #0D182B 0%, #0A1425 100%) !important;
  border-right: 1px solid #24344D !important;
}
[data-testid="stSidebar"] > div { background: transparent !important; padding-top: 1.15rem; }
[data-testid="stSidebar"] [data-testid="stMarkdownContainer"] p,
[data-testid="stSidebar"] label { color: #A8B7C9 !important; }
[data-testid="stMarkdownContainer"], [data-testid="stText"], p, li { color: #C8D3E2; }
small, .stCaption, [data-testid="stCaptionContainer"] { color: var(--pt-muted) !important; }
h1, h2, h3, h4, h5, h6,
.hero-title, .section-title, .control-deck-title,
.landing-title, .landing-stat-value, .landing-section-title,
.landing-workflow-num, .workspace-monogram, .workspace-brandname,
.workspace-current-title, .kpi-value {
  font-family: 'Space Grotesk', 'DM Sans', sans-serif !important;
  letter-spacing: -.035em !important;
  color: #F0F5FC !important;
}
.eyebrow, .landing-kicker, .landing-aside-title, .workspace-overline,
.workspace-current-label, .navbar-kicker, .section-kicker { color: var(--pt-accent) !important; }

/* Product identity and navigation */
.landing-shell { color: var(--pt-text); }
.landing-topline { border-bottom: 1px solid rgba(133,157,190,.17); padding-bottom: .75rem; }
.landing-brand { color: #F0F5FC !important; }
.landing-brand-mark, .workspace-monogram {
  background: linear-gradient(145deg, rgba(85,215,196,.22), rgba(154,140,255,.20)) !important;
  border: 1px solid rgba(85,215,196,.35) !important;
  color: #78E7D5 !important;
  border-radius: 13px !important;
  box-shadow: 0 8px 24px rgba(29, 191, 174, .10);
}
.landing-brand small, .landing-top-status, .workspace-current-copy,
.navbar-hint, .section-note, .landing-bottom { color: #8FA0B7 !important; }
.workspace-masthead { border-bottom: 1px solid rgba(133,157,190,.18) !important; }
.workspace-brandname { color: #F0F5FC !important; }
.workspace-brandname span { color: var(--pt-accent) !important; }
.workspace-current-title { color: #EAF1FA !important; }
.navbar-divider, hr { background: rgba(133,157,190,.2) !important; border-color: rgba(133,157,190,.2) !important; }

/* Welcome hero and in-page page headers */
.landing-hero, .hero {
  position: relative;
  overflow: hidden;
  background: linear-gradient(118deg, #14233B 0%, #1B2D49 52%, #2B3157 100%) !important;
  color: #F2F6FC !important;
  border: 1px solid rgba(125,153,191,.22) !important;
  border-left: 4px solid var(--pt-accent) !important;
  border-radius: 18px 30px 18px 30px !important;
  box-shadow: 0 20px 55px rgba(0,0,0,.24), inset 0 1px 0 rgba(255,255,255,.04) !important;
  animation: fadeSlideIn .38s ease both !important;
}
.landing-hero:before {
  display: block !important;
  border-color: rgba(85,215,196,.24) !important;
  box-shadow: 0 0 0 42px rgba(85,215,196,.035), 0 0 0 90px rgba(154,140,255,.035) !important;
}
.landing-title { color: #F5F8FD !important; font-size: clamp(2.45rem, 4.9vw, 4.55rem) !important; line-height: 1.02 !important; }
.landing-title span, .landing-kicker, .hero .hero-eyebrow { color: #72E4D3 !important; }
.landing-copy, .hero .hero-sub { color: #C0CDDE !important; }
.landing-aside { background: rgba(7,14,28,.30) !important; border: 1px solid rgba(184,202,226,.19) !important; border-radius: 16px !important; backdrop-filter: blur(10px) !important; }
.landing-aside-title { color: #73E4D3 !important; }
.landing-question { border-bottom-color: rgba(184,202,226,.14) !important; }
.landing-question-title, .landing-route-title { color: #F0F5FC !important; }
.landing-question-copy, .landing-route-copy { color: #AEBED1 !important; }
.landing-route-num { background: rgba(85,215,196,.13) !important; color: #79E8D7 !important; }
.landing-chip, .hero-chip {
  background: rgba(255,255,255,.065) !important;
  border: 1px solid rgba(197,213,235,.20) !important;
  color: #E5EDF8 !important;
  border-radius: 999px !important;
  padding: .4rem .75rem !important;
}
.hero .hero-title { color: #F5F8FD !important; }
.hero-meta { gap: .55rem; }

/* Feature cards, stats and insight tiles */
.landing-stat, .landing-feature, .landing-workflow,
.kpi-card, .insight-grid-card, .control-deck, .info-panel,
.empty-state, div[data-testid="stPlotlyChart"],
div[data-testid="stDataFrame"], [data-testid="stTable"] {
  background: linear-gradient(155deg, rgba(21,34,55,.96), rgba(15,27,46,.96)) !important;
  border: 1px solid rgba(117,145,181,.20) !important;
  color: #D7E1EF !important;
  border-radius: 15px !important;
  box-shadow: 0 10px 28px rgba(0,0,0,.15), inset 0 1px 0 rgba(255,255,255,.025) !important;
}
.landing-stat, .landing-feature, .landing-workflow { padding: 1.05rem 1.15rem !important; }
.landing-feature { transition: transform .2s ease, border-color .2s ease, box-shadow .2s ease !important; }
.landing-feature:hover, .landing-stat:hover, .landing-workflow:hover,
.kpi-card:hover, .insight-grid-card:hover {
  transform: translateY(-3px) !important;
  border-color: rgba(85,215,196,.42) !important;
  box-shadow: 0 16px 36px rgba(0,0,0,.24), 0 0 0 1px rgba(85,215,196,.05) !important;
}
.landing-feature-icon, .insight-mark, .empty-state-mark {
  background: rgba(85,215,196,.13) !important;
  color: #6CE1D0 !important;
  border: 1px solid rgba(85,215,196,.18) !important;
  border-radius: 11px !important;
}
.landing-stat-label, .kpi-label, .insight-label { color: #91A3BA !important; }
.landing-stat-value, .kpi-value { color: #F2F6FC !important; }
.landing-stat-foot, .landing-feature-copy, .landing-workflow-copy,
.kpi-foot, .panel-note, .control-deck-sub { color: #91A1B7 !important; }
.landing-section-title, .landing-workflow-title, .landing-feature-title { color: #EAF1FA !important; }
.landing-section-copy { color: #9CAEC3 !important; }
.landing-footnote, .callout {
  background: rgba(245,177,92,.10) !important;
  border: 1px solid rgba(245,177,92,.27) !important;
  color: #F3CC91 !important;
  border-radius: 12px !important;
}
.kpi-card { border-top: 2px solid var(--pt-accent) !important; min-height: 128px; }
.kpi-label { text-decoration-color: rgba(145,161,183,.65) !important; }
.insight-text { color: #D6E1EF !important; }
.control-deck { background: linear-gradient(145deg, rgba(20,34,56,.98), rgba(14,26,44,.98)) !important; padding: 1.1rem 1.2rem .5rem !important; }
.control-deck-title, .section-title { color: #F0F5FC !important; }
.section-note { color: #97A9BF !important; }
.scope-strip { background: rgba(85,215,196,.075) !important; border: 1px solid rgba(85,215,196,.19) !important; color: #C2D2E2 !important; border-radius: 11px !important; }
.scope-pill { background: rgba(255,255,255,.06) !important; border: 1px solid rgba(166,188,217,.18) !important; color: #E1EAF5 !important; border-radius: 999px !important; }
.scope-pill-status { background: rgba(54,201,149,.13) !important; border-color: rgba(54,201,149,.28) !important; color: #7CE0B7 !important; }
.scope-pill-muted { color: #91A1B7 !important; }
.info-panel { border-left: 3px solid var(--pt-accent) !important; }
.info-panel b, .empty-state-title { color: #F0F5FC !important; }
.info-panel, .empty-state-message { color: #B4C3D6 !important; }
.empty-state { border-style: dashed !important; border-left: 3px solid var(--pt-accent) !important; }
.empty-state-action { color: #70E2D1 !important; }

/* Buttons and interactive controls */
div[data-testid="stButton"] > button,
[data-testid="stDownloadButton"] button,
[data-testid="stFormSubmitButton"] button {
  background: linear-gradient(145deg, #1B2A43, #15243B) !important;
  color: #DCE7F4 !important;
  border: 1px solid #344966 !important;
  border-radius: 10px !important;
  min-height: 2.55rem;
  font-family: 'DM Sans', sans-serif !important;
  font-weight: 700 !important;
  box-shadow: 0 5px 14px rgba(0,0,0,.12) !important;
  transition: transform .18s ease, border-color .18s ease, box-shadow .18s ease, background .18s ease !important;
}
div[data-testid="stButton"] > button:hover,
[data-testid="stDownloadButton"] button:hover,
[data-testid="stFormSubmitButton"] button:hover {
  transform: translateY(-2px) !important;
  border-color: rgba(85,215,196,.65) !important;
  color: #FFFFFF !important;
  box-shadow: 0 9px 22px rgba(0,0,0,.22), 0 0 0 1px rgba(85,215,196,.08) !important;
}
div[data-testid="stButton"] > button[kind="primary"],
[data-testid="stDownloadButton"] button[kind="primary"], button[kind="primary"] {
  background: linear-gradient(135deg, #58DDC9, #35BFAE) !important;
  border: 1px solid #62E5D2 !important;
  color: #08201F !important;
  box-shadow: 0 7px 20px rgba(53,191,174,.20) !important;
}
div[data-testid="stButton"] > button[kind="primary"]:hover,
[data-testid="stDownloadButton"] button[kind="primary"]:hover,
button[kind="primary"]:hover { background: linear-gradient(135deg, #78E9D8, #4ACDBB) !important; color: #061B1B !important; }
[data-baseweb="select"] > div,
[data-testid="stTextInput"] input,
[data-testid="stNumberInput"] input,
[data-testid="stTextArea"] textarea,
[data-testid="stDateInput"] input {
  background: #0D192B !important;
  border: 1px solid #30445F !important;
  border-radius: 10px !important;
  color: #E7EEF8 !important;
}
[data-baseweb="select"] > div:hover,
[data-testid="stTextInput"] input:hover,
[data-testid="stNumberInput"] input:hover { border-color: #4B6689 !important; }
[data-baseweb="select"] *, [data-baseweb="popover"] *, [role="listbox"] * { color: #DCE7F4 !important; }
[data-baseweb="popover"], [data-baseweb="menu"], [role="listbox"] {
  background: #142238 !important;
  border: 1px solid #344966 !important;
}
[data-baseweb="option"] { background: #142238 !important; }
[data-baseweb="option"]:hover, [aria-selected="true"] { background: #203652 !important; }
[data-baseweb="tag"] { background: #1F716B !important; border-radius: 7px !important; }
[data-baseweb="tag"] span { color: #E9FFFB !important; }
input::placeholder, textarea::placeholder { color: #71849D !important; }
[data-testid="stForm"], [data-testid="stExpander"] {
  background: rgba(17,28,48,.86) !important;
  border: 1px solid rgba(117,145,181,.22) !important;
  border-radius: 13px !important;
}
[data-testid="stExpander"] details, [data-testid="stExpander"] summary { background: transparent !important; color: #DCE7F4 !important; }
[data-testid="stExpander"] svg { fill: #AFC0D5 !important; }
[data-testid="stDataFrame"] { border-radius: 13px !important; overflow: hidden !important; }

/* Chart frames, data areas and typography */
div[data-testid="stPlotlyChart"] { padding: .4rem .42rem .08rem !important; transition: transform .2s ease, border-color .2s ease, box-shadow .2s ease !important; }
div[data-testid="stPlotlyChart"]:hover { transform: translateY(-2px) !important; border-color: rgba(85,215,196,.36) !important; }
[data-testid="stDataFrame"] [role="grid"], [data-testid="stTable"] { color: #DCE7F4 !important; }
[data-testid="stDataFrame"] { background: #111C30 !important; }
[data-testid="stMarkdownContainer"] table { border-color: #30445F !important; }
[data-testid="stMarkdownContainer"] th { background: #1A2B44 !important; color: #EAF1FA !important; }
[data-testid="stMarkdownContainer"] td { background: #111C30 !important; color: #C8D5E5 !important; }
code, pre { background: #0A1425 !important; color: #BCEDE5 !important; border: 1px solid #263750 !important; border-radius: 8px !important; }
a { color: #75E2D2 !important; }
a:hover { color: #A5F3E7 !important; }
button:focus-visible, [data-baseweb="select"] > div:focus-within,
[data-testid="stTextInput"] input:focus-visible {
  outline: 2px solid var(--pt-accent) !important;
  outline-offset: 2px !important;
}
@keyframes softGlow { 0%,100% { box-shadow: 0 0 0 rgba(85,215,196,0); } 50% { box-shadow: 0 0 24px rgba(85,215,196,.08); } }
@media (max-width: 900px) {
  .landing-hero { grid-template-columns: 1fr !important; gap: 1.3rem !important; }
  .landing-title { font-size: 2.55rem !important; }
  .landing-aside { padding: 1rem !important; }
  .hero .hero-title { font-size: 1.9rem !important; }
  .kpi-value { font-size: 1.5rem !important; }
}
@media (prefers-reduced-motion: reduce) {
  *, *::before, *::after { animation-duration: .01ms !important; transition-duration: .01ms !important; }
}

/* COMMIT 15: INTERACTIVE MICRO-INTERACTIONS */
/* Compact arrow affordances appear only while a button is hovered. */
div[data-testid="stButton"] > button,
[data-testid="stDownloadButton"] button,
[data-testid="stFormSubmitButton"] button {
  position: relative !important;
  overflow: hidden !important;
  will-change: transform, box-shadow;
}
div[data-testid="stButton"] > button::after,
[data-testid="stFormSubmitButton"] button::after {
  content: "↗";
  display: inline-block;
  width: 0;
  margin-left: 0;
  opacity: 0;
  transform: translateX(-5px);
  font-size: .9em;
  line-height: 1;
  transition: width .18s ease, margin-left .18s ease, opacity .18s ease, transform .18s ease;
}
[data-testid="stDownloadButton"] button::after {
  content: "↓";
  display: inline-block;
  width: 0;
  margin-left: 0;
  opacity: 0;
  transform: translateY(-3px);
  font-size: .95em;
  line-height: 1;
  transition: width .18s ease, margin-left .18s ease, opacity .18s ease, transform .18s ease;
}
div[data-testid="stButton"] > button:hover::after,
[data-testid="stFormSubmitButton"] button:hover::after,
[data-testid="stDownloadButton"] button:hover::after {
  width: .9em;
  margin-left: .35rem;
  opacity: 1;
  transform: translate(0, 0);
}
div[data-testid="stButton"] > button:active,
[data-testid="stDownloadButton"] button:active,
[data-testid="stFormSubmitButton"] button:active {
  transform: translateY(0) scale(.975) !important;
  box-shadow: 0 2px 7px rgba(0,0,0,.2) !important;
  transition-duration: .07s !important;
}
div[data-testid="stButton"] > button:disabled,
[data-testid="stDownloadButton"] button:disabled,
[data-testid="stFormSubmitButton"] button:disabled {
  cursor: not-allowed !important;
  transform: none !important;
  box-shadow: none !important;
}

/* Plotly modebar controls get a subtle accent on hover. */
div[data-testid="stPlotlyChart"] .modebar-btn {
  border-radius: 7px !important;
  transition: background .16s ease, transform .16s ease !important;
}
div[data-testid="stPlotlyChart"] .modebar-btn:hover {
  background: rgba(85,215,196,.15) !important;
  transform: translateY(-1px);
}
div[data-testid="stPlotlyChart"] .modebar-btn:hover path {
  fill: #75E6D6 !important;
}
div[data-testid="stPlotlyChart"]:active {
  transform: translateY(-1px) scale(.997) !important;
  border-color: rgba(85,215,196,.72) !important;
  box-shadow: 0 0 0 2px rgba(85,215,196,.10), 0 14px 34px rgba(0,0,0,.25) !important;
  transition-duration: .08s !important;
}

/* COMMIT 21: WELCOME PAGE REDESIGN */
.landing-shell { max-width: 1420px !important; color:#17243A !important; }
.landing-topline { border:0 !important; padding:.15rem .15rem 1.15rem !important; margin-bottom:.35rem !important; }
.landing-brand { color:#EAF0F8 !important; font-size:.98rem !important; letter-spacing:-.02em !important; }
.landing-brand-mark { background:#E7EBF5 !important; color:#243B72 !important; border:0 !important; border-radius:11px !important; box-shadow:none !important; }
.landing-brand small { color:#8FA0B7 !important; }
.landing-top-status { color:#91A3BA !important; font-size:.67rem !important; letter-spacing:.12em !important; }
.landing-hero {
  display:grid !important; grid-template-columns:minmax(0,1.35fr) minmax(260px,.65fr) !important;
  gap:2rem !important; min-height:0 !important; padding:clamp(1.5rem,3.6vw,3.1rem) !important;
  border:1px solid #DCE2EC !important; border-left:0 !important; border-radius:22px !important;
  background:linear-gradient(125deg,#F4F5F8 0%,#E9EDF5 58%,#E4EAF4 100%) !important;
  color:#18263D !important; box-shadow:0 24px 60px rgba(0,0,0,.22) !important;
  animation:fadeSlideIn .38s ease both !important;
}
.landing-hero:before { width:340px !important; height:340px !important; right:-130px !important; top:-205px !important; border-color:rgba(58,91,166,.18) !important; box-shadow:0 0 0 42px rgba(58,91,166,.035),0 0 0 90px rgba(58,91,166,.025) !important; }
.landing-kicker { color:#3D5FA8 !important; font-size:.68rem !important; letter-spacing:.16em !important; margin-bottom:1rem !important; }
.landing-title { color:#17243A !important; max-width:760px !important; font-size:clamp(2.25rem,4.2vw,4rem) !important; line-height:1.04 !important; letter-spacing:-.06em !important; margin-bottom:1rem !important; }
.landing-title span { color:#4268B2 !important; }
.landing-copy { color:#536176 !important; max-width:720px !important; font-size:.97rem !important; line-height:1.72 !important; }
.landing-chips { margin-top:1.25rem !important; }
.landing-chip { color:#42516A !important; background:rgba(255,255,255,.68) !important; border:1px solid #D3DAE6 !important; border-radius:7px !important; padding:.4rem .65rem !important; font-size:.72rem !important; }
.landing-aside { align-self:stretch !important; justify-content:flex-start !important; padding:1.35rem !important; background:#18263D !important; border:1px solid #263957 !important; border-radius:16px !important; box-shadow:0 14px 28px rgba(22,36,60,.12) !important; }
.landing-aside-title { color:#AFC2E6 !important; font-size:.66rem !important; letter-spacing:.15em !important; margin-bottom:.6rem !important; }
.landing-question { padding:.8rem 0 !important; border-bottom:1px solid rgba(221,231,247,.13) !important; }
.landing-question-title { color:#F2F5FA !important; font-size:.9rem !important; }
.landing-question-copy { color:#AAB8CD !important; font-size:.77rem !important; }
.landing-stat { background:#131F33 !important; border:1px solid #273A58 !important; border-radius:13px !important; padding:1rem 1.05rem !important; min-height:105px !important; box-shadow:none !important; }
.landing-stat-label { color:#8FA3C0 !important; font-size:.64rem !important; letter-spacing:.12em !important; }
.landing-stat-value { color:#F2F5FA !important; font-size:1.5rem !important; margin:.3rem 0 !important; }
.landing-stat-foot { color:#91A1B7 !important; font-size:.7rem !important; }
.landing-section-title { color:#F0F4FA !important; font-size:1.25rem !important; margin:1.8rem 0 .25rem !important; }
.landing-section-copy { color:#94A5BC !important; font-size:.82rem !important; margin-bottom:.9rem !important; }
.landing-feature { min-height:155px !important; background:#131F33 !important; border:1px solid #273A58 !important; border-radius:14px !important; padding:1.1rem !important; box-shadow:none !important; }
.landing-feature-icon { background:#243654 !important; color:#B7C9EC !important; border:1px solid #344B70 !important; border-radius:9px !important; }
.landing-feature-title { color:#F0F4FA !important; font-size:.94rem !important; }
.landing-feature-copy { color:#9EADC2 !important; font-size:.77rem !important; line-height:1.5 !important; }
.landing-workflow { background:#131F33 !important; border:1px solid #273A58 !important; border-radius:13px !important; box-shadow:none !important; }
.landing-workflow-num { color:#AFC2E6 !important; }
.landing-workflow-title { color:#F0F4FA !important; }
.landing-workflow-copy { color:#9EADC2 !important; }
.landing-bottom { border-top:1px solid #263750 !important; color:#8294AD !important; }
/* Dedicated welcome-page actions: clear hierarchy and no squeezed button columns. */
.landing-actions [data-testid="stButton"] > button { min-height:3rem !important; border-radius:9px !important; }
@media(max-width:900px) { .landing-hero { grid-template-columns:1fr !important; } .landing-title { font-size:2.35rem !important; } .landing-top-status { display:none !important; } }


/* COMMIT 22: GRAPHITE & ELECTRIC BLUE GLOBAL COLOUR SYSTEM */
:root {
  color-scheme: dark;
  --pt-bg: #0B1220;
  --pt-surface: #111C2E;
  --pt-surface-raised: #17253A;
  --pt-border: #263750;
  --pt-text: #EAF0F8;
  --pt-muted: #9AAAC0;
  --pt-accent: #5B8DEF;
  --pt-accent-soft: #20395F;
  --pt-gold: #F2B84B;
}
html, body, [class*="css"], [data-testid="stAppViewContainer"] {
  color-scheme: dark !important;
  background: var(--pt-bg) !important;
  color: var(--pt-text) !important;
}
[data-testid="stAppViewContainer"], [data-testid="stMain"], [data-testid="stMainBlockContainer"] {
  background: var(--pt-bg) !important;
  color: var(--pt-text) !important;
}
.block-container { background: transparent !important; }
[data-testid="stHeader"] { background: rgba(11,18,32,.94) !important; }
[data-testid="stSidebar"] { background: #0E192A !important; border-right: 1px solid var(--pt-border) !important; }
[data-testid="stSidebar"] [data-testid="stMarkdownContainer"] p,
[data-testid="stCaptionContainer"], .stCaption { color: var(--pt-muted) !important; }
[data-testid="stMarkdownContainer"] p,
[data-testid="stMarkdownContainer"] li,
[data-testid="stText"] { color: #C9D5E5; }
h1,h2,h3,h4,h5,h6,.section-title,.landing-section-title { color: var(--pt-text) !important; }
.eyebrow,.section-kicker,.navbar-kicker,.landing-kicker,.landing-aside-title { color: var(--pt-accent) !important; }
.section-note,.landing-section-copy,.landing-bottom,.landing-workflow-copy { color: var(--pt-muted) !important; }

/* Welcome page and its supporting panels */
.landing-shell { color: var(--pt-text) !important; }
.landing-brand { color: var(--pt-text) !important; }
.landing-brand-mark,.workspace-monogram { background: #1B3151 !important; color: var(--pt-accent) !important; border: 1px solid #34527B !important; }
.landing-brand small,.landing-top-status { color: #91A4BF !important; }
.landing-hero {
  background: radial-gradient(circle at 90% 8%, rgba(91,141,239,.17), transparent 30%),
              linear-gradient(130deg, #111E32 0%, #17263D 58%, #1B2D49 100%) !important;
  border: 1px solid #2A3F5D !important;
  border-left: 4px solid var(--pt-accent) !important;
  color: var(--pt-text) !important;
  box-shadow: 0 22px 55px rgba(0,0,0,.24) !important;
}
.landing-hero:before { border-color: rgba(91,141,239,.22) !important; box-shadow: 0 0 0 42px rgba(91,141,239,.045), 0 0 0 90px rgba(91,141,239,.025) !important; }
.landing-kicker,.landing-title span { color: var(--pt-accent) !important; }
.landing-title,.landing-section-title { color: #F1F5FB !important; }
.landing-copy { color: #B9C7DA !important; }
.landing-chip { color: #D6E1F0 !important; background: rgba(255,255,255,.045) !important; border-color: #354A68 !important; }
.landing-aside { background: rgba(9,17,30,.56) !important; border-color: #344967 !important; }
.landing-aside-title { color: var(--pt-gold) !important; }
.landing-question-title,.landing-route-title { color: #F0F4FA !important; }
.landing-question-copy,.landing-route-copy { color: #AAB9CD !important; }
.landing-route-num { color: var(--pt-accent) !important; background: rgba(91,141,239,.15) !important; }
.landing-stat,.landing-feature,.landing-workflow {
  background: var(--pt-surface) !important;
  border: 1px solid var(--pt-border) !important;
  box-shadow: 0 8px 22px rgba(0,0,0,.12) !important;
}
.landing-stat-label,.landing-stat-foot,.landing-feature-copy { color: var(--pt-muted) !important; }
.landing-stat-value,.landing-feature-title,.landing-workflow-title { color: var(--pt-text) !important; }
.landing-feature-icon { color: var(--pt-accent) !important; background: #1B3151 !important; border: 1px solid #304D75 !important; }
.landing-feature:hover { border-color: var(--pt-accent) !important; box-shadow: 0 14px 28px rgba(0,0,0,.24) !important; }
.landing-workflow-num { color: var(--pt-gold) !important; }
.landing-bottom { border-color: var(--pt-border) !important; }
.landing-footnote,.callout { background: #282316 !important; border-color: #66532C !important; color: #F3D99D !important; }

/* Workspace masthead, hero and navigation */
.workspace-masthead { border-color: var(--pt-border) !important; }
.workspace-brandname,.workspace-current-title { color: var(--pt-text) !important; }
.workspace-brandname span,.workspace-current-label { color: var(--pt-accent) !important; }
.workspace-overline,.workspace-current-copy,.navbar-hint { color: var(--pt-muted) !important; }
.hero { background: linear-gradient(120deg,#111E32 0%,#172B47 68%,#1C3456 100%) !important; border-left-color: var(--pt-accent) !important; }
.hero .hero-eyebrow,.hero-chip { color: #DCE8FA !important; }
.hero .hero-eyebrow { color: var(--pt-gold) !important; }
.hero .hero-sub { color: #B9C8DC !important; }
.navbar-divider { background: var(--pt-border) !important; }

/* Buttons, links and form controls */
div[data-testid="stButton"] > button,
[data-testid="stDownloadButton"] button,
[data-testid="stFormSubmitButton"] button {
  color: #DCE7F6 !important;
  background: #17263D !important;
  border: 1px solid #304866 !important;
  border-radius: 9px !important;
}
div[data-testid="stButton"] > button:hover,
[data-testid="stDownloadButton"] button:hover,
[data-testid="stFormSubmitButton"] button:hover {
  color: #FFFFFF !important; background: #20395F !important;
  border-color: var(--pt-accent) !important;
  box-shadow: 0 7px 18px rgba(0,0,0,.22) !important;
}
div[data-testid="stButton"] > button[kind="primary"],
button[kind="primary"], [data-testid="stDownloadButton"] button[kind="primary"] {
  background: var(--pt-accent) !important; color: #07111F !important;
  border-color: var(--pt-accent) !important; font-weight: 800 !important;
}
div[data-testid="stButton"] > button[kind="primary"]:hover,
button[kind="primary"]:hover { background: #78A5F5 !important; border-color: #78A5F5 !important; }
a { color: #8FB5FF !important; }
a:hover { color: #B7D0FF !important; }
[data-baseweb="select"] > div,
[data-testid="stTextInput"] input,
[data-testid="stNumberInput"] input,
[data-testid="stTextArea"] textarea,
[data-testid="stDateInput"] input {
  background: #111E32 !important; color: var(--pt-text) !important;
  border-color: #30445F !important; border-radius: 8px !important;
}
[data-baseweb="tag"] { background: #315B9A !important; }
[data-baseweb="tag"] span { color: #FFFFFF !important; }
[data-baseweb="popover"], [data-baseweb="menu"], [role="listbox"] { background: #142238 !important; border-color: #344966 !important; }
[data-baseweb="option"] { background: #142238 !important; color: #DCE7F4 !important; }
[data-baseweb="option"]:hover,[aria-selected="true"] { background: #20395F !important; }
[data-testid="stForm"], [data-testid="stExpander"] { background: var(--pt-surface) !important; border-color: var(--pt-border) !important; }
[data-testid="stExpander"] details,[data-testid="stExpander"] summary { color: var(--pt-text) !important; }

/* KPI cards, insights, tables and chart containers */
.kpi-card,.insight-grid-card,.landing-stat,.landing-feature {
  background: var(--pt-surface) !important; border-color: var(--pt-border) !important;
}
.kpi-card { border-top: 3px solid var(--pt-accent) !important; }
.kpi-label,.kpi-foot,.insight-label { color: var(--pt-muted) !important; }
.kpi-value,.insight-text { color: var(--pt-text) !important; }
.insight-mark { background: #1D3454 !important; color: var(--pt-accent) !important; }
.empty-state { background: var(--pt-surface) !important; border-color: var(--pt-border) !important; border-left-color: var(--pt-accent) !important; }
.empty-state-mark { background: #1D3454 !important; color: var(--pt-accent) !important; }
.empty-state-title { color: var(--pt-text) !important; }
.empty-state-message { color: var(--pt-muted) !important; }
.empty-state-action-label { color: var(--pt-muted) !important; }
.empty-state-warning { border-left-color: #D6A64B !important; }
.empty-state-warning .empty-state-mark { background: #3A301D !important; color: #E5BC68 !important; }
.empty-state-error { border-left-color: #DF7777 !important; }
.empty-state-error .empty-state-mark { background: #3D252B !important; color: #F09A9A !important; }
.empty-state-action { color: var(--pt-accent) !important; }
div[data-testid="stPlotlyChart"] { background: var(--pt-surface) !important; border: 1px solid var(--pt-border) !important; border-radius: 13px !important; }
div[data-testid="stPlotlyChart"]:hover { border-color: rgba(91,141,239,.55) !important; }
[data-testid="stDataFrame"], [data-testid="stTable"] { background: var(--pt-surface) !important; border-color: var(--pt-border) !important; }
[data-testid="stMarkdownContainer"] th { background: #1A2B44 !important; color: #EEF3FA !important; }
[data-testid="stMarkdownContainer"] td { background: #111C2E !important; color: #C9D5E5 !important; }
code,pre { background: #080F1B !important; color: #BBD2FF !important; border-color: var(--pt-border) !important; }
hr { border-color: var(--pt-border) !important; }
.stProgress > div > div > div > div { background: var(--pt-accent) !important; }
[data-testid="stMetricLabel"] { color: var(--pt-muted) !important; }
[data-testid="stMetricValue"] { color: var(--pt-text) !important; }

/* Electric-blue interaction states */
button:focus-visible,[data-baseweb="select"] > div:focus-within,
[data-testid="stTextInput"] input:focus-visible {
  outline: 2px solid var(--pt-accent) !important; outline-offset: 2px !important;
}
div[data-testid="stPlotlyChart"] .modebar-btn:hover { background: rgba(91,141,239,.18) !important; }
div[data-testid="stPlotlyChart"] .modebar-btn:hover path { fill: #8FB5FF !important; }
@media (max-width: 900px) {
  .landing-hero { grid-template-columns: 1fr !important; }
  .landing-title { font-size: 2.35rem !important; }
}


/* COMMIT 33: CONSISTENT UI / UX REFINEMENT */
:root {
  --pt-card-radius: 14px;
  --pt-control-radius: 9px;
  --pt-card-shadow: 0 10px 26px rgba(0,0,0,.16);
}

/* Consistent page rhythm and readable content width */
.block-container {
  padding-top: clamp(.8rem, 1.5vw, 1.2rem) !important;
  padding-bottom: 3.2rem !important;
  padding-left: clamp(1rem, 3vw, 2.25rem) !important;
  padding-right: clamp(1rem, 3vw, 2.25rem) !important;
  max-width: 1680px !important;
}
.section-kicker, .navbar-kicker, .eyebrow {
  font-size: .66rem !important;
  letter-spacing: .15em !important;
  line-height: 1.35 !important;
}
.section-title {
  font-size: clamp(1.25rem, 1.7vw, 1.55rem) !important;
  line-height: 1.22 !important;
  margin-bottom: .3rem !important;
}
.section-note {
  max-width: 112ch !important;
  font-size: .86rem !important;
  line-height: 1.58 !important;
  margin-bottom: .85rem !important;
}
.workspace-masthead {
  padding: .7rem 0 .95rem !important;
  margin-bottom: .8rem !important;
}
.workspace-current-copy { max-width: 52ch; margin-left: auto; }
.navbar-heading { margin: .3rem 0 .55rem !important; }
.navbar-group-label {
  color: #8195B2;
  font-size: .61rem;
  font-weight: 850;
  letter-spacing: .16em;
  line-height: 1.3;
  margin: .42rem 0 .35rem .08rem;
}
.navbar-divider { margin: .8rem 0 1rem !important; }

/* COMMIT 42: keyboard focus is explicit while preserving the existing palette. */
div[data-testid="stButton"] > button:focus-visible {
  outline: 3px solid rgba(91,141,239,.78) !important;
  outline-offset: 2px !important;
  box-shadow: 0 0 0 4px rgba(91,141,239,.14) !important;
}

/* Navigation buttons: stable height, legible labels and clear active state */
div[data-testid="stButton"] > button {
  min-height: 2.85rem !important;
  height: auto !important;
  padding: .48rem .55rem !important;
  border-radius: 10px !important;
  font-size: .75rem !important;
  line-height: 1.2 !important;
  white-space: normal !important;
  overflow-wrap: anywhere !important;
  box-shadow: 0 4px 12px rgba(0,0,0,.10) !important;
}
div[data-testid="stButton"] > button[kind="primary"] {
  box-shadow: 0 7px 18px rgba(91,141,239,.18), inset 0 0 0 1px rgba(255,255,255,.10) !important;
}
div[data-testid="stButton"] > button:active {
  transform: translateY(0) scale(.99) !important;
}
/* Remove the old hover-only pseudo arrows which caused button-label width shifts. */
div[data-testid="stButton"] > button::after,
[data-testid="stFormSubmitButton"] button::after,
[data-testid="stDownloadButton"] button::after {
  content: none !important;
  display: none !important;
}

/* Consistent KPI and insight card geometry across all pages */
.kpi-card {
  display: flex !important;
  flex-direction: column !important;
  min-height: 136px !important;
  height: 100% !important;
  padding: 1.05rem 1.1rem .95rem !important;
  border-radius: var(--pt-card-radius) !important;
  box-shadow: var(--pt-card-shadow) !important;
}
.kpi-label {
  font-size: .68rem !important;
  line-height: 1.35 !important;
  letter-spacing: .075em !important;
  min-height: 1.8em;
}
.kpi-value {
  font-size: clamp(1.42rem, 2vw, 1.9rem) !important;
  line-height: 1.12 !important;
  overflow-wrap: anywhere !important;
  font-variant-numeric: tabular-nums;
}
.kpi-foot {
  font-size: .73rem !important;
  line-height: 1.42 !important;
  margin-top: auto !important;
  padding-top: .55rem !important;
}
.insight-grid-card {
  min-height: 138px !important;
  height: 100% !important;
  border-radius: var(--pt-card-radius) !important;
  padding: 1rem 1.05rem !important;
}
.insight-text { font-size: .83rem !important; line-height: 1.52 !important; }

/* Apply the same surface, border and spacing language to charts and tables. */
div[data-testid="stPlotlyChart"] {
  border-radius: var(--pt-card-radius) !important;
  padding: .28rem .32rem .12rem !important;
  margin: .15rem 0 .7rem !important;
  box-shadow: var(--pt-card-shadow) !important;
  overflow: hidden !important;
}
div[data-testid="stDataFrame"], [data-testid="stTable"] {
  border: 1px solid var(--pt-border) !important;
  border-radius: var(--pt-card-radius) !important;
  overflow: hidden !important;
  box-shadow: 0 8px 22px rgba(0,0,0,.12) !important;
}
[data-testid="stDataFrame"] [role="grid"] {
  background: var(--pt-surface) !important;
}
[data-testid="stDataFrame"] [role="columnheader"] {
  background: #1A2B44 !important;
  color: #EAF0F8 !important;
  font-weight: 750 !important;
}
[data-testid="stDataFrame"] [role="gridcell"] {
  color: #C9D5E5 !important;
}
[data-testid="stMarkdownContainer"] table {
  border-collapse: separate !important;
  border-spacing: 0 !important;
  overflow: hidden !important;
  border: 1px solid var(--pt-border) !important;
  border-radius: 11px !important;
}
[data-testid="stMarkdownContainer"] th {
  padding: .68rem .8rem !important;
  font-size: .76rem !important;
  letter-spacing: .025em !important;
}
[data-testid="stMarkdownContainer"] td {
  padding: .62rem .8rem !important;
  font-size: .8rem !important;
  border-color: rgba(130,153,184,.13) !important;
}

/* Controls, expanders and informational panels share a quieter visual weight. */
[data-testid="stForm"] {
  border: 1px solid var(--pt-border) !important;
  border-radius: 15px !important;
  padding: .9rem 1rem .7rem !important;
  background: linear-gradient(145deg, rgba(18,31,51,.95), rgba(13,24,41,.96)) !important;
}
[data-testid="stExpander"] {
  border: 1px solid var(--pt-border) !important;
  border-radius: 12px !important;
  overflow: hidden !important;
  background: rgba(17,28,46,.74) !important;
}
[data-testid="stExpander"] summary {
  min-height: 2.65rem !important;
  padding: .45rem .8rem !important;
}
.info-panel {
  border-radius: 13px !important;
  padding: .9rem 1.05rem !important;
  line-height: 1.58 !important;
}
.scope-strip {
  gap: .45rem !important;
  padding: .65rem .8rem !important;
  border-radius: 12px !important;
}
.scope-pill {
  padding: .3rem .62rem !important;
  font-size: .72rem !important;
  line-height: 1.3 !important;
}
[data-baseweb="select"] > div,
[data-testid="stTextInput"] input,
[data-testid="stNumberInput"] input,
[data-testid="stTextArea"] textarea,
[data-testid="stDateInput"] input {
  min-height: 2.7rem !important;
  border-radius: var(--pt-control-radius) !important;
}

/* Responsive layout: controls wrap before they become cramped. */
@media (max-width: 1100px) {
  .workspace-masthead { align-items: flex-start !important; }
  .workspace-current { flex: 0 1 48% !important; }
  [data-testid="stForm"] [data-testid="stHorizontalBlock"] {
    flex-wrap: wrap !important;
    row-gap: .45rem !important;
  }
  [data-testid="stForm"] [data-testid="column"] {
    min-width: min(100%, 235px) !important;
    flex: 1 1 235px !important;
  }
}
@media (max-width: 760px) {
  .block-container {
    padding-left: .85rem !important;
    padding-right: .85rem !important;
  }
  .workspace-masthead {
    flex-direction: column !important;
    gap: .55rem !important;
  }
  .workspace-current {
    text-align: left !important;
    flex: 1 1 auto !important;
    max-width: 100% !important;
  }
  .workspace-current-copy { margin-left: 0 !important; }
  .navbar-heading { align-items: flex-start !important; flex-direction: column !important; gap: .18rem !important; }
  div[data-testid="stButton"] > button {
    min-height: 2.75rem !important;
    font-size: .82rem !important;
    padding: .6rem .75rem !important;
  }
  .landing-hero { grid-template-columns: 1fr !important; }
  .landing-title { font-size: clamp(2.1rem, 8vw, 2.65rem) !important; }
  .hero { padding: 1.35rem !important; }
  .hero .hero-title { font-size: 1.8rem !important; }
  .kpi-card { min-height: 116px !important; }
  .scope-strip { align-items: flex-start !important; }
  div[data-testid="stPlotlyChart"] { padding: .12rem !important; }
  [data-testid="stDataFrame"] { max-width: 100% !important; }
}
@media (hover: none) {
  .landing-feature:hover, .landing-stat:hover, .landing-workflow:hover,
  .kpi-card:hover, .insight-grid-card:hover,
  div[data-testid="stPlotlyChart"]:hover,
  div[data-testid="stButton"] > button:hover {
    transform: none !important;
  }
}
@media (prefers-reduced-motion: reduce) {
  *, *::before, *::after {
    animation-duration: .01ms !important;
    animation-iteration-count: 1 !important;
    transition-duration: .01ms !important;
    scroll-behavior: auto !important;
  }
}



/* COMMIT 41: RESPONSIVE LAYOUT REFINEMENT
   Preserve the desktop design while allowing Streamlit column groups to wrap
   naturally at tablet and phone widths. No analysis or data logic is changed. */
@media (max-width: 1100px) {
  div[data-testid="stHorizontalBlock"] {
    display: flex !important;
    flex-wrap: wrap !important;
    align-items: stretch !important;
    column-gap: .75rem !important;
    row-gap: .75rem !important;
  }
  div[data-testid="stHorizontalBlock"] > div[data-testid="column"] {
    flex: 1 1 235px !important;
    min-width: min(100%, 235px) !important;
    width: auto !important;
  }
  .workspace-current-copy { max-width: 62ch !important; }
}

@media (max-width: 760px) {
  .block-container {
    padding-left: .75rem !important;
    padding-right: .75rem !important;
  }
  /* Keep navigation and KPI rows compact in two columns on phones. */
  div[data-testid="stHorizontalBlock"] > div[data-testid="column"] {
    flex: 1 1 calc(50% - .4rem) !important;
    min-width: calc(50% - .4rem) !important;
    width: auto !important;
  }
  /* Visualizations need the full available width to remain readable. */
  div[data-testid="stHorizontalBlock"]:has([data-testid="stPlotlyChart"]) > div[data-testid="column"],
  div[data-testid="stHorizontalBlock"]:has([data-testid="stDataFrame"]) > div[data-testid="column"],
  div[data-testid="stHorizontalBlock"]:has([data-testid="stTable"]) > div[data-testid="column"] {
    flex: 1 1 100% !important;
    min-width: 100% !important;
  }
  /* Stack filter and upload controls rather than squeezing their labels. */
  [data-testid="stForm"] div[data-testid="stHorizontalBlock"] > div[data-testid="column"],
  [data-testid="stExpander"] div[data-testid="stHorizontalBlock"]:has([data-testid="stFileUploader"]) > div[data-testid="column"] {
    flex: 1 1 100% !important;
    min-width: 100% !important;
  }
  .workspace-brandname { font-size: 1rem !important; }
  .workspace-current-title { font-size: 1rem !important; overflow-wrap: anywhere !important; }
  .workspace-current-copy { max-width: 100% !important; }
  .kpi-card { min-height: 112px !important; padding: .85rem !important; }
  .kpi-label { font-size: .64rem !important; }
  .kpi-value { font-size: clamp(1.18rem, 5vw, 1.5rem) !important; }
  .kpi-foot { font-size: .68rem !important; }
  .scope-strip { gap: .4rem !important; padding: .6rem !important; }
  .scope-pill { white-space: normal !important; overflow-wrap: anywhere !important; }
  div[data-testid="stPlotlyChart"] {
    max-width: 100% !important;
    padding: .08rem !important;
    margin-left: 0 !important;
    margin-right: 0 !important;
  }
  [data-testid="stDataFrame"], [data-testid="stTable"] {
    width: 100% !important;
    max-width: 100% !important;
    overflow-x: auto !important;
    -webkit-overflow-scrolling: touch !important;
    overscroll-behavior-inline: contain !important;
  }
  [data-testid="stDataFrame"] [role="grid"] { max-width: 100% !important; }
  div[data-testid="stButton"] > button,
  [data-testid="stDownloadButton"] button,
  [data-testid="stFormSubmitButton"] button {
    min-height: 2.7rem !important;
    white-space: normal !important;
    overflow-wrap: anywhere !important;
  }
}

@media (max-width: 420px) {
  .block-container { padding-left: .55rem !important; padding-right: .55rem !important; }
  .landing-hero { padding: 1.05rem !important; border-radius: 15px !important; }
  .landing-title { font-size: clamp(1.9rem, 9vw, 2.25rem) !important; }
  .hero { padding: 1.05rem !important; }
  .section-title { font-size: 1.2rem !important; }
  .navbar-hint { font-size: .68rem !important; }
  .kpi-card { border-radius: 11px !important; }
  div[data-testid="stHorizontalBlock"] { column-gap: .45rem !important; row-gap: .55rem !important; }
}

@media (hover: none) {
  div[data-testid="stPlotlyChart"]:hover,
  div[data-testid="stButton"] > button:hover { transform: none !important; }
}


/* COMMIT 43: CHART & TABLE PRESENTATION CONSISTENCY
   Shared typography, spacing and numeric readability; data and calculations
   remain unchanged. */
[data-testid="stDataFrame"] [role="columnheader"] {
  font-size: .73rem !important;
  font-weight: 750 !important;
  letter-spacing: .02em !important;
  font-variant-numeric: tabular-nums !important;
  border-bottom: 1px solid var(--pt-border) !important;
}
[data-testid="stDataFrame"] [role="gridcell"] {
  font-size: .78rem !important;
  font-variant-numeric: tabular-nums !important;
  border-bottom: 1px solid rgba(130,153,184,.10) !important;
}
[data-testid="stDataFrame"] [role="row"]:hover [role="gridcell"] {
  background-color: rgba(91,141,239,.085) !important;
}
[data-testid="stTable"] table {
  width: 100% !important;
  border-collapse: separate !important;
  border-spacing: 0 !important;
  font-variant-numeric: tabular-nums !important;
}
[data-testid="stTable"] th {
  background: #1A2B44 !important;
  color: #EAF0F8 !important;
  font-size: .73rem !important;
  font-weight: 750 !important;
  letter-spacing: .02em !important;
  padding: .68rem .8rem !important;
  border-bottom: 1px solid var(--pt-border) !important;
}
[data-testid="stTable"] td {
  color: #C9D5E5 !important;
  font-size: .79rem !important;
  padding: .62rem .8rem !important;
  border-bottom: 1px solid rgba(130,153,184,.10) !important;
}
[data-testid="stTable"] tr:hover td {
  background-color: rgba(91,141,239,.085) !important;
}

/* COMMIT 46: ACCESSIBILITY & VISUAL POLISH
   Strengthen keyboard visibility, control readability and non-colour affordances. */
:root {
  --pt-focus-ring: #B8D0FF;
  --pt-control-label: #DCE6F4;
  --pt-placeholder: #AFC0D5;
}

/* Keep links distinguishable without relying on colour alone. */
a {
  text-decoration: underline !important;
  text-decoration-thickness: 1px !important;
  text-underline-offset: 3px !important;
}
a:hover { text-decoration-thickness: 2px !important; }

/* Improve contrast and hierarchy for labels, helper text and placeholders. */
[data-testid="stWidgetLabel"] p,
[data-testid="stWidgetLabel"] label,
[data-testid="stCheckbox"] label,
[data-testid="stRadio"] label,
[data-testid="stSelectbox"] label,
[data-testid="stMultiSelect"] label,
[data-testid="stSlider"] label,
[data-testid="stDateInput"] label,
[data-testid="stNumberInput"] label,
[data-testid="stTextInput"] label,
[data-testid="stTextArea"] label,
[data-testid="stFileUploader"] label {
  color: var(--pt-control-label) !important;
  font-weight: 650 !important;
  line-height: 1.4 !important;
}
[data-testid="stCaptionContainer"],
[data-testid="stWidgetHelp"],
[data-testid="stMarkdownContainer"] small {
  color: #B4C2D5 !important;
}
[data-testid="stTextInput"] input::placeholder,
[data-testid="stNumberInput"] input::placeholder,
[data-testid="stTextArea"] textarea::placeholder {
  color: var(--pt-placeholder) !important;
  opacity: 1 !important;
}

/* A consistent high-visibility focus ring for keyboard users. */
button:focus-visible,
a:focus-visible,
input:focus-visible,
textarea:focus-visible,
select:focus-visible,
[role="combobox"]:focus-visible,
[role="checkbox"]:focus-visible,
[role="radio"]:focus-visible,
[role="slider"]:focus-visible,
[data-testid="stCheckbox"]:focus-within,
[data-testid="stRadio"]:focus-within,
[data-testid="stFileUploaderDropzone"]:focus-within,
[data-testid="stDateInput"]:focus-within,
[data-testid="stNumberInput"]:focus-within,
[data-testid="stTextArea"]:focus-within {
  outline: 3px solid var(--pt-focus-ring) !important;
  outline-offset: 3px !important;
  box-shadow: 0 0 0 2px rgba(184,208,255,.16) !important;
}

/* Comfortable pointer/touch targets for compact choice controls. */
[data-testid="stCheckbox"] label,
[data-testid="stRadio"] label {
  min-height: 2.35rem !important;
  align-items: center !important;
}
[data-testid="stFileUploader"] [data-testid="stFileUploaderDropzone"] {
  border: 1px dashed #6684AE !important;
  border-radius: 10px !important;
}
[data-testid="stFileUploader"] button,
[data-testid="stDownloadButton"] button,
[data-testid="stFormSubmitButton"] button {
  min-height: 2.65rem !important;
}

/* Disabled states remain legible while clearly communicating unavailability. */
button:disabled,
input:disabled,
textarea:disabled,
[data-testid="stCheckbox"] [aria-disabled="true"],
[data-testid="stRadio"] [aria-disabled="true"] {
  opacity: .68 !important;
  cursor: not-allowed !important;
}

/* Make Plotly's toolbar keyboard-focusable cues consistent with form controls. */
[data-testid="stPlotlyChart"] .modebar-btn:focus-visible {
  outline: 2px solid var(--pt-focus-ring) !important;
  outline-offset: 2px !important;
  border-radius: 4px !important;
}

@media (prefers-contrast: more) {
  :root { --pt-border: #7890B2; }
  [data-testid="stDataFrame"], [data-testid="stTable"],
  [data-testid="stForm"], [data-testid="stExpander"] {
    border: 1px solid #7890B2 !important;
  }
  a { text-decoration-thickness: 2px !important; }
}
@media (forced-colors: active) {
  button:focus-visible, a:focus-visible, input:focus-visible,
  textarea:focus-visible, select:focus-visible,
  [role="combobox"]:focus-visible, [role="checkbox"]:focus-visible,
  [role="radio"]:focus-visible, [role="slider"]:focus-visible {
    outline: 2px solid Highlight !important;
    outline-offset: 3px !important;
    box-shadow: none !important;
  }
}

</style>
""", unsafe_allow_html=True)


@st.cache_data(show_spinner=False)
def read_local_source(file_path: str, modified_ns: int, file_size: int) -> bytes:
    """Read a local CSV once per file version; mtime and size invalidate the cache."""
    return Path(file_path).read_bytes()


@st.cache_data(show_spinner="Loading processed external data...")
def load_external_csv(file_path: str, modified_ns: int, file_size: int) -> pd.DataFrame:
    """Load a processed external CSV, caching by its file version."""
    return pd.read_csv(file_path, low_memory=False)


def load_external_dataset(path: Path, label: str) -> pd.DataFrame:
    """Load one optional processed dataset with a clear, non-fatal error message."""
    if not path.exists():
        st.warning(f"{label} is not available at `{path.relative_to(PROJECT_DIR)}`. "
                   "Run `python preprocess_external_data.py` after confirming the raw files are in `data/external/`.")
        return pd.DataFrame()
    try:
        stat = path.stat()
        return load_external_csv(str(path), stat.st_mtime_ns, stat.st_size)
    except Exception as exc:
        st.error(f"Could not load {label}: {exc}")
        return pd.DataFrame()


@st.cache_data(show_spinner="Preparing monthly benchmark series...", max_entries=8)
def load_prepared_price_csv(file_path: str, modified_ns: int, file_size: int) -> pd.DataFrame:
    """Load and normalize the World Bank long-format prices once per file version."""
    frame = pd.read_csv(file_path, low_memory=False)
    required = {"Date", "Commodity", "Price", "Unit"}
    missing = required.difference(frame.columns)
    if missing:
        raise ValueError("World Bank price file is missing columns: " + ", ".join(sorted(missing)))
    frame["Date"] = pd.to_datetime(frame["Date"], errors="coerce")
    frame["Price"] = pd.to_numeric(frame["Price"], errors="coerce")
    frame = frame.dropna(subset=["Date", "Price", "Commodity"]).copy()
    return frame.sort_values(["Commodity", "Date"], kind="stable").reset_index(drop=True)


def load_prepared_price_dataset(path: Path, label: str) -> pd.DataFrame:
    """Cached price-file loader with the same optional-file behaviour as other sources."""
    if not path.exists():
        st.warning(f"{label} is not available at `{path.relative_to(PROJECT_DIR)}`. "
                   "Run `python preprocess_external_data.py` after confirming the raw files are in `data/external/`.")
        return pd.DataFrame()
    try:
        stat = path.stat()
        return load_prepared_price_csv(str(path), stat.st_mtime_ns, stat.st_size)
    except Exception as exc:
        st.error(f"Could not load {label}: {exc}")
        return pd.DataFrame()


@st.cache_data(show_spinner="Preparing DGCIS monthly trade records...")
def parse_trade_csv(file_bytes: bytes, flow_label: str) -> pd.DataFrame:
    """Parse a DGCIS-style wide monthly CSV to a long monthly table."""
    raw = pd.read_csv(BytesIO(file_bytes), low_memory=False)
    raw.columns = raw.columns.astype(str).str.strip()
    required = ["HS Code", "HS Description", "Country Name"]
    missing = [col for col in required if col not in raw.columns]
    if missing:
        raise ValueError("Missing required columns: " + ", ".join(missing))

    month_cols = [col for col in raw.columns if MONTH_RE.match(col)]
    if not month_cols:
        raise ValueError("No monthly USD_Mn columns found. Expected columns like January-2025_USD_Mn.")

    raw["HS Code"] = pd.to_numeric(raw["HS Code"], errors="coerce")
    raw["Country Name"] = raw["Country Name"].fillna("").astype(str).str.strip()
    raw["HS Description"] = raw["HS Description"].fillna("").astype(str).str.strip()
    raw = raw.dropna(subset=["HS Code"]).copy()

    long_df = raw.melt(
        id_vars=required,
        value_vars=month_cols,
        var_name="Period",
        value_name="Value_USD_Mn",
    )
    long_df["Value_USD_Mn"] = pd.to_numeric(
        long_df["Value_USD_Mn"].astype(str).str.replace(",", "", regex=False),
        errors="coerce",
    )
    long_df["Date"] = pd.to_datetime(
        long_df["Period"].str.replace("_USD_Mn", "", regex=False),
        format="%B-%Y",
        errors="coerce",
    )
    long_df = long_df.dropna(subset=["Date", "Value_USD_Mn", "HS Code"]).copy()
    long_df["HS Code"] = long_df["HS Code"].astype(int)
    long_df["Year"] = long_df["Date"].dt.year.astype(int)
    long_df["MonthNum"] = long_df["Date"].dt.month.astype(int)
    long_df["Month"] = long_df["Date"].dt.strftime("%b")
    long_df["Value_USD_Bn"] = long_df["Value_USD_Mn"] / 1000
    long_df["Trade Flow"] = flow_label

    # Vectorized dictionary mapping avoids Python function calls for every
    # melted monthly record, which matters for larger DGCIS extracts.
    commodity_lookup = {
        int(code): info["commodity"] for code, info in COMMODITY_INFO.items()
    }
    category_lookup = {
        int(code): info["category"] for code, info in COMMODITY_INFO.items()
    }
    mapped_commodities = long_df["HS Code"].map(commodity_lookup)
    mapped_categories = long_df["HS Code"].map(category_lookup)
    long_df["Commodity"] = mapped_commodities.where(
        mapped_commodities.notna(), long_df["HS Description"].str.rstrip(" .")
    )
    long_df["Commodity Category"] = mapped_categories.fillna(
        "Other / unclassified HS chapter"
    )
    long_df["CountryKey"] = long_df["Country Name"].str.upper().str.strip()
    long_df["DisplayCountry"] = long_df["CountryKey"].map(COUNTRY_ALIASES).fillna(long_df["Country Name"])
    # The TOTAL row is an aggregate and should never be summed with country rows.
    long_df = long_df[~long_df["CountryKey"].isin({"TOTAL", "ALL COUNTRIES", "WORLD TOTAL"})].copy()
    return long_df.sort_values("Date").reset_index(drop=True)


@st.cache_data(show_spinner="Combining the selected DGCIS trade files...")
def assemble_trade_data(primary_bytes, primary_flow, imports_bytes=None, exports_bytes=None):
    """Build and cache the combined trade table from the supplied CSV bytes."""
    frames = []

    # Explicit flow uploads take precedence over the direction assigned to the
    # primary file. The app never infers a flow from the numeric values.
    if imports_bytes is not None:
        frames.append(parse_trade_csv(imports_bytes, "Imports"))
    elif primary_flow == "Imports":
        frames.append(parse_trade_csv(primary_bytes, "Imports"))

    if exports_bytes is not None:
        frames.append(parse_trade_csv(exports_bytes, "Exports"))
    elif primary_flow == "Exports":
        frames.append(parse_trade_csv(primary_bytes, "Exports"))

    if not frames:
        frames.append(parse_trade_csv(primary_bytes, "Direction not verified"))

    combined = pd.concat(frames, ignore_index=True)
    return combined.sort_values("Date", kind="stable").reset_index(drop=True)


def fmt_money_mn(value, decimals=1):
    if value is None or pd.isna(value):
        return "—"
    value = float(value)
    if abs(value) >= 1000:
        return f"US${value / 1000:,.{decimals}f}B"
    return f"US${value:,.{decimals}f}M"


def fmt_money_bn(value, decimals=2):
    if value is None or pd.isna(value):
        return "—"
    return f"US${float(value):,.{decimals}f}B"


def fmt_pct(value, decimals=1):
    return "—" if value is None or pd.isna(value) else f"{float(value):+,.{decimals}f}%"


def safe(value):
    return html.escape(str(value))


def section(kicker, title, note=""):
    st.markdown(
        f"<div class='section-kicker'>{safe(kicker)}</div><div class='section-title'>{safe(title)}</div>",
        unsafe_allow_html=True,
    )
    if note:
        st.markdown(f"<div class='section-note'>{safe(note)}</div>", unsafe_allow_html=True)


def kpi_card(label, value, foot, accent=TEAL):
    # The tooltip reuses the KPI's existing supporting text for a quick explanation.
    tooltip = f"{label}. {foot}" if foot else label

    st.markdown(
        f"<div class='kpi-card' style='border-top-color:{safe(accent)}'>"
        f"<div class='kpi-label' title='{safe(tooltip)}' "
        f"aria-label='{safe(tooltip)}'>{safe(label)} ⓘ</div>"
        f"<div class='kpi-value'>{safe(value)}</div>"
        f"<div class='kpi-foot'>{safe(foot)}</div></div>",
        unsafe_allow_html=True,
    )


def insight_card(mark, label, text):
    st.markdown(
        f"<div class='insight-grid-card'><div class='insight-mark'>{safe(mark)}</div>"
        f"<div class='insight-label'>{safe(label)}</div><div class='insight-text'>{safe(text)}</div></div>",
        unsafe_allow_html=True,
    )

def empty_state(title, message, next_step=None, severity="info"):
    """Render an accessible empty state with a clear recovery hint."""
    severity = str(severity).lower().strip()
    if severity not in {"info", "warning", "error"}:
        severity = "info"

    severity_mark = {"info": "i", "warning": "!", "error": "×"}[severity]
    live_role = "alert" if severity == "error" else "status"
    live_mode = "assertive" if severity == "error" else "polite"

    action_html = (
        "<div class='empty-state-action'>"
        "<span class='empty-state-action-label'>Suggested next step</span>"
        f"{safe(next_step)}</div>"
        if next_step else ""
    )

    st.markdown(
        f"""
        <div class="empty-state empty-state-{severity}"
             role="{live_role}" aria-live="{live_mode}">
            <div class="empty-state-mark" aria-hidden="true">{severity_mark}</div>
            <div class="empty-state-content">
                <div class="empty-state-title">{safe(title)}</div>
                <div class="empty-state-message">{safe(message)}</div>
                {action_html}
            </div>
        </div>
        """,
        unsafe_allow_html=True
    )



def style_fig(fig, height=360, legend=True):
    # Give selectable bar/scatter marks a clear active state when clicked.
    # Other Plotly trace types (pie, heatmap, treemap) retain their native behavior.
    for trace in fig.data:
        if trace.type == "bar":
            trace.update(
                selected=dict(marker=dict(color=TEAL, opacity=1)),
                unselected=dict(marker=dict(opacity=.42)),
            )
        elif trace.type in {"scatter", "scattergl"}:
            trace.update(
                selected=dict(marker=dict(color=TEAL, opacity=1, size=11)),
                unselected=dict(marker=dict(opacity=.28)),
            )

    fig.update_layout(
        template="plotly_dark",
        height=height,
        margin=dict(l=18, r=28, t=40, b=24),
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font=dict(family="DM Sans, sans-serif", color="#D4DFED", size=12),
        hoverlabel=dict(bgcolor="#17263D", font_color="#F1F6FC", bordercolor="#5B8DEF"),
        legend=dict(
            font=dict(color="#B8C7D9", size=11),
            bgcolor="rgba(0,0,0,0)",
            borderwidth=0,
            tracegroupgap=7,
        ),
        showlegend=legend,
        clickmode="event+select",
        hovermode="closest",
        # Static chart updates avoid browser-side animation work on reruns.
    )
    # Keep axes visually consistent while allowing each chart's existing
    # tickformat, prefixes, suffixes and titles to remain intact.
    fig.update_xaxes(
        showgrid=False,
        zeroline=False,
        linecolor="#3B4F6A",
        tickfont=dict(color="#A9B9CC", size=10),
        title_font=dict(color="#C2CFDE", size=11),
        ticks="outside",
        automargin=True,
        separatethousands=True,
        showexponent="none",
        title_standoff=8,
    )
    fig.update_yaxes(
        showgrid=True,
        gridcolor="rgba(139,160,188,.16)",
        zeroline=False,
        linecolor="#3B4F6A",
        tickfont=dict(color="#A9B9CC", size=10),
        title_font=dict(color="#C2CFDE", size=11),
        ticks="outside",
        automargin=True,
        separatethousands=True,
        showexponent="none",
        title_standoff=8,
    )
    return fig


def render_chart(fig, key, height=360, legend=True):
    styled_figure = style_fig(fig, height=height, legend=legend)
    styled_figure.update_layout(uirevision=key)
    st.plotly_chart(
        styled_figure,
        use_container_width=True,
        key=key,
        config={
            "displayModeBar": "hover",
            "responsive": True,
            "scrollZoom": False,
            "displaylogo": False,
        },
    )

# ============================================================
# COMMIT 08: CACHED PLOTLY PNG EXPORT
# ============================================================

@st.cache_data(show_spinner=False, max_entries=12)
def export_chart_png(
    figure_json: str,
    width: int = 1800,
    height: int = 1125,
    scale: int = 2,
) -> bytes:
    """Convert a Plotly figure to a cached, presentation-ready PNG.

    Static image rendering is provided by Kaleido. With Kaleido 1.x,
    a compatible Chrome/Chromium installation is also required.
    """
    import json

    figure_payload = json.loads(figure_json)
    export_figure = go.Figure(figure_payload)
    export_figure.update_layout(
        width=width,
        height=height,
        autosize=False,
    )
    image_bytes = export_figure.to_image(
        format="png",
        width=width,
        height=height,
        scale=scale,
    )
    if not image_bytes:
        raise RuntimeError("The chart renderer returned an empty PNG image.")
    return image_bytes



def named_rows(frame):
    if frame.empty:
        return frame.copy()
    return frame[~frame["CountryKey"].isin(EXCLUDED_MARKETS)].copy()


@st.cache_data(show_spinner=False, max_entries=32)
def build_yoy_movers(current_frame, prior_frame, entity_column):
    """Build comparable YoY movements for entities present in both periods.

    Entities missing from either period are excluded rather than being treated
    as zero, because an absent record is not proof of zero trade.
    """
    columns = [
        entity_column,
        "Current value (US$ M)",
        "Prior value (US$ M)",
        "Change (US$ M)",
        "YoY change (%)",
    ]
    if current_frame.empty or prior_frame.empty:
        return pd.DataFrame(columns=columns)

    current_values = (
        current_frame.groupby(entity_column, dropna=True)["Value_USD_Mn"]
        .sum()
        .rename("Current value (US$ M)")
    )
    prior_values = (
        prior_frame.groupby(entity_column, dropna=True)["Value_USD_Mn"]
        .sum()
        .rename("Prior value (US$ M)")
    )
    # Inner join deliberately compares only entities observed in both periods.
    comparison = pd.concat([current_values, prior_values], axis=1, join="inner").reset_index()
    if comparison.empty:
        return pd.DataFrame(columns=columns)

    comparison["Change (US$ M)"] = (
        comparison["Current value (US$ M)"] - comparison["Prior value (US$ M)"]
    )
    comparison["YoY change (%)"] = np.where(
        comparison["Prior value (US$ M)"] > 0,
        (comparison["Change (US$ M)"] / comparison["Prior value (US$ M)"]) * 100,
        np.nan,
    )
    return comparison[columns].sort_values(
        "Change (US$ M)", ascending=False
    ).reset_index(drop=True)


@st.cache_data(show_spinner=False, max_entries=24)
def detect_monthly_anomalies(
    monthly_frame,
    entity_column,
    value_column="Value_USD_Mn",
    baseline_months=12,
    min_history=6,
):
    """Detect monthly outliers using only the preceding calendar months.

    Uses a modified Z-score based on rolling median absolute deviation (MAD).
    If MAD is zero, standard deviation is used as a fallback. Missing months
    remain missing and are not interpreted as zero-valued observations.
    """
    required = {entity_column, "Date", value_column}
    missing = required.difference(monthly_frame.columns)
    if missing:
        raise ValueError("Anomaly input is missing columns: " + ", ".join(sorted(missing)))
    if monthly_frame.empty:
        return pd.DataFrame()

    source = monthly_frame[[entity_column, "Date", value_column]].copy()
    source["Date"] = pd.to_datetime(source["Date"], errors="coerce")
    source[value_column] = pd.to_numeric(source[value_column], errors="coerce")
    source = source.dropna(subset=[entity_column, "Date", value_column])
    if source.empty:
        return pd.DataFrame()

    source["Date"] = source["Date"].dt.to_period("M").dt.to_timestamp()
    source = (
        source.groupby([entity_column, "Date"], as_index=False)[value_column]
        .sum()
        .sort_values([entity_column, "Date"])
    )
    output = []

    for entity, entity_frame in source.groupby(entity_column, sort=False):
        entity_frame = entity_frame.set_index("Date").sort_index()
        full_months = pd.date_range(entity_frame.index.min(), entity_frame.index.max(), freq="MS")
        values = entity_frame[value_column].reindex(full_months)
        prior = values.shift(1)
        rolling = prior.rolling(window=baseline_months, min_periods=min_history)
        median = rolling.median()
        mad = rolling.apply(
            lambda arr: float(np.median(np.abs(arr - np.median(arr)))),
            raw=True,
        )
        mean = rolling.mean()
        std = rolling.std(ddof=0)

        for date, actual in values.dropna().items():
            baseline_median = median.loc[date]
            if pd.isna(baseline_median):
                continue
            mad_value = mad.loc[date]
            std_value = std.loc[date]
            if pd.notna(mad_value) and mad_value > 0:
                score = 0.6745 * (actual - baseline_median) / mad_value
                score_method = "Median absolute deviation"
            elif pd.notna(std_value) and std_value > 0:
                score = (actual - mean.loc[date]) / std_value
                score_method = "Standard deviation fallback"
            else:
                # A departure from a perfectly flat baseline is at least a critical signal.
                score = (3.5 if actual > baseline_median else -3.5) if actual != baseline_median else 0.0
                score_method = "Constant-baseline fallback"

            abs_score = abs(float(score))
            if abs_score >= 3.5:
                severity = "Critical"
            elif abs_score >= 2.5:
                severity = "High"
            elif abs_score >= 2.0:
                severity = "Moderate"
            else:
                continue

            deviation = (actual / baseline_median - 1) * 100 if baseline_median != 0 else np.nan
            baseline_start = date - pd.DateOffset(months=baseline_months)
            baseline_count = int(prior.loc[(prior.index < date) & (prior.index >= baseline_start)].count())
            output.append({
                "Date": date,
                entity_column: entity,
                "Actual value (US$ M)": float(actual),
                "Historical median (US$ M)": float(baseline_median),
                "Deviation (%)": float(deviation) if pd.notna(deviation) else np.nan,
                "Robust Z-score": float(score),
                "Absolute anomaly score": abs(float(score)),
                "Direction": "Above baseline" if actual > baseline_median else "Below baseline" if actual < baseline_median else "At baseline",
                "Severity": severity,
                "Baseline observations": baseline_count,
                "Scoring method": score_method,
            })

    result = pd.DataFrame(output)
    if not result.empty:
        result = result.sort_values(["Date", "Robust Z-score"], ascending=[False, False]).reset_index(drop=True)
    return result


# COMMIT 19: TRADE VALUE CONTRIBUTION ANALYSIS
@st.cache_data(show_spinner=False, max_entries=32)
def build_contribution_summary(current_frame, prior_frame, group_column):
    """Compare current and prior values by a contributor dimension.

    The result uses an outer join so contributors present in only one period
    remain visible. Percentage growth is left unavailable when the prior value
    is zero or missing; absolute change remains available.
    """
    required = {group_column, "Value_USD_Mn"}
    for frame in (current_frame, prior_frame):
        missing = required.difference(frame.columns)
        if missing:
            raise ValueError(
                "Contribution analysis is missing required columns: "
                + ", ".join(sorted(missing))
            )

    def aggregate(frame, value_name):
        if frame.empty:
            return pd.Series(dtype="float64", name=value_name)
        scoped = frame.dropna(subset=[group_column]).copy()
        if scoped.empty:
            return pd.Series(dtype="float64", name=value_name)
        return scoped.groupby(group_column)["Value_USD_Mn"].sum().rename(value_name)

    current_values = aggregate(current_frame, "Current value (US$ M)")
    prior_values = aggregate(prior_frame, "Prior value (US$ M)")

    # Keep the output schema stable when both frames are empty or every row
    # has a missing contributor key. Without this guard, concat/reset_index()
    # can produce an ``index`` column instead of the expected group column.
    if current_values.empty and prior_values.empty:
        return pd.DataFrame(columns=[
            "Contributor",
            "Current value (US$ M)",
            "Prior value (US$ M)",
            "Change (US$ M)",
            "YoY change (%)",
        ])

    summary = pd.concat([current_values, prior_values], axis=1).fillna(0).reset_index()
    summary = summary.rename(columns={group_column: "Contributor"})
    summary["Change (US$ M)"] = (
        summary["Current value (US$ M)"] - summary["Prior value (US$ M)"]
    )
    prior_positive = summary["Prior value (US$ M)"] > 0
    summary["YoY change (%)"] = np.nan
    summary.loc[prior_positive, "YoY change (%)"] = (
        summary.loc[prior_positive, "Current value (US$ M)"]
        / summary.loc[prior_positive, "Prior value (US$ M)"]
        - 1
    ) * 100
    return summary.sort_values("Change (US$ M)", ascending=False).reset_index(drop=True)


@st.cache_data(show_spinner=False, max_entries=24)
def build_quarterly_summary(frame, selected_months):
    """Aggregate selected monthly records into quarterly values by year.

    The caller supplies the globally selected month numbers. Applying that
    same month set to every year keeps historical quarter comparisons aligned.
    """
    columns = [
        "Year", "QuarterNum", "Quarter", "Value_USD_Mn", "Value_USD_Bn",
        "Record Count", "Months Represented",
    ]
    if frame.empty or not selected_months:
        return pd.DataFrame(columns=columns)

    scoped = frame.loc[frame["MonthNum"].isin(selected_months)].copy()
    if scoped.empty:
        return pd.DataFrame(columns=columns)

    scoped["QuarterNum"] = ((scoped["MonthNum"].astype(int) - 1) // 3) + 1
    scoped["Quarter"] = "Q" + scoped["QuarterNum"].astype(str)
    summary = (
        scoped.groupby(["Year", "QuarterNum", "Quarter"], as_index=False)
        .agg(
            Value_USD_Mn=("Value_USD_Mn", "sum"),
            **{
                "Record Count": ("Value_USD_Mn", "size"),
                "Months Represented": ("MonthNum", "nunique"),
            },
        )
    )
    summary["Value_USD_Bn"] = summary["Value_USD_Mn"] / 1000
    return summary[columns].sort_values(
        ["Year", "QuarterNum"], kind="stable"
    ).reset_index(drop=True)


def compact_height(rows, min_height=120, max_height=440):
    return min(max_height, max(min_height, 42 + rows * 35))


def select_months_for_flows(df, selected_year):
    """Use months common to every loaded flow for fair side-by-side comparisons."""
    year_data = df.loc[df["Year"].eq(selected_year), ["Trade Flow", "MonthNum"]]
    if year_data.empty:
        return []
    flow_month_sets = [
        set(group["MonthNum"].dropna().astype(int).unique().tolist())
        for _, group in year_data.groupby("Trade Flow", sort=True)
    ]
    flow_month_sets = [months for months in flow_month_sets if months]
    if not flow_month_sets:
        return []
    common = set.intersection(*flow_month_sets)
    return sorted(common if common else set.union(*flow_month_sets))


@st.cache_data(show_spinner=False, max_entries=24)
def build_commodity_ledger(current_data, prior_data, commodity_names, available_flows):
    rows = []
    has_imports = "Imports" in available_flows
    has_exports = "Exports" in available_flows
    for commodity in commodity_names:
        cur = current_data[current_data["Commodity"] == commodity]
        prev = prior_data[prior_data["Commodity"] == commodity]
        recorded = cur["Value_USD_Mn"].sum()
        prior_recorded = prev["Value_USD_Mn"].sum()
        import_value = cur.loc[cur["Trade Flow"] == "Imports", "Value_USD_Mn"].sum() if has_imports else np.nan
        export_value = cur.loc[cur["Trade Flow"] == "Exports", "Value_USD_Mn"].sum() if has_exports else np.nan
        prior_import = prev.loc[prev["Trade Flow"] == "Imports", "Value_USD_Mn"].sum() if has_imports else np.nan
        prior_export = prev.loc[prev["Trade Flow"] == "Exports", "Value_USD_Mn"].sum() if has_exports else np.nan
        balance = export_value - import_value if has_imports and has_exports else np.nan
        rows.append({
            "Commodity": commodity,
            "Commodity category": cur["Commodity Category"].iloc[0] if not cur.empty else "—",
            "Recorded value (US$ B)": recorded / 1000,
            "Imports (US$ B)": import_value / 1000 if has_imports else np.nan,
            "Exports (US$ B)": export_value / 1000 if has_exports else np.nan,
            "Export − import (US$ B)": balance / 1000 if has_imports and has_exports else np.nan,
            "YoY recorded change (%)": (recorded / prior_recorded - 1) * 100 if prior_recorded > 0 else np.nan,
            "Import YoY (%)": (import_value / prior_import - 1) * 100 if has_imports and prior_import > 0 else np.nan,
            "Export YoY (%)": (export_value / prior_export - 1) * 100 if has_exports and prior_export > 0 else np.nan,
        })
    return pd.DataFrame(rows)


@st.cache_data(show_spinner=False, max_entries=4)
def build_excel_report(
    current_data,
    prior_data,
    filtered_records,
    metadata
):
    """Generate a formatted multi-sheet PetroTrade analytics workbook."""

    output = BytesIO()

    # ---------------------------------------------------------
    # 1. COMMODITY SUMMARY
    # ---------------------------------------------------------

    group_columns = [
        "HS Code",
        "Commodity",
        "Commodity Category",
        "Trade Flow"
    ]

    current_summary = (
        current_data
        .groupby(group_columns, as_index=False)["Value_USD_Mn"]
        .sum()
        .rename(columns={
            "Value_USD_Mn": "Current value (USD Mn)"
        })
    )

    prior_summary = (
        prior_data
        .groupby(group_columns, as_index=False)["Value_USD_Mn"]
        .sum()
        .rename(columns={
            "Value_USD_Mn": "Comparable prior value (USD Mn)"
        })
    )

    commodity_summary = current_summary.merge(
        prior_summary,
        on=group_columns,
        how="left"
    )

    commodity_summary["YoY change (%)"] = np.nan
    valid = commodity_summary["Comparable prior value (USD Mn)"].gt(0)
    commodity_summary.loc[valid, "YoY change (%)"] = (
        commodity_summary.loc[valid, "Current value (USD Mn)"]
        / commodity_summary.loc[valid, "Comparable prior value (USD Mn)"]
        - 1
    ) * 100

    # ---------------------------------------------------------
    # 2. PARTNER MARKET SUMMARY
    # ---------------------------------------------------------

    valid_partners = named_rows(current_data)
    partner_summary = (
        valid_partners
        .groupby(["DisplayCountry", "Trade Flow"], as_index=False)["Value_USD_Mn"]
        .sum()
        .rename(columns={
            "DisplayCountry": "Partner market",
            "Value_USD_Mn": "Recorded value (USD Mn)"
        })
        .sort_values("Recorded value (USD Mn)", ascending=False)
    )

    # ---------------------------------------------------------
    # 3. TRADE FLOW SUMMARY
    # ---------------------------------------------------------

    flow_summary = (
        current_data
        .groupby("Trade Flow", as_index=False)["Value_USD_Mn"]
        .sum()
        .rename(columns={"Value_USD_Mn": "Recorded value (USD Mn)"})
    )

    # ---------------------------------------------------------
    # 4. MONTHLY TRENDS
    # ---------------------------------------------------------

    monthly_summary = (
        current_data
        .groupby(["MonthNum", "Month", "Commodity", "Trade Flow"], as_index=False)["Value_USD_Mn"]
        .sum()
        .sort_values(["MonthNum", "Commodity", "Trade Flow"])
    )

    # ---------------------------------------------------------
    # 5. EXECUTIVE SUMMARY
    # ---------------------------------------------------------

    executive_summary = pd.DataFrame(
        list(metadata.items()),
        columns=["Metric", "Value"]
    )

    # ---------------------------------------------------------
    # 6. WORKBOOK GUIDE (NEW ENHANCEMENT)
    # ---------------------------------------------------------

    workbook_guide = pd.DataFrame(
        [
            ("How to use", "Start here", "This sheet explains the workbook tabs, key measures and colour cues."),
            ("Workbook tabs", "Executive Summary", "Selected reporting scope, headline totals, comparison figures and source metadata."),
            ("Workbook tabs", "Commodity Summary", "Current and comparable prior values, grouped by HS code, commodity and trade flow."),
            ("Workbook tabs", "Partner Markets", "Recorded trade value by partner market and trade flow, sorted from highest to lowest value."),
            ("Workbook tabs", "Trade Flow Summary", "Recorded value grouped by the trade-flow label available in the loaded data."),
            ("Workbook tabs", "Monthly Trends", "Monthly value totals by commodity and trade flow, with month number retained for sorting."),
            ("Workbook tabs", "Filtered Records", "Source observations remaining after the current app filters are applied."),
            ("Key measure", "YoY change (%)", "Calculated as (current value / comparable prior value - 1) × 100. A value is shown only when the comparable prior value is greater than zero."),
            ("Units", "USD Mn", "Values are expressed in US$ million where the column heading says USD Mn."),
            ("Units", "US$ B", "Values are expressed in US$ billion where the column heading says US$ B."),
            ("Comparison", "Comparable prior period", "The app compares the selected months with the same months in the prior year; check the Executive Summary for the selected reporting period."),
            ("Trade direction", "Direction not verified", "This label is retained when the source data has not been confirmed as imports or exports. It should not be interpreted as either flow."),
            ("Colour cue", "Green YoY cell", "Positive year-on-year change."),
            ("Colour cue", "Red YoY cell", "Negative year-on-year change."),
            ("Colour cue", "Blank YoY cell", "No comparable positive prior-period value was available; blank does not mean zero change."),
            ("Interpretation", "Scope", "Commodity groups are based on the HS chapters selected in the app. They are broad analytical groupings, not a complete product-level definition of petrochemicals."),
        ],
        columns=["Section", "Field / sheet", "Explanation"]
    )

    # ---------------------------------------------------------
    # 7. WRITE EXCEL WORKBOOK
    # ---------------------------------------------------------

    with pd.ExcelWriter(output, engine="openpyxl") as writer:

        # Put the guide first so the workbook is self-explanatory when opened.
        workbook_guide.to_excel(writer, sheet_name="Workbook Guide", index=False)
        executive_summary.to_excel(writer, sheet_name="Executive Summary", index=False)
        commodity_summary.to_excel(writer, sheet_name="Commodity Summary", index=False)
        partner_summary.to_excel(writer, sheet_name="Partner Markets", index=False)
        flow_summary.to_excel(writer, sheet_name="Trade Flow Summary", index=False)
        monthly_summary.to_excel(writer, sheet_name="Monthly Trends", index=False)
        filtered_records.to_excel(writer, sheet_name="Filtered Records", index=False)

        # -----------------------------------------------------
        # WORKBOOK FORMATTING
        # -----------------------------------------------------

        from openpyxl.styles import Font, PatternFill, Border, Side, Alignment
        from openpyxl.formatting.rule import CellIsRule

        header_fill = PatternFill(fill_type="solid", fgColor="172A3A")
        header_font = Font(bold=True, color="FFFFFF", size=10)
        positive_fill = PatternFill(fill_type="solid", fgColor="E2F0D9")
        negative_fill = PatternFill(fill_type="solid", fgColor="FCE4D6")
        thin_border = Border(bottom=Side(style="thin", color="D9DDE3"))

        for worksheet in writer.book.worksheets:
            worksheet.freeze_panes = "A2"

            if worksheet.max_row >= 1 and worksheet.max_column >= 1:
                worksheet.auto_filter.ref = worksheet.dimensions

            for cell in worksheet[1]:
                cell.fill = header_fill
                cell.font = header_font
                cell.alignment = Alignment(
                    horizontal="center",
                    vertical="center",
                    wrap_text=True
                )

            worksheet.row_dimensions[1].height = 26

            headers = {
                cell.column: str(cell.value)
                for cell in worksheet[1]
            }

            for col_index, header in headers.items():
                column_letter = worksheet.cell(row=1, column=col_index).column_letter

                max_length = max(
                    len(str(worksheet.cell(row=row, column=col_index).value or ""))
                    for row in range(1, worksheet.max_row + 1)
                )

                worksheet.column_dimensions[column_letter].width = min(
                    max(max_length + 3, 13),
                    42
                )

                for row in range(2, worksheet.max_row + 1):
                    cell = worksheet.cell(row=row, column=col_index)
                    cell.border = thin_border
                    cell.alignment = Alignment(vertical="top")

                    if "(USD Mn)" in header or "(US$ million)" in header:
                        cell.number_format = '#,##0.00;[Red]-#,##0.00'
                    elif "(US$ B)" in header:
                        cell.number_format = '#,##0.000;[Red]-#,##0.000'
                    elif "(%)" in header:
                        # Percentage values are stored as 11.5, not 0.115.
                        cell.number_format = '0.0"%"'

                # Highlight positive and negative year-on-year changes in Excel.
                header_lower = header.lower()
                is_growth_column = (
                    "(%)" in header
                    and ("yoy" in header_lower or "year-on-year" in header_lower)
                )
                if is_growth_column and worksheet.max_row >= 2:
                    data_range = (
                        f"{column_letter}2:{column_letter}{worksheet.max_row}"
                    )
                    worksheet.conditional_formatting.add(
                        data_range,
                        CellIsRule(
                            operator="greaterThan",
                            formula=["0"],
                            fill=positive_fill
                        )
                    )
                    worksheet.conditional_formatting.add(
                        data_range,
                        CellIsRule(
                            operator="lessThan",
                            formula=["0"],
                            fill=negative_fill
                        )
                    )

        # Make the guide comfortable to read without excessively wide columns.
        guide_sheet = writer.book["Workbook Guide"]
        guide_sheet.column_dimensions["A"].width = 20
        guide_sheet.column_dimensions["B"].width = 30
        guide_sheet.column_dimensions["C"].width = 92
        for row in range(2, guide_sheet.max_row + 1):
            guide_sheet.row_dimensions[row].height = 32
            for cell in guide_sheet[row]:
                cell.alignment = Alignment(vertical="top", wrap_text=True)

    output.seek(0)
    return output.getvalue()



@st.cache_data(show_spinner=False, max_entries=4)
def build_partner_comparison_report(summary, monthly, commodity, metadata):
    """Create a formatted Excel workbook for the currently selected market pair."""
    output = BytesIO()
    report_info = pd.DataFrame(metadata, columns=["Report item", "Details"])

    with pd.ExcelWriter(output, engine="openpyxl") as writer:
        summary.to_excel(writer, sheet_name="Comparison Summary", index=False)
        monthly.to_excel(writer, sheet_name="Monthly Trends", index=False)
        commodity.to_excel(writer, sheet_name="Commodity Breakdown", index=False)
        report_info.to_excel(writer, sheet_name="Report Information", index=False)

        from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
        from openpyxl.formatting.rule import CellIsRule

        header_fill = PatternFill(fill_type="solid", fgColor="17263D")
        header_font = Font(bold=True, color="FFFFFF", size=10)
        positive_fill = PatternFill(fill_type="solid", fgColor="D9EDE6")
        negative_fill = PatternFill(fill_type="solid", fgColor="F8DDDF")
        alternating_fill = PatternFill(fill_type="solid", fgColor="F3F6FA")
        bottom_border = Border(bottom=Side(style="thin", color="D8E0EA"))

        for worksheet in writer.book.worksheets:
            worksheet.freeze_panes = "A2"
            worksheet.sheet_properties.tabColor = "55D7C4"
            if worksheet.max_row >= 1 and worksheet.max_column >= 1:
                worksheet.auto_filter.ref = worksheet.dimensions

            for cell in worksheet[1]:
                cell.fill = header_fill
                cell.font = header_font
                cell.alignment = Alignment(
                    horizontal="center", vertical="center", wrap_text=True
                )
            worksheet.row_dimensions[1].height = 28

            headers = {
                cell.column: str(cell.value or "") for cell in worksheet[1]
            }
            for col_index, header in headers.items():
                letter = worksheet.cell(row=1, column=col_index).column_letter
                max_length = max(
                    len(str(worksheet.cell(row=row, column=col_index).value or ""))
                    for row in range(1, worksheet.max_row + 1)
                )
                worksheet.column_dimensions[letter].width = min(
                    max(max_length + 3, 14), 46
                )

                for row in range(2, worksheet.max_row + 1):
                    cell = worksheet.cell(row=row, column=col_index)
                    cell.border = bottom_border
                    cell.alignment = Alignment(vertical="top", wrap_text=False)
                    if row % 2 == 0:
                        cell.fill = alternating_fill

                    header_lower = header.lower()
                    if "(us$ b)" in header_lower or "(us$ billion)" in header_lower:
                        cell.number_format = '#,##0.000;[Red]-#,##0.000'
                    elif "(%)" in header_lower:
                        # Percentages are stored as values such as 12.5, not 0.125.
                        cell.number_format = '0.0"%";[Red]-0.0"%"'

                is_yoy_column = (
                    "yoy" in header.lower()
                    or "year-on-year" in header.lower()
                ) and "(%)" in header
                if is_yoy_column and worksheet.max_row >= 2:
                    data_range = f"{letter}2:{letter}{worksheet.max_row}"
                    worksheet.conditional_formatting.add(
                        data_range,
                        CellIsRule(
                            operator="greaterThan", formula=["0"], fill=positive_fill
                        ),
                    )
                    worksheet.conditional_formatting.add(
                        data_range,
                        CellIsRule(
                            operator="lessThan", formula=["0"], fill=negative_fill
                        ),
                    )

        info_sheet = writer.book["Report Information"]
        info_sheet.column_dimensions["A"].width = 30
        info_sheet.column_dimensions["B"].width = 100
        for row in range(2, info_sheet.max_row + 1):
            info_sheet.row_dimensions[row].height = 32
            for cell in info_sheet[row]:
                cell.alignment = Alignment(vertical="top", wrap_text=True)

    output.seek(0)
    return output.getvalue()



# =============================================================================
# COMMIT 30: EXECUTIVE TRADE INTELLIGENCE PDF REPORTS
# =============================================================================
class _PTPDFBarChart:
    """Small vector horizontal bar chart drawn directly into a ReportLab PDF."""
    def __init__(self, Flowable, title, rows, value_suffix="M"):
        self._Flowable = Flowable
        self.title = title
        self.rows = [(str(label), float(value)) for label, value in rows if pd.notna(value)]
        self.value_suffix = value_suffix
        self.height = 142
        self.width = 480

    def as_flowable(self):
        from reportlab.lib import colors
        class ChartFlowable(self._Flowable):
            def __init__(chart_self, owner):
                super().__init__()
                chart_self.owner = owner
                chart_self.height = owner.height

            def wrap(chart_self, availWidth, availHeight):
                chart_self.width = availWidth
                return availWidth, chart_self.height

            def draw(chart_self):
                c = chart_self.canv
                o = chart_self.owner
                c.saveState()
                c.setFillColor(colors.HexColor("#17263D"))
                c.setFont("Helvetica-Bold", 9)
                c.drawString(0, o.height - 12, o.title[:105])
                plot_top = o.height - 29
                row_h = 18
                label_w = min(148, chart_self.width * 0.34)
                plot_w = max(100, chart_self.width - label_w - 64)
                max_v = max([v for _, v in o.rows] + [0.0])
                if max_v <= 0:
                    c.setFillColor(colors.HexColor("#667085"))
                    c.setFont("Helvetica", 8)
                    c.drawString(0, plot_top - 20, "No comparable positive values are available for this chart.")
                    c.restoreState()
                    return
                for i, (label, value) in enumerate(o.rows[:5]):
                    y = plot_top - (i + 1) * row_h
                    c.setFillColor(colors.HexColor("#475467"))
                    c.setFont("Helvetica", 7.2)
                    short_label = label if len(label) <= 25 else label[:22] + "..."
                    c.drawString(0, y + 3, short_label)
                    c.setFillColor(colors.HexColor("#E9EEF6"))
                    c.roundRect(label_w, y, plot_w, 9, 3, stroke=0, fill=1)
                    c.setFillColor(colors.HexColor("#5B8DEF"))
                    c.roundRect(label_w, y, max(1, plot_w * value / max_v), 9, 3, stroke=0, fill=1)
                    c.setFillColor(colors.HexColor("#344054"))
                    c.setFont("Helvetica", 7)
                    c.drawRightString(chart_self.width, y + 2, f"{value:,.1f}{o.value_suffix}")
                c.restoreState()
        return ChartFlowable(self)


class _PTPDFLineChart:
    """Compact multi-series monthly line chart using vector PDF drawing."""
    def __init__(self, Flowable, title, series, y_label=""):
        self._Flowable = Flowable
        self.title = title
        self.series = series
        self.y_label = y_label
        self.height = 176
        self.width = 480

    def as_flowable(self):
        from reportlab.lib import colors
        class ChartFlowable(self._Flowable):
            def __init__(chart_self, owner):
                super().__init__()
                chart_self.owner = owner
                chart_self.height = owner.height

            def wrap(chart_self, availWidth, availHeight):
                chart_self.width = availWidth
                return availWidth, chart_self.height

            def draw(chart_self):
                c = chart_self.canv
                o = chart_self.owner
                c.saveState()
                c.setFillColor(colors.HexColor("#17263D"))
                c.setFont("Helvetica-Bold", 9)
                c.drawString(0, o.height - 12, o.title[:105])
                valid = [(name, [(pd.Timestamp(d), float(v)) for d, v in points if pd.notna(v)])
                         for name, points in o.series]
                valid = [(name, pts) for name, pts in valid if len(pts) >= 2]
                if not valid:
                    c.setFillColor(colors.HexColor("#667085"))
                    c.setFont("Helvetica", 8)
                    c.drawString(0, o.height - 38, "Price observations are unavailable for the selected reporting cut-off.")
                    c.restoreState()
                    return
                all_dates = [d for _, pts in valid for d, _ in pts]
                all_values = [v for _, pts in valid for _, v in pts]
                min_x, max_x = min(all_dates), max(all_dates)
                min_y, max_y = min(all_values), max(all_values)
                if max_y == min_y:
                    max_y += 1
                    min_y -= 1
                left, right = 38, chart_self.width - 12
                bottom, top = 30, o.height - 38
                plot_w, plot_h = right - left, top - bottom
                c.setStrokeColor(colors.HexColor("#D0D5DD"))
                c.setLineWidth(0.45)
                for tick in range(5):
                    y = bottom + plot_h * tick / 4
                    value = min_y + (max_y - min_y) * tick / 4
                    c.line(left, y, right, y)
                    c.setFillColor(colors.HexColor("#667085"))
                    c.setFont("Helvetica", 6.5)
                    c.drawRightString(left - 5, y - 2, f"{value:,.0f}")
                span_days = max(1, (max_x - min_x).days)
                palette = ["#5B8DEF", "#F2B84B", "#35A98A", "#9275D8"]
                for idx, (name, pts) in enumerate(valid):
                    color = colors.HexColor(palette[idx % len(palette)])
                    coords = []
                    for date, val in pts:
                        x = left + ((date - min_x).days / span_days) * plot_w
                        y = bottom + ((val - min_y) / (max_y - min_y)) * plot_h
                        coords.append((x, y))
                    c.setStrokeColor(color)
                    c.setLineWidth(1.5)
                    path = c.beginPath()
                    path.moveTo(*coords[0])
                    for x, y in coords[1:]:
                        path.lineTo(x, y)
                    c.drawPath(path, stroke=1, fill=0)
                    c.setFillColor(color)
                    for x, y in coords[-min(5, len(coords)):]:
                        c.circle(x, y, 1.5, stroke=0, fill=1)
                c.setFillColor(colors.HexColor("#667085"))
                c.setFont("Helvetica", 6.5)
                c.drawString(left, 16, min_x.strftime("%b %Y"))
                c.drawRightString(right, 16, max_x.strftime("%b %Y"))
                legend_x, legend_y = left, o.height - 26
                for idx, (name, _) in enumerate(valid):
                    color = colors.HexColor(palette[idx % len(palette)])
                    c.setFillColor(color)
                    c.circle(legend_x, legend_y, 2.5, stroke=0, fill=1)
                    c.setFillColor(colors.HexColor("#475467"))
                    c.setFont("Helvetica", 6.5)
                    c.drawString(legend_x + 6, legend_y - 2, name[:22])
                    legend_x += max(85, 6 * len(name) + 22)
                c.restoreState()
        return ChartFlowable(self)


@st.cache_data(show_spinner=False, max_entries=8)
def build_executive_trade_pdf(
    current_frame,
    prior_frame,
    price_frame,
    ppac_monthly_frame,
    ppac_annual_frame,
    ppac_lpg_frame,
    ppac_state_annual_frame,
    metadata,
    report_mode,
):
    """Generate a filter-aware 3-page or 6-page PetroTrade PDF report."""
    try:
        from reportlab.lib import colors
        from reportlab.lib.enums import TA_LEFT, TA_RIGHT
        from reportlab.lib.pagesizes import A4
        from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
        from reportlab.lib.units import mm
        from reportlab.platypus import (
            SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle,
            PageBreak, HRFlowable, KeepTogether, Flowable,
        )
        from xml.sax.saxutils import escape
    except ImportError as exc:
        raise RuntimeError("PDF export requires ReportLab. Install it with `pip install reportlab`.") from exc

    output = BytesIO()
    doc = SimpleDocTemplate(
        output, pagesize=A4,
        rightMargin=15 * mm, leftMargin=15 * mm,
        topMargin=17 * mm, bottomMargin=17 * mm,
        title="PetroTrade Intelligence - Executive Trade Report",
        author="PetroTrade Intelligence",
    )
    styles = getSampleStyleSheet()
    styles.add(ParagraphStyle(
        name="PTReportTitle", parent=styles["Title"], fontName="Helvetica-Bold",
        fontSize=23, leading=27, textColor=colors.HexColor("#17263D"),
        alignment=TA_LEFT, spaceAfter=5,
    ))
    styles.add(ParagraphStyle(
        name="PTReportSub", parent=styles["Normal"], fontName="Helvetica",
        fontSize=9, leading=13, textColor=colors.HexColor("#667085"), spaceAfter=9,
    ))
    styles.add(ParagraphStyle(
        name="PTSection", parent=styles["Heading2"], fontName="Helvetica-Bold",
        fontSize=13, leading=16, textColor=colors.HexColor("#17263D"),
        spaceBefore=5, spaceAfter=6,
    ))
    styles.add(ParagraphStyle(
        name="PTSubsection", parent=styles["Heading3"], fontName="Helvetica-Bold",
        fontSize=9, leading=12, textColor=colors.HexColor("#344054"),
        spaceBefore=5, spaceAfter=4,
    ))
    styles.add(ParagraphStyle(
        name="PTBody", parent=styles["BodyText"], fontName="Helvetica",
        fontSize=8.1, leading=11.3, textColor=colors.HexColor("#344054"), spaceAfter=4,
    ))
    styles.add(ParagraphStyle(
        name="PTSmall", parent=styles["BodyText"], fontName="Helvetica",
        fontSize=7, leading=9, textColor=colors.HexColor("#667085"), spaceAfter=3,
    ))
    styles.add(ParagraphStyle(
        name="PTTable", parent=styles["BodyText"], fontName="Helvetica",
        fontSize=6.9, leading=8.5, textColor=colors.HexColor("#344054"),
    ))
    styles.add(ParagraphStyle(
        name="PTTableHead", parent=styles["BodyText"], fontName="Helvetica-Bold",
        fontSize=6.9, leading=8.5, textColor=colors.white,
    ))

    navy = colors.HexColor("#17263D")
    blue = colors.HexColor("#5B8DEF")
    pale = colors.HexColor("#EEF3FA")
    muted = colors.HexColor("#667085")
    white = colors.white

    def para(text, style="PTBody"):
        return Paragraph(escape(str(text)).replace("\n", "<br/>"), styles[style])

    def money_mn(value):
        if value is None or pd.isna(value):
            return "Not available"
        value = float(value)
        return f"US${value / 1000:,.2f}B" if abs(value) >= 1000 else f"US${value:,.1f}M"

    def pct(value):
        return "Not available" if value is None or pd.isna(value) else f"{float(value):+,.1f}%"

    def fmt_num(value, decimals=1):
        return "Not available" if value is None or pd.isna(value) else f"{float(value):,.{decimals}f}"

    def pdf_table(headers, rows, widths=None, font_size=6.9):
        matrix = [[para(h, "PTTableHead") for h in headers]]
        for row in rows:
            matrix.append([para(cell, "PTTable") for cell in row])
        table = Table(matrix, colWidths=widths, repeatRows=1, hAlign="LEFT")
        table.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), navy),
            ("TEXTCOLOR", (0, 0), (-1, 0), white),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [white, pale]),
            ("GRID", (0, 0), (-1, -1), 0.35, colors.HexColor("#D8E0EA")),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("LEFTPADDING", (0, 0), (-1, -1), 5),
            ("RIGHTPADDING", (0, 0), (-1, -1), 5),
            ("TOPPADDING", (0, 0), (-1, -1), 4),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
        ]))
        return table

    def metric_grid(metrics):
        cells = []
        for label, value, detail in metrics:
            block = Table([
                [para(label.upper(), "PTSmall")],
                [Paragraph(escape(str(value)), ParagraphStyle(
                    name="PTMetricValue", fontName="Helvetica-Bold", fontSize=14,
                    leading=17, textColor=navy,
                ))],
                [para(detail, "PTSmall")],
            ], colWidths=[(doc.width - 18) / 4])
            block.setStyle(TableStyle([
                ("BACKGROUND", (0, 0), (-1, -1), pale),
                ("BOX", (0, 0), (-1, -1), 0.5, colors.HexColor("#D8E0EA")),
                ("LEFTPADDING", (0, 0), (-1, -1), 7),
                ("RIGHTPADDING", (0, 0), (-1, -1), 7),
                ("TOPPADDING", (0, 0), (-1, -1), 5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
            ]))
            cells.append(block)
        grid = Table([cells], colWidths=[(doc.width - 18) / 4] * 4, hAlign="LEFT")
        grid.setStyle(TableStyle([
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("LEFTPADDING", (0, 0), (-1, -1), 0),
            ("RIGHTPADDING", (0, 0), (-1, -1), 6),
            ("TOPPADDING", (0, 0), (-1, -1), 0),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 0),
        ]))
        return grid

    def add_section(story, title, note=None):
        story.append(para(title, "PTSection"))
        if note:
            story.append(para(note, "PTSmall"))

    current = current_frame.copy() if current_frame is not None else pd.DataFrame()
    prior = prior_frame.copy() if prior_frame is not None else pd.DataFrame()
    price_data = price_frame.copy() if price_frame is not None else pd.DataFrame()
    ppac_monthly = ppac_monthly_frame.copy() if ppac_monthly_frame is not None else pd.DataFrame()
    ppac_annual = ppac_annual_frame.copy() if ppac_annual_frame is not None else pd.DataFrame()
    ppac_lpg = ppac_lpg_frame.copy() if ppac_lpg_frame is not None else pd.DataFrame()
    ppac_state = ppac_state_annual_frame.copy() if ppac_state_annual_frame is not None else pd.DataFrame()

    current_total = float(current["Value_USD_Mn"].sum()) if not current.empty else np.nan
    prior_total = float(prior["Value_USD_Mn"].sum()) if not prior.empty else np.nan
    yoy = (current_total / prior_total - 1) * 100 if pd.notna(prior_total) and prior_total > 0 else np.nan

    commodity_current = current.groupby("Commodity", as_index=False)["Value_USD_Mn"].sum() if not current.empty else pd.DataFrame(columns=["Commodity", "Value_USD_Mn"])
    commodity_current = commodity_current.sort_values("Value_USD_Mn", ascending=False)
    partner_current_frame = current.copy()
    if "CountryKey" in partner_current_frame.columns:
        partner_current_frame = partner_current_frame[~partner_current_frame["CountryKey"].isin(EXCLUDED_MARKETS)]
    partner_current = partner_current_frame.groupby("DisplayCountry", as_index=False)["Value_USD_Mn"].sum() if not partner_current_frame.empty else pd.DataFrame(columns=["DisplayCountry", "Value_USD_Mn"])
    partner_current = partner_current.sort_values("Value_USD_Mn", ascending=False)

    def comparable_movers(now_frame, old_frame, column):
        if now_frame.empty or old_frame.empty:
            return pd.DataFrame(columns=[column, "Current", "Prior", "Change", "YoY"])
        now_values = now_frame.groupby(column)["Value_USD_Mn"].sum().rename("Current")
        old_values = old_frame.groupby(column)["Value_USD_Mn"].sum().rename("Prior")
        result = pd.concat([now_values, old_values], axis=1, join="inner").reset_index()
        if result.empty:
            return pd.DataFrame(columns=[column, "Current", "Prior", "Change", "YoY"])
        result["Change"] = result["Current"] - result["Prior"]
        result["YoY"] = np.where(result["Prior"] > 0, (result["Change"] / result["Prior"]) * 100, np.nan)
        return result.sort_values("Change", ascending=False).reset_index(drop=True)

    commodity_movers = comparable_movers(current, prior, "Commodity")
    partner_prior_frame = prior.copy()
    if "CountryKey" in partner_prior_frame.columns:
        partner_prior_frame = partner_prior_frame[~partner_prior_frame["CountryKey"].isin(EXCLUDED_MARKETS)]
    partner_movers = comparable_movers(partner_current_frame, partner_prior_frame, "DisplayCountry")

    top_commodity = commodity_current.iloc[0] if not commodity_current.empty else None
    top_partner = partner_current.iloc[0] if not partner_current.empty else None
    top5_market_share = (
        partner_current.head(5)["Value_USD_Mn"].sum() / partner_current["Value_USD_Mn"].sum() * 100
        if not partner_current.empty and partner_current["Value_USD_Mn"].sum() > 0 else np.nan
    )

    price_series = ["Crude oil, average", "Crude oil, Brent", "Crude oil, Dubai", "Crude oil, WTI"]
    price_summary_rows = []
    price_chart_series = []
    if not price_data.empty and {"Date", "Commodity", "Price", "Unit"}.issubset(price_data.columns):
        price_data["Date"] = pd.to_datetime(price_data["Date"], errors="coerce")
        price_data["Price"] = pd.to_numeric(price_data["Price"], errors="coerce")
        report_cutoff = pd.to_datetime(metadata.get("report_cutoff"), errors="coerce")
        price_data = price_data.dropna(subset=["Date", "Price"])
        if pd.notna(report_cutoff):
            price_data = price_data[price_data["Date"] <= report_cutoff]
        for benchmark in price_series:
            series_frame = price_data[price_data["Commodity"] == benchmark].sort_values("Date")
            if series_frame.empty:
                continue
            latest = series_frame.iloc[-1]
            latest_date = latest["Date"]
            previous_month = series_frame.loc[series_frame["Date"] == latest_date - pd.DateOffset(months=1), "Price"]
            previous_year = series_frame.loc[series_frame["Date"] == latest_date - pd.DateOffset(months=12), "Price"]
            mom = (float(latest["Price"]) / float(previous_month.iloc[-1]) - 1) * 100 if len(previous_month) and previous_month.iloc[-1] != 0 else np.nan
            yoy_price = (float(latest["Price"]) / float(previous_year.iloc[-1]) - 1) * 100 if len(previous_year) and previous_year.iloc[-1] != 0 else np.nan
            price_summary_rows.append((benchmark, latest_date.strftime("%b %Y"), fmt_num(latest["Price"], 2), str(latest["Unit"]), pct(mom), pct(yoy_price)))
            trend = series_frame.tail(36)
            price_chart_series.append((benchmark.replace("Crude oil, ", ""), list(zip(trend["Date"].tolist(), trend["Price"].tolist()))))

    # PPAC context datasets retain source frequency and units.
    ppac_monthly_latest_date = None
    ppac_monthly_top = pd.DataFrame()
    if not ppac_monthly.empty and {"Date", "Product", "Quantity"}.issubset(ppac_monthly.columns):
        ppac_monthly["Date"] = pd.to_datetime(ppac_monthly["Date"], errors="coerce")
        ppac_monthly["Quantity"] = pd.to_numeric(ppac_monthly["Quantity"], errors="coerce")
        ppac_monthly = ppac_monthly.dropna(subset=["Date", "Quantity", "Product"])
        if not ppac_monthly.empty:
            ppac_monthly_latest_date = ppac_monthly["Date"].max()
            ppac_monthly_top = ppac_monthly[ppac_monthly["Date"] == ppac_monthly_latest_date].sort_values("Quantity", ascending=False).head(6)

    annual_fy = None
    ppac_annual_top = pd.DataFrame()
    if not ppac_annual.empty and {"FinancialYear", "Product", "Consumption"}.issubset(ppac_annual.columns):
        ppac_annual["Consumption"] = pd.to_numeric(ppac_annual["Consumption"], errors="coerce")
        annual_clean = ppac_annual.dropna(subset=["FinancialYear", "Product", "Consumption"]).copy()
        annual_clean = annual_clean[~annual_clean["Product"].astype(str).str.strip().str.lower().isin({"all india", "total", "all products"})]
        if not annual_clean.empty:
            annual_fy = sorted(annual_clean["FinancialYear"].unique(), key=lambda x: int(str(x)[:4]))[-1]
            ppac_annual_top = annual_clean[annual_clean["FinancialYear"] == annual_fy].sort_values("Consumption", ascending=False).head(7)

    lpg_rows = []
    if not ppac_lpg.empty and {"FinancialYear", "Metric", "Value"}.issubset(ppac_lpg.columns):
        ppac_lpg["Value"] = pd.to_numeric(ppac_lpg["Value"], errors="coerce")
        lpg_clean = ppac_lpg.dropna(subset=["FinancialYear", "Metric", "Value"])
        if not lpg_clean.empty:
            latest_lpg_fy = sorted(lpg_clean["FinancialYear"].unique(), key=lambda x: int(str(x)[:4]))[-1]
            wanted = ["LPG production", "LPG consumption", "Imports", "Import dependency percentage of LPG^", "PSU sales"]
            latest_lpg = lpg_clean[lpg_clean["FinancialYear"] == latest_lpg_fy].set_index("Metric")
            for metric in wanted:
                if metric in latest_lpg.index:
                    row = latest_lpg.loc[metric]
                    lpg_rows.append((metric, fmt_num(row["Value"], 2), str(row["Unit"]), str(latest_lpg_fy)))

    state_latest_fy = None
    state_top = pd.DataFrame()
    if not ppac_state.empty and {"FinancialYear", "State", "Sales_TMT"}.issubset(ppac_state.columns):
        ppac_state["Sales_TMT"] = pd.to_numeric(ppac_state["Sales_TMT"], errors="coerce")
        state_clean = ppac_state.dropna(subset=["FinancialYear", "State", "Sales_TMT"])
        if not state_clean.empty:
            state_latest_fy = sorted(state_clean["FinancialYear"].unique(), key=lambda x: int(str(x)[:4]))[-1]
            state_top = state_clean[state_clean["FinancialYear"] == state_latest_fy].sort_values("Sales_TMT", ascending=False).head(5)

    generated_label = str(metadata.get("generated_on", ""))
    report_period = str(metadata.get("period_label", "Selected reporting period"))
    prior_period = str(metadata.get("prior_period_label", "Comparable prior year"))
    mode_detailed = str(report_mode).lower().startswith("detailed")
    story = []

    # PAGE 1: Executive summary (both formats)
    story.append(Spacer(1, 8))
    story.append(para("PETROTRADE INTELLIGENCE", "PTSmall"))
    story.append(para("Executive Trade Intelligence Report", "PTReportTitle"))
    story.append(para(f"{report_period}  |  Generated {generated_label}  |  {'Detailed report' if mode_detailed else 'Executive summary'}", "PTReportSub"))
    story.append(HRFlowable(width="100%", thickness=1.5, color=blue, spaceBefore=2, spaceAfter=11))

    metric_data = [
        ("Recorded trade value", money_mn(current_total), "Current applied scope"),
        ("Year-on-year change", pct(yoy), f"Compared with {prior_period}"),
        ("Named partner markets", f"{len(partner_current):,}", "In current period"),
        ("Top-five market share", pct(top5_market_share), "Of named-market value"),
    ]
    story.append(metric_grid(metric_data))
    story.append(Spacer(1, 12))
    add_section(story, "Executive snapshot", "Observations describe the selected records and do not establish causes or predict future results.")
    snapshot_lines = []
    if top_commodity is not None:
        share = (float(top_commodity["Value_USD_Mn"]) / current_total * 100) if current_total > 0 else np.nan
        snapshot_lines.append(f"Leading commodity: <b>{escape(str(top_commodity['Commodity']))}</b> at {money_mn(top_commodity['Value_USD_Mn'])} ({pct(share)} of current recorded value).")
    else:
        snapshot_lines.append("No commodity-level summary is available for this applied selection.")
    if top_partner is not None:
        snapshot_lines.append(f"Leading named partner: <b>{escape(str(top_partner['DisplayCountry']))}</b> at {money_mn(top_partner['Value_USD_Mn'])}.")
    else:
        snapshot_lines.append("No named partner markets are available in the current records.")
    if not commodity_movers.empty:
        commodity_gains = commodity_movers[commodity_movers["Change"] > 0]
        commodity_declines = commodity_movers[commodity_movers["Change"] < 0]
        if not commodity_gains.empty:
            biggest_gain = commodity_gains.sort_values("Change", ascending=False).iloc[0]
            snapshot_lines.append(f"Largest comparable commodity increase: <b>{escape(str(biggest_gain['Commodity']))}</b>, {money_mn(biggest_gain['Change'])} ({pct(biggest_gain['YoY'])}).")
        else:
            snapshot_lines.append("No commodity recorded an absolute increase against its comparable prior-period value.")
        if not commodity_declines.empty:
            biggest_decline = commodity_declines.sort_values("Change", ascending=True).iloc[0]
            snapshot_lines.append(f"Largest comparable commodity decline: <b>{escape(str(biggest_decline['Commodity']))}</b>, {money_mn(biggest_decline['Change'])} ({pct(biggest_decline['YoY'])}).")
        else:
            snapshot_lines.append("No commodity recorded an absolute decline against its comparable prior-period value.")
    else:
        snapshot_lines.append("Commodity movement comparison is unavailable because comparable prior-period observations are not present.")
    if not partner_movers.empty:
        eligible_growth = partner_movers.dropna(subset=["YoY"])
        eligible_growth = eligible_growth[eligible_growth["YoY"] > 0]
        if not eligible_growth.empty:
            fastest = eligible_growth.sort_values("YoY", ascending=False).iloc[0]
            snapshot_lines.append(f"Fastest-growing comparable named partner: <b>{escape(str(fastest['DisplayCountry']))}</b> at {pct(fastest['YoY'])}.")
    for line in snapshot_lines[:5]:
        story.append(Paragraph("• " + line, styles["PTBody"]))

    scope_rows = [
        ("Reporting period", report_period),
        ("Comparable period", prior_period),
        ("Months", str(metadata.get("month_labels", "Not specified"))),
        ("Commodity families", str(metadata.get("categories", "All selected"))),
        ("HS chapters / commodities", str(metadata.get("commodities", "All selected"))),
        ("Partner-market scope", str(metadata.get("market", "All partner markets"))),
        ("Trade-flow coverage", str(metadata.get("flow_status", "Not verified"))),
        ("Filtered DGCIS rows", f"{int(metadata.get('record_count', 0)):,}"),
    ]
    story.append(Spacer(1, 5))
    story.append(pdf_table(["Applied report scope", "Selection"], scope_rows, [doc.width * 0.27, doc.width * 0.73]))

    if mode_detailed:
        story.append(PageBreak())
        # PAGE 2: Commodity performance
        add_section(story, "Commodity performance", "Current-period values are shown beside same-month prior-year comparisons. Growth is only calculated where both periods contain an observation.")
        chart_rows = [(r["Commodity"], r["Value_USD_Mn"]) for _, r in commodity_current.head(6).iterrows()]
        story.append(_PTPDFBarChart(Flowable, "Top commodities by current recorded value", chart_rows).as_flowable())
        commodity_rows = []
        for _, row in commodity_current.head(10).iterrows():
            mover = commodity_movers[commodity_movers["Commodity"] == row["Commodity"]]
            prev = mover.iloc[0]["Prior"] if not mover.empty else np.nan
            growth = mover.iloc[0]["YoY"] if not mover.empty else np.nan
            commodity_rows.append((str(row["Commodity"]), money_mn(row["Value_USD_Mn"]), money_mn(prev), pct(growth)))
        story.append(pdf_table(["Commodity", "Current value", "Prior value", "YoY"], commodity_rows, [doc.width * .37, doc.width * .22, doc.width * .22, doc.width * .19]))
        story.append(Spacer(1, 8))
        add_section(story, "Largest comparable commodity movements")
        movers_rows = []
        if not commodity_movers.empty:
            ordered = pd.concat([commodity_movers.head(5), commodity_movers.tail(5)]).drop_duplicates("Commodity")
            for _, row in ordered.iterrows():
                movers_rows.append((str(row["Commodity"]), money_mn(row["Change"]), pct(row["YoY"])))
        story.append(pdf_table(["Commodity", "Change", "YoY change"], movers_rows or [("Not available", "Not available", "Not available")], [doc.width * .44, doc.width * .28, doc.width * .28]))

        story.append(PageBreak())
        # PAGE 3: Partner market performance
        add_section(story, "Partner-market performance", "Named countries only. Aggregate labels and unspecified partner rows are excluded from market rankings.")
        partner_chart_rows = [(r["DisplayCountry"], r["Value_USD_Mn"]) for _, r in partner_current.head(6).iterrows()]
        story.append(_PTPDFBarChart(Flowable, "Top named partner markets by current recorded value", partner_chart_rows).as_flowable())
        partner_table_rows = []
        for _, row in partner_current.head(10).iterrows():
            mover = partner_movers[partner_movers["DisplayCountry"] == row["DisplayCountry"]]
            prev = mover.iloc[0]["Prior"] if not mover.empty else np.nan
            growth = mover.iloc[0]["YoY"] if not mover.empty else np.nan
            partner_table_rows.append((str(row["DisplayCountry"]), money_mn(row["Value_USD_Mn"]), money_mn(prev), pct(growth)))
        story.append(pdf_table(["Partner market", "Current value", "Prior value", "YoY"], partner_table_rows, [doc.width * .37, doc.width * .22, doc.width * .22, doc.width * .19]))
        story.append(Spacer(1, 8))
        add_section(story, "Largest comparable partner movements")
        partner_move_rows = []
        if not partner_movers.empty:
            ordered = pd.concat([partner_movers.head(5), partner_movers.tail(5)]).drop_duplicates("DisplayCountry")
            for _, row in ordered.iterrows():
                partner_move_rows.append((str(row["DisplayCountry"]), money_mn(row["Change"]), pct(row["YoY"])))
        story.append(pdf_table(["Partner", "Change", "YoY change"], partner_move_rows or [("Not available", "Not available", "Not available")], [doc.width * .44, doc.width * .28, doc.width * .28]))

        story.append(PageBreak())
        # PAGE 4: Global prices
        add_section(story, "Global crude-price context", "World Bank Pink Sheet monthly nominal USD price series. The report uses observations available on or before the end of the selected DGCIS reporting period.")
        if price_chart_series:
            story.append(_PTPDFLineChart(Flowable, "Crude benchmark prices · last 36 available months", price_chart_series, "USD/barrel").as_flowable())
        else:
            story.append(para("World Bank benchmark data is unavailable for the selected reporting cut-off.", "PTBody"))
        story.append(Spacer(1, 5))
        story.append(pdf_table(["Benchmark", "Latest month", "Price", "Source unit", "MoM", "YoY"], price_summary_rows or [("Not available", "—", "—", "—", "—", "—")], [doc.width * x for x in [.22, .15, .13, .18, .16, .16]]))
        story.append(Spacer(1, 10))
        story.append(para("Price observations are monthly benchmark context. They are not equivalent to DGCIS monetary trade values, and the comparison does not establish a causal relationship.", "PTSmall"))

        story.append(PageBreak())
        # PAGE 5: Domestic fundamentals
        add_section(story, "Domestic petroleum fundamentals", "PPAC indicators are reported at their source frequencies. Monthly quantities, annual quantities and state sales are not combined.")
        if not ppac_monthly_top.empty:
            story.append(para(f"Monthly consumption · latest available source month: {ppac_monthly_latest_date:%b %Y} · thousand metric tonnes", "PTSubsection"))
            story.append(pdf_table(["Product", "Quantity (TMT)"], [(r["Product"], fmt_num(r["Quantity"], 1)) for _, r in ppac_monthly_top.iterrows()], [doc.width * .65, doc.width * .35]))
        else:
            story.append(para("PPAC monthly consumption dataset is unavailable.", "PTBody"))
        if not ppac_annual_top.empty:
            story.append(Spacer(1, 7))
            story.append(para(f"Annual consumption · latest financial year in source: {annual_fy} · million metric tonnes", "PTSubsection"))
            story.append(pdf_table(["Product", "Consumption (MMT)"], [(r["Product"], fmt_num(r["Consumption"], 2)) for _, r in ppac_annual_top.iterrows()], [doc.width * .65, doc.width * .35]))
        else:
            story.append(Spacer(1, 5))
            story.append(para("PPAC annual consumption dataset is unavailable.", "PTBody"))
        if lpg_rows:
            story.append(Spacer(1, 7))
            story.append(para("LPG marketing · latest available financial year", "PTSubsection"))
            story.append(pdf_table(["Metric", "Value", "Unit", "FY"], lpg_rows, [doc.width * .35, doc.width * .18, doc.width * .30, doc.width * .17]))
        if not state_top.empty:
            story.append(Spacer(1, 7))
            story.append(para(f"Top state/UT total POL sales · {state_latest_fy} · TMT", "PTSubsection"))
            story.append(pdf_table(["State / UT", "Sales (TMT)"], [(r["State"], fmt_num(r["Sales_TMT"], 1)) for _, r in state_top.iterrows()], [doc.width * .65, doc.width * .35]))

        story.append(PageBreak())
        # PAGE 6: Insights and methodology
        add_section(story, "Automated market insights", "Rule-based observations calculated from the currently applied DGCIS filters.")
        insight_rows = []
        if not commodity_movers.empty:
            commodity_gains = commodity_movers[commodity_movers["Change"] > 0].sort_values("Change", ascending=False).head(3)
            commodity_declines = commodity_movers[commodity_movers["Change"] < 0].sort_values("Change", ascending=True).head(3)
            for _, row in commodity_gains.iterrows():
                insight_rows.append(("Commodity increase", str(row["Commodity"]), money_mn(row["Change"]), pct(row["YoY"])))
            for _, row in commodity_declines.iterrows():
                insight_rows.append(("Commodity decline", str(row["Commodity"]), money_mn(row["Change"]), pct(row["YoY"])))
        if not partner_movers.empty:
            growth_partners = partner_movers.dropna(subset=["YoY"])
            growth_partners = growth_partners[growth_partners["YoY"] > 0].sort_values("YoY", ascending=False).head(3)
            for _, row in growth_partners.iterrows():
                insight_rows.append(("Partner growth", str(row["DisplayCountry"]), money_mn(row["Change"]), pct(row["YoY"])))
        story.append(pdf_table(["Signal", "Entity", "Value change", "YoY"], insight_rows or [("No comparable signals", "—", "—", "—")], [doc.width * .23, doc.width * .34, doc.width * .22, doc.width * .21]))
        story.append(Spacer(1, 9))
        add_section(story, "Sources and methodology")
        source_notes = [
            "DGCIS: monthly trade values from the file loaded in this application. Monetary values are US dollars in millions in the source schema.",
            "Year-on-year comparisons use the same selected calendar months in the selected year and prior year. Movement rankings compare only entities observed in both periods; no missing baseline is interpreted as zero.",
            "World Bank: Commodity Markets Pink Sheet, Monthly Prices worksheet. Benchmark price units are retained from the source; latest values are cut off at the last selected DGCIS month.",
            "PPAC monthly consumption: thousand metric tonnes. PPAC Ready Reckoner annual consumption: million metric tonnes by financial year. LPG marketing and state sales retain their source units.",
            "PPAC observations are shown at their actual reporting frequency. No annual-to-monthly interpolation, price conversion, or causal attribution is performed.",
            "Trade-flow labels are shown as loaded. When multiple directions are included, recorded value is combined value, not a net trade balance.",
            "Partner-market rankings exclude aggregate and unspecified labels. State rankings use the source state/UT rows and exclude regional subtotal rows where present.",
        ]
        for note in source_notes:
            story.append(Paragraph("• " + escape(note), styles["PTSmall"]))
    else:
        # PAGE 2: Commodity and partner overview
        story.append(PageBreak())
        add_section(story, "Commodity and partner-market performance", "Top entities by current recorded value; YoY values are included only where comparable prior-period data exists.")
        commodity_rows = []
        for _, row in commodity_current.head(8).iterrows():
            mover = commodity_movers[commodity_movers["Commodity"] == row["Commodity"]]
            previous = mover.iloc[0]["Prior"] if not mover.empty else np.nan
            growth = mover.iloc[0]["YoY"] if not mover.empty else np.nan
            commodity_rows.append((str(row["Commodity"]), money_mn(row["Value_USD_Mn"]), money_mn(previous), pct(growth)))
        story.append(para("Commodity performance", "PTSubsection"))
        story.append(_PTPDFBarChart(Flowable, "Top commodities · current recorded value", [(r[0], float(commodity_current.iloc[i]["Value_USD_Mn"])) for i, r in enumerate(commodity_rows[:5])], "M").as_flowable())
        story.append(pdf_table(["Commodity", "Current value", "Prior value", "YoY"], commodity_rows or [("Not available", "—", "—", "—")], [doc.width * .37, doc.width * .22, doc.width * .22, doc.width * .19]))
        story.append(Spacer(1, 10))
        partner_rows = []
        for _, row in partner_current.head(8).iterrows():
            mover = partner_movers[partner_movers["DisplayCountry"] == row["DisplayCountry"]]
            previous = mover.iloc[0]["Prior"] if not mover.empty else np.nan
            growth = mover.iloc[0]["YoY"] if not mover.empty else np.nan
            partner_rows.append((str(row["DisplayCountry"]), money_mn(row["Value_USD_Mn"]), money_mn(previous), pct(growth)))
        story.append(para("Partner-market performance", "PTSubsection"))
        story.append(pdf_table(["Partner market", "Current value", "Prior value", "YoY"], partner_rows or [("Not available", "—", "—", "—")], [doc.width * .37, doc.width * .22, doc.width * .22, doc.width * .19]))

        # PAGE 3: Price and domestic context
        story.append(PageBreak())
        add_section(story, "Price and domestic fundamentals", "Latest available source observations within each source's actual coverage. Units and reporting frequency are retained.")
        if price_chart_series:
            story.append(_PTPDFLineChart(Flowable, "Crude benchmarks · last 36 available months", price_chart_series, "USD/barrel").as_flowable())
            story.append(Spacer(1, 5))
            story.append(pdf_table(["Benchmark", "Month", "Price", "Unit", "MoM", "YoY"], price_summary_rows or [("—", "—", "—", "—", "—", "—")], [doc.width * x for x in [.22, .15, .13, .18, .16, .16]]))
        else:
            story.append(para("World Bank monthly benchmark prices are unavailable for this reporting cut-off.", "PTBody"))
        story.append(Spacer(1, 9))
        if not ppac_monthly_top.empty:
            story.append(para(f"PPAC monthly consumption · latest source month {ppac_monthly_latest_date:%b %Y} · TMT", "PTSubsection"))
            story.append(pdf_table(["Product", "Quantity (TMT)"], [(r["Product"], fmt_num(r["Quantity"], 1)) for _, r in ppac_monthly_top.head(5).iterrows()], [doc.width * .65, doc.width * .35]))
        else:
            story.append(para("PPAC monthly consumption data is unavailable.", "PTBody"))
        if not ppac_annual_top.empty:
            story.append(Spacer(1, 8))
            story.append(para(f"PPAC annual consumption · {annual_fy} · MMT", "PTSubsection"))
            story.append(pdf_table(["Product", "Consumption (MMT)"], [(r["Product"], fmt_num(r["Consumption"], 2)) for _, r in ppac_annual_top.head(5).iterrows()], [doc.width * .65, doc.width * .35]))
        story.append(Spacer(1, 9))
        story.append(para("Interpretation note: World Bank prices are nominal USD benchmarks. DGCIS trade values are monetary flows; PPAC consumption is a physical quantity. These measures are presented as context and are not added together or treated as causal explanations.", "PTSmall"))

    def draw_page(canvas, document):
        canvas.saveState()
        page_w, page_h = A4
        canvas.setFillColor(navy)
        canvas.rect(0, page_h - 8 * mm, page_w, 8 * mm, stroke=0, fill=1)
        canvas.setFillColor(white)
        canvas.setFont("Helvetica-Bold", 7.5)
        canvas.drawString(15 * mm, page_h - 5.4 * mm, "PETROTRADE INTELLIGENCE")
        canvas.setFillColor(muted)
        canvas.setStrokeColor(colors.HexColor("#D8E0EA"))
        canvas.setLineWidth(0.5)
        canvas.line(15 * mm, 12 * mm, page_w - 15 * mm, 12 * mm)
        canvas.setFont("Helvetica", 7)
        canvas.drawString(15 * mm, 7.5 * mm, "DGCIS · PPAC · World Bank Pink Sheet | Source-based analytical report")
        canvas.drawRightString(page_w - 15 * mm, 7.5 * mm, f"Page {document.page}")
        canvas.restoreState()

    doc.build(story, onFirstPage=draw_page, onLaterPages=draw_page)
    output.seek(0)
    return output.getvalue()


# =============================================================================
# Landing / welcome page (shown before the analytics workspace)
# COMMIT 21: redesigned as a compact product entry point with direct navigation.
# =============================================================================
if "petrotrade_workspace_entered" not in st.session_state:
    st.session_state["petrotrade_workspace_entered"] = False

if not st.session_state["petrotrade_workspace_entered"]:
    preview = None
    preview_error = None
    if DATA_FILE.exists():
        try:
            preview_stat = DATA_FILE.stat()
            preview_bytes = read_local_source(str(DATA_FILE), preview_stat.st_mtime_ns, preview_stat.st_size)
            preview = parse_trade_csv(preview_bytes, "Direction not verified")
        except Exception as exc:
            preview_error = str(exc)

    if preview is not None and not preview.empty:
        preview_year = int(preview["Year"].max())
        preview_latest = preview[preview["Year"] == preview_year].copy()
        preview_months = int(preview_latest["MonthNum"].nunique())
        preview_value = float(preview_latest["Value_USD_Mn"].sum())
        preview_partners = int(named_rows(preview_latest).loc[lambda x: x["Value_USD_Mn"] > 0, "DisplayCountry"].nunique())
        preview_hs = int(preview["HS Code"].nunique())
        preview_year_text = f"{preview_year} · {preview_months}/12 months"
        preview_value_text = fmt_money_mn(preview_value)
        preview_partner_text = f"{preview_partners:,}"
        preview_hs_text = f"{preview_hs:,}"
        preview_range = f"{int(preview['Year'].min())}–{int(preview['Year'].max())}"
        source_status = "DGCIS source connected"
    else:
        preview_year_text, preview_value_text = "Awaiting data", "—"
        preview_partner_text, preview_hs_text = "—", "—"
        preview_range, source_status = "No coverage yet", "Connect a DGCIS CSV to begin"

    st.markdown(
        "<div class='landing-shell'>"
        "<div class='landing-topline'><div class='landing-brand'><div class='landing-brand-mark'>PT</div>"
        "<div>PetroTrade Intelligence<small>INDIA TRADE DATA · MARKET INTELLIGENCE</small></div></div>"
        "<div class='landing-top-status'>DGCIS DATA · COMMODITY EXPLORATION</div></div>"
        "<div class='landing-hero'><div class='landing-main'>"
        "<div class='landing-kicker'>TRADE DATA, MADE ACTIONABLE</div>"
        "<div class='landing-title'>See the signals.<br><span>Make sense of trade.</span></div>"
        "<div class='landing-copy'>Explore India's monthly trade records across petroleum-related, chemical, plastics and rubber HS chapters. Move from a national snapshot to commodity performance, partner markets, concentration signals and historical patterns — all in one workspace.</div>"
        f"<div class='landing-chips'><span class='landing-chip'>{safe(source_status)}</span>"
        f"<span class='landing-chip'>Data coverage · {safe(preview_range)}</span>"
        "<span class='landing-chip'>Monthly values · US$ million</span></div>"
        "</div><div class='landing-aside'><div class='landing-aside-title'>START WITH A QUESTION</div>"
        "<div class='landing-question'><div class='landing-question-title'>What is driving trade value?</div><div class='landing-question-copy'>Compare commodity size, contribution and movement.</div></div>"
        "<div class='landing-question'><div class='landing-question-title'>Which markets matter most?</div><div class='landing-question-copy'>Explore partner shares and concentration signals.</div></div>"
        "<div class='landing-question'><div class='landing-question-title'>When does trade peak?</div><div class='landing-question-copy'>Discover recurring monthly and seasonal patterns.</div></div>"
        "</div></div>", unsafe_allow_html=True
    )

    st.markdown("<div style='height:.85rem'></div>", unsafe_allow_html=True)
    stat_cols = st.columns(4, gap="small")
    stat_items = [
        ("LATEST REPORTING PERIOD", preview_year_text, "Latest year and available monthly coverage"),
        ("RECORDED TRADE VALUE", preview_value_text, "Latest year · source-reported value"),
        ("NAMED PARTNER MARKETS", preview_partner_text, "Positive-value named partner labels"),
        ("HS CHAPTERS IN FILE", preview_hs_text, "Distinct HS codes in the extract"),
    ]
    for col, (label, value, foot) in zip(stat_cols, stat_items):
        with col:
            st.markdown(
                f"<div class='landing-stat'><div class='landing-stat-label'>{safe(label)}</div>"
                f"<div class='landing-stat-value'>{safe(value)}</div>"
                f"<div class='landing-stat-foot'>{safe(foot)}</div></div>", unsafe_allow_html=True
            )

    st.markdown("<div class='landing-section-title'>Explore the intelligence workspace</div>", unsafe_allow_html=True)
    st.markdown("<div class='landing-section-copy'>Jump directly into the analysis you need. Your data scope and filters are available inside the workspace.</div>", unsafe_allow_html=True)
    feature_items = [
        ("01", "Market overview", "A high-level view of recorded value, trends and key signals.", "Overview"),
        ("02", "Commodity breakdown", "Compare HS chapters, contributions and monthly patterns.", "Commodity breakdown"),
        ("03", "Commodity deep dive", "Follow one commodity through its history and partner mix.", "Commodity deep dive"),
        ("04", "Opportunity matrix", "Screen commodity groups and markets by size and growth.", "Market opportunity matrix"),
        ("05", "Concentration & risk", "Review market shares, HHI and concentration signals.", "Concentration & risk"),
        ("06", "Partner markets", "Explore country rankings and partner-level movement.", "Partner markets"),
    ]
    for row_start in range(0, len(feature_items), 3):
        cols = st.columns(3, gap="medium")
        for col, (num, title, copy, target) in zip(cols, feature_items[row_start:row_start + 3]):
            with col:
                st.markdown(
                    f"<div class='landing-feature'><div class='landing-feature-icon'>{num}</div>"
                    f"<div class='landing-feature-title'>{safe(title)}</div>"
                    f"<div class='landing-feature-copy'>{safe(copy)}</div></div>", unsafe_allow_html=True
                )
                if st.button(f"Open {title}  ↗", key=f"landing_direct_{num}", use_container_width=True):
                    st.session_state["petrotrade_workspace_entered"] = True
                    st.session_state["petrotrade_active_page"] = target
                    st.rerun()

    st.markdown("<div style='height:.65rem'></div>", unsafe_allow_html=True)
    action_cols = st.columns([1.25, 1.1, 1.1], gap="medium")
    with action_cols[0]:
        enter_clicked = st.button("Enter analytics workspace  →", type="primary", use_container_width=True, key="landing_enter_dashboard")
    with action_cols[1]:
        method_clicked = st.button("Read data methodology", use_container_width=True, key="landing_open_methodology")
    with action_cols[2]:
        flow_clicked = st.button("Compare trade flows", use_container_width=True, key="landing_open_flows")

    with st.expander("About the data and how to use PetroTrade", expanded=False):
        st.markdown(
            """**Source and scope:** the current extract contains monthly values for selected HS chapters 27, 28, 29, 39 and 40. These are broad HS chapters, not a complete list of products exclusively used in petrochemicals.

**Explore the workspace:** select a reporting year, months, commodity chapters and partner market, then move between the analytical pages.

**Comparison rule:** year-on-year figures use matching months in the previous year. Incomplete years are treated as year-to-date.

**Trade direction:** a source file without verified direction is shown as recorded value. Do not interpret it as imports or exports or calculate trade balance until the direction is confirmed."""
        )

    if enter_clicked or method_clicked or flow_clicked:
        st.session_state["petrotrade_workspace_entered"] = True
        st.session_state["petrotrade_active_page"] = (
            "Data & methodology" if method_clicked else "Imports vs exports" if flow_clicked else "Overview"
        )
        st.rerun()

    st.markdown(
        "<div class='landing-bottom'><span>PetroTrade Intelligence · Academic project prototype</span>"
        "<span>Source: DGCIS monthly trade extract · Direction shown only when verified</span></div>",
        unsafe_allow_html=True,
    )
    if preview_error:
        st.caption(f"Preview metrics could not be calculated from the source file: {preview_error}")
    st.stop()

# =============================================================================
# Main-canvas intro + data-source setup

# =============================================================================
workspace_page_for_header = st.session_state.get("petrotrade_active_page", "Overview")
FEATURE_GUIDES = {
    "Overview": [
        ("Headline KPIs", "Summarises the selected-period recorded trade value, year-on-year movement, leading commodity share and number of named partner markets."),
        ("Automated market insights", "Generates rule-based observations about the largest comparable commodity gains and declines, partner-market momentum and current-period concentration using the applied filters."),
        ("Monthly trend", "Plots monthly recorded values for the selected year against the same months in the previous year, helping you spot changes over time."),
        ("Executive readout", "Highlights the largest commodity, leading named partner and strongest month in the applied selection. These are descriptive signals, not forecasts."),
        ("Historical context", "Places the selected period alongside earlier years so you can see how the current level compares with the available history."),
        ("Quarterly performance", "Groups monthly values into calendar quarters and compares the selected year with the previous year. Partial quarters are identified rather than treated as complete."),
        ("Trade value contribution", "Breaks the year-on-year change into commodity or partner-market contributions. Positive and negative contributors explain which groups account for the net movement."),
        ("Trade seasonality", "Compares monthly trade-value patterns across historical years. The selected year is excluded from its own historical benchmark."),
        ("Scenario lab", "Lets you explore simple what-if changes to selected trade values. Scenario outputs are illustrative and do not predict actual future trade."),
    ],
    "Commodity breakdown": [
        ("Commodity ranking", "Ranks the selected HS chapters by recorded value for the applied period."),
        ("Commodity mix", "Shows how much each selected commodity contributes to the total, making the composition of trade easier to compare."),
        ("Commodity comparison", "Places selected commodity groups side by side using their recorded values and comparable-period changes."),
        ("Monthly commodity trend", "Shows how each commodity's recorded value changes month by month within the selected period."),
    ],
    "Commodity deep dive": [
        ("Commodity profile", "Focuses the analysis on one HS chapter and summarises its recorded value, historical movement and share."),
        ("Partner-market profile", "Identifies the named partner markets associated with the selected commodity and compares their contributions."),
        ("Commodity trend", "Tracks the selected commodity over time so changes in value and reporting periods are easier to inspect."),
    ],
    "Market opportunity matrix": [
        ("Opportunity matrix", "Plots partner markets using selected-period value and comparable-period growth. It helps screen markets by scale and momentum; it is not an investment recommendation."),
        ("Market ranking", "Ranks named partner markets using the selected filters and comparison period."),
        ("Market detail", "Lets you inspect the underlying value and growth measures behind a selected point in the matrix."),
    ],
    "Concentration & risk": [
        ("Partner concentration", "Measures how much recorded value is held by the largest partner markets, including top-market shares."),
        ("Herfindahl–Hirschman Index (HHI)", "Summarises how concentrated the partner distribution is by adding the squared market shares. Higher values indicate greater concentration."),
        ("Concentration screening", "Flags concentration levels against the threshold selected in the page controls. These are screening indicators, not a complete risk assessment."),
    ],
    "Imports vs exports": [
        ("Import and export comparison", "Compares direction-labelled import and export values for the same selected period and commodity scope."),
        ("Trade balance", "Calculates exports minus imports. A positive result means exports exceed imports; a negative result means imports exceed exports."),
        ("Commodity flow comparison", "Shows how imports and exports differ across commodity groups. These calculations are available only when both directions are verified in the loaded data."),
    ],
    "Partner markets": [
        ("Partner-market ranking", "Ranks named partner countries by recorded value for the selected period."),
        ("Partner profile", "Shows a selected market's monthly movement and commodity composition."),
        ("Two-market comparison", "Compares two selected partners on recorded value, comparable-period growth, market share, monthly trend and commodity mix."),
    ],
    "Price Intelligence": [
        ("Crude benchmark selector", "Choose the World Bank crude-oil average, Brent, Dubai or WTI monthly benchmark. Each series retains its source unit, normally US dollars per barrel."),
        ("Historical price trend", "Shows the selected benchmark over the available monthly history. Missing source observations remain missing rather than being treated as zero."),
        ("Price movement indicators", "Reports the latest available observation, month-on-month change and year-on-year change when the required comparison months exist."),
        ("Trade-value context", "Compares the selected benchmark with DGCIS recorded trade value by month using separate axes. This is descriptive and does not establish causation."),
        ("PPAC consumption context", "Shows monthly product consumption and annual financial-year consumption separately. The two frequencies and their units are not mixed."),
    ],
    "Executive Reports": [
        ("Executive PDF report", "Generates a concise 3-page PDF using the currently applied DGCIS filters, top commodity and partner-market performance, and available price/domestic context."),
        ("Detailed PDF report", "Generates a 6-page report with separate commodity, partner, global-price, domestic-fundamentals, insights and methodology sections."),
        ("Source availability", "Optional PPAC and World Bank sections are included only when their processed files are available. Their units and reporting frequencies remain separate."),
    ],
    "Domestic Fundamentals": [
        ("Annual product consumption", "Tracks PPAC Table 6.1 consumption by product across financial years. Values are in million metric tonnes and are not interpolated into monthly figures."),
        ("Monthly product consumption", "Shows the separate PPAC monthly CSV series by product in thousand metric tonnes. The uploaded monthly file covers April 2020 to August 2023."),
        ("LPG supply and marketing", "Compares PPAC-reported LPG production, consumption, sales and imports from Table 7.1. The reported import-dependency fraction is shown as a percentage."),
        ("State-wise sales history", "Ranks state and union-territory total petroleum-product sales from Table 6.4A for FY 2018-19 onward. Regional subtotals and All India Total are excluded from state rankings."),
        ("State product mix", "Compares product-level sales by state for FY 2025-26 using Tables 6.3A and 6.3B. Figures are in thousand metric tonnes; per-capita values are shown only where provided."),
    ],
    "Anomaly Monitor": [
        ("Anomaly detection", "Checks each commodity or partner-market month against its own previous monthly history. At least six earlier observations are required."),
        ("Severity levels", "Classifies unusual values as Moderate, High or Critical using the absolute statistical anomaly score."),
        ("Anomaly timeline", "Plots detected observations by month and entity so unusual periods can be spotted quickly."),
        ("Anomaly records and CSV", "Lists the actual value, historical median, percentage deviation, score and severity, and lets you download the visible results."),
    ],
    "Data & methodology": [
        ("Filtered records", "Displays the underlying rows that match the applied filters. Use search and sorting to inspect individual records."),
        ("Data-flow status", "Explains whether the loaded records have verified import/export direction and which comparisons are supported."),
        ("Exports", "Downloads filtered records and analytical summaries for further review outside the dashboard."),
        ("Calculation notes", "Documents the transformation, units, comparison rules and limitations used by the dashboard."),
    ],
    "Data Quality Center": [
        ("Source inventory", "Shows which DGCIS, PPAC and World Bank files are available, their record counts, sizes and coverage where identifiable."),
        ("Schema validation", "Checks required identifiers, period fields and numeric measures against the expected source structure."),
        ("Duplicate and missing-value checks", "Flags repeated observation keys, missing required fields and missing numeric values without changing the raw files."),
        ("Coverage and value checks", "Finds gaps in monthly reporting periods, invalid numeric cells and negative values that may need source review."),
        ("Reporting gap detector", "Lists calendar months with no parsed DGCIS observations between the first and last observed months, and exports the gap list for review."),
        ("Validation exports", "Downloads the audit results as CSV or JSON so data-quality findings can be documented or reviewed separately."),
    ],
}

def render_feature_guide(active_page):
    """Render a short, page-specific explanation of the visible workspace features."""
    guide_items = FEATURE_GUIDES.get(active_page, [])
    if not guide_items:
        return
    with st.expander("How this page works · Feature guide", expanded=False):
        st.caption("A quick explanation of the tools and calculations on this page.")
        for feature_name, feature_description in guide_items:
            st.markdown(f"**{feature_name}**")
            st.write(feature_description)


PAGE_DESCRIPTIONS = {
    "Overview": "Headline indicators, historical context and a guided market snapshot.",
    "Commodity breakdown": "Compare commodity chapters, category mix and monthly patterns.",
    "Commodity deep dive": "Explore one HS chapter through its trend and partner-market profile.",
    "Market opportunity matrix": "Screen market size against comparable-period growth.",
    "Concentration & risk": "Measure partner-value concentration and review screening signals.",
    "Imports vs exports": "Compare direction-verified import and export observations.",
    "Partner markets": "Explore named partner rankings and country-level trade patterns.",
    "Anomaly Monitor": "Detect unusual monthly movements against each entity's trailing history.",
    "Price Intelligence": "Explore global crude benchmarks alongside India's recorded trade and petroleum consumption context.",
    "Domestic Fundamentals": "Explore domestic petroleum consumption, LPG marketing and state-wise sales from PPAC.",
    "Executive Reports": "Generate a filter-aware executive or detailed PDF report from the current dashboard analysis.",
    "Data Quality Center": "Validate DGCIS, PPAC and World Bank source data, coverage and consistency.",
    "Data & methodology": "Inspect the source records, calculations, definitions and limitations.",
}
workspace_description = PAGE_DESCRIPTIONS.get(workspace_page_for_header, "Explore the selected trade records and analytical views.")
st.markdown(
    "<div class='workspace-masthead'>"
    "<div class='workspace-brandline'><div class='workspace-monogram'>PT</div><div>"
    "<div class='workspace-brandname'>PetroTrade <span>Intelligence</span></div>"
    "<div class='workspace-overline'>India trade data · Analysis workspace</div></div></div>"
    f"<div class='workspace-current'><div class='workspace-current-label'>CURRENT VIEW</div>"
    f"<div class='workspace-current-title'>{safe(workspace_page_for_header)}</div>"
    f"<div class='workspace-current-copy'>{safe(workspace_description)}</div></div></div>",
    unsafe_allow_html=True,
)

# =============================================================================
# Unified top navigation: every user-facing workspace feature is reachable here.
# =============================================================================
NAV_ITEMS = [
    ("Welcome", "⌂ Home", "Return to the PetroTrade introduction and preview"),
    ("Overview", "◈ Overview", "Executive market overview and headline KPIs"),
    ("Commodity breakdown", "▤ Commodities", "Compare HS chapters and commodity categories"),
    ("Commodity deep dive", "⌕ Deep dive", "Inspect one commodity in detail"),
    ("Market opportunity matrix", "⌖ Opportunity", "Screen value against comparable-period growth"),
    ("Concentration & risk", "⚑ Risk", "Review partner concentration and HHI signals"),
    ("Imports vs exports", "⇄ Trade flows", "Compare verified imports and exports"),
    ("Partner markets", "◎ Markets", "Explore partner-country rankings and trends"),
    ("Price Intelligence", "◉ Prices", "Explore global crude benchmarks and domestic context"),
    ("Domestic Fundamentals", "⛽ Domestic", "Explore PPAC consumption, LPG and state-wise sales"),
    ("Executive Reports", "▣ Reports", "Generate a 3-page executive or 6-page detailed PDF report"),
    ("Anomaly Monitor", "⌁ Anomalies", "Detect unusual monthly movements against historical baselines"),
    ("Data Quality Center", "✧ Data quality", "Validate source files, completeness and consistency"),
    ("Data & methodology", "≡ Methods", "Inspect records, calculations and limitations"),
]

if "petrotrade_active_page" not in st.session_state:
    legacy_page = st.session_state.get("main_navigation", "Overview")
    valid_pages = [item[0] for item in NAV_ITEMS]
    st.session_state["petrotrade_active_page"] = legacy_page if legacy_page in valid_pages else "Overview"

active_page = st.session_state.get("petrotrade_active_page", "Overview")
st.markdown(
    "<div class='navbar-heading'><span class='navbar-kicker'>Navigate workspace</span>"
    "<span class='navbar-hint'>14 workspace views · current view highlighted</span></div>",
    unsafe_allow_html=True,
)
# COMMIT 42: use a four-column navigation grid so labels remain readable on
# desktop; existing responsive CSS naturally wraps this to two columns on phones.
NAV_GROUPS = [
    ("CORE ANALYSIS", NAV_ITEMS[:7]),
    ("INTELLIGENCE & REPORTING", NAV_ITEMS[7:]),
]
NAV_COLUMNS_PER_ROW = 4

for group_label, group_items in NAV_GROUPS:
    st.markdown(
        f"<div class='navbar-group-label'>{safe(group_label)} <span style='opacity:.68;'>· {len(group_items)} VIEWS</span></div>",
        unsafe_allow_html=True,
    )
    for row_start in range(0, len(group_items), NAV_COLUMNS_PER_ROW):
        nav_row_items = group_items[row_start:row_start + NAV_COLUMNS_PER_ROW]
        nav_columns = st.columns(len(nav_row_items), gap="small")
        for nav_col, (target_page, nav_label, nav_help) in zip(nav_columns, nav_row_items):
            with nav_col:
                clicked = st.button(
                    nav_label,
                    key="petro_nav_" + re.sub(r"[^a-z0-9]+", "_", target_page.lower()).strip("_"),
                    type="primary" if active_page == target_page else "secondary",
                    use_container_width=True,
                    help=nav_help,
                )
            if clicked and target_page != active_page:
                if target_page == "Welcome":
                    st.session_state["petrotrade_workspace_entered"] = False
                else:
                    st.session_state["petrotrade_active_page"] = target_page
                st.rerun()

st.markdown("<div class='navbar-divider'></div>", unsafe_allow_html=True)

with st.expander("Data sources · verify direction or connect import/export files", expanded=False):
    source_left, source_right = st.columns([1, 1.35], gap="large")
    with source_left:
        if DATA_FILE.exists():
            source_stat = DATA_FILE.stat()
            base_bytes = read_local_source(str(DATA_FILE), source_stat.st_mtime_ns, source_stat.st_size)
            st.caption(f"Primary dataset found: `{DATA_FILE.relative_to(PROJECT_DIR)}`")
        else:
            primary_upload = st.file_uploader("Upload primary DGCIS CSV", type=["csv"], key="primary_trade_csv_main")
            base_bytes = primary_upload.getvalue() if primary_upload is not None else None
        base_flow = st.selectbox(
            "Primary dataset direction",
            ["Direction not verified", "Imports", "Exports"],
            index=0,
            key="primary_flow_direction_main",
            help="Choose Imports or Exports only after confirming the DGCIS query settings used to download this file.",
        )
    with source_right:
        upload_a, upload_b = st.columns(2)
        with upload_a:
            imports_upload = st.file_uploader("Additional imports CSV", type=["csv"], key="imports_csv_main")
        with upload_b:
            exports_upload = st.file_uploader("Additional exports CSV", type=["csv"], key="exports_csv_main")
        st.caption("For a real import/export comparison, load direction-verified files with matching HS chapters and comparable reporting months. The app never infers direction from values.")

if not DATA_FILE.exists() and base_bytes is None:
    empty_state(
        "Primary DGCIS dataset required",
        "No primary trade file is available yet, so the analysis workspace cannot be populated.",
        "Expand the Data sources panel above and upload your primary DGCIS CSV to continue.",
        severity="warning",
    )
    st.stop()

try:
    import_bytes = imports_upload.getvalue() if imports_upload is not None else None
    export_bytes = exports_upload.getvalue() if exports_upload is not None else None
    data = assemble_trade_data(base_bytes, base_flow, import_bytes, export_bytes)
except Exception as exc:
    empty_state(
        "Trade CSV could not be parsed",
        str(exc),
        "Check the required identifier columns and confirm that at least one monthly value column follows the expected naming format.",
        severity="error",
    )
    with st.expander("Expected DGCIS CSV structure", expanded=False):
        st.markdown(
            "Each file must contain the identifier columns **HS Code**, "
            "**HS Description**, and **Country Name**, plus one or more monthly "
            "value columns. Monthly headers must use the month name, year, and "
            "`_USD_Mn` suffix."
        )
        st.code(
            "HS Code,HS Description,Country Name,January-2025_USD_Mn",
            language="text",
        )
    st.stop()

if data.empty:
    empty_state(
        "No valid monthly observations found",
        "The CSV files were read, but no rows contained a usable HS code, reporting month, and numeric trade value.",
        "Check that monthly values are numeric and that the month columns contain valid dates and the `_USD_Mn` suffix.",
        severity="warning",
    )
    st.stop()

# Cache compact metadata in the user's session. Navigation between pages should not
# repeatedly scan the complete parsed trade table for the same dropdown options.
_source_digest = hashlib.sha256()
for _label, _payload in (("primary", base_bytes), ("imports", import_bytes), ("exports", export_bytes), ("flow", base_flow.encode("utf-8"))):
    _source_digest.update(_label.encode("utf-8"))
    if _payload is not None:
        _source_digest.update(str(len(_payload)).encode("ascii"))
        _source_digest.update(_payload)
trade_metadata_signature = _source_digest.hexdigest()

if st.session_state.get("_trade_metadata_signature") != trade_metadata_signature:
    _months_by_year = data.groupby("Year", sort=True)["MonthNum"].agg(
        lambda values: tuple(sorted(values.unique().tolist()))
    ).to_dict()
    _months_by_flow_year = {}
    for (_year, _flow), _group in data.groupby(["Year", "Trade Flow"], sort=True):
        _months_by_flow_year.setdefault(int(_year), {})[str(_flow)] = tuple(
            sorted(_group["MonthNum"].dropna().astype(int).unique().tolist())
        )
    _hs_code_by_commodity = (
        data.drop_duplicates("Commodity").set_index("Commodity")["HS Code"].astype(int).to_dict()
    )
    _commodity_options = sorted(
        data["Commodity"].dropna().unique().tolist(),
        key=lambda name: next((code for code, info in COMMODITY_INFO.items() if info["commodity"] == name), 999),
    )
    _category_options = sorted(data["Commodity Category"].dropna().unique().tolist())
    _category_commodities = {
        str(category): tuple(sorted(
            group["Commodity"].dropna().unique().tolist(),
            key=lambda name: _hs_code_by_commodity.get(name, 999),
        ))
        for category, group in data.groupby("Commodity Category", sort=True)
    }
    _named_country_values = data.loc[
        ~data["CountryKey"].isin(EXCLUDED_MARKETS), "DisplayCountry"
    ].dropna().unique().tolist()
    _market_options = sorted(_named_country_values)
    _available_flows = sorted(data["Trade Flow"].dropna().unique().tolist())
    _dataset_memory_mb = data.memory_usage(index=True, deep=True).sum() / (1024 ** 2)
    st.session_state["_trade_metadata_cache"] = {
        "years": sorted(data["Year"].unique().tolist()),
        "months_by_year": _months_by_year,
        "months_by_flow_year": _months_by_flow_year,
        "hs_code_by_commodity": _hs_code_by_commodity,
        "commodity_options": _commodity_options,
        "category_options": _category_options,
        "category_commodities": _category_commodities,
        "market_options": _market_options,
        "available_flows": _available_flows,
        "dataset_memory_mb": _dataset_memory_mb,
        "dataset_row_count": len(data),
        "dataset_column_count": len(data.columns),
    }
    st.session_state["_trade_metadata_signature"] = trade_metadata_signature

_trade_meta = st.session_state["_trade_metadata_cache"]
years = _trade_meta["years"]
latest_year = max(years)
months_by_year = _trade_meta["months_by_year"]
months_by_flow_year = _trade_meta["months_by_flow_year"]
hs_code_by_commodity = _trade_meta["hs_code_by_commodity"]
commodity_options = _trade_meta["commodity_options"]
category_options = _trade_meta["category_options"]
category_commodities = _trade_meta["category_commodities"]
market_options = _trade_meta["market_options"]
available_flows = _trade_meta["available_flows"]
dataset_memory_mb = _trade_meta["dataset_memory_mb"]
dataset_row_count = _trade_meta["dataset_row_count"]
dataset_column_count = _trade_meta["dataset_column_count"]

# Render diagnostics from cached metadata. This is virtually free on navigation reruns.
year_coverage_label = (
    f"{min(years)}–{max(years)}" if years else "Unavailable"
)
_latest_year_months = months_by_year.get(latest_year, ())
latest_reporting_month_label = (
    pd.Timestamp(year=int(latest_year), month=int(max(_latest_year_months)), day=1).strftime("%b %Y")
    if _latest_year_months else "Unavailable"
)
with st.expander("Performance diagnostics", expanded=False):
    diag_cols = st.columns(5)
    diag_cols[0].metric("Parsed records", f"{dataset_row_count:,}")
    diag_cols[1].metric("Dataset columns", f"{dataset_column_count:,}")
    diag_cols[2].metric("Year coverage", year_coverage_label)
    diag_cols[3].metric("Latest reporting month", latest_reporting_month_label)
    diag_cols[4].metric("Approx. DataFrame memory", f"{dataset_memory_mb:,.1f} MB")
    st.caption("Year coverage and latest reporting month are based on reporting periods present in the loaded DGCIS dataset. Memory estimates the parsed DataFrame footprint, not total application or browser memory.")


def year_label(y):
    month_count = len(months_by_year.get(y, ()))
    return f"{y} · YTD ({month_count} months)" if month_count < 12 else str(y)


def select_months_for_cached_year(selected_year, flow_selection="All loaded flows"):
    """Return reporting months available for the requested year/flow scope."""
    flow_map = months_by_flow_year.get(int(selected_year), {})
    if flow_selection != "All loaded flows":
        return sorted(flow_map.get(flow_selection, ()))
    flow_month_sets = [set(months) for months in flow_map.values() if months]
    if not flow_month_sets:
        return []
    common = set.intersection(*flow_month_sets)
    return sorted(common if common else set.union(*flow_month_sets))
# =============================================================================
# GLOBAL FILTER RESET
# =============================================================================

def reset_global_filters():
    """Restore all global analysis filters to their default values."""

    # Remove saved month selections for different reporting years.
    for key in list(st.session_state.keys()):
        if key.startswith("workspace_months_"):
            del st.session_state[key]

    # Restore latest available reporting year and the broadest flow scope.
    st.session_state["workspace_year_main"] = latest_year
    st.session_state["workspace_flow_main"] = "All loaded flows"

    # Restore all months common to the loaded flows in the latest year.
    latest_months = [
        MONTH_ORDER[m - 1]
        for m in select_months_for_cached_year(latest_year, "All loaded flows")
    ]
    st.session_state[f"workspace_months_{latest_year}_all_loaded_flows"] = latest_months

    # Restore all partner markets.
    st.session_state["workspace_market_main"] = "All partner markets"

    # Restore all commodity families and chapters.
    st.session_state["workspace_categories_main"] = category_options
    st.session_state["workspace_commodities_main"] = commodity_options

    # Restore chart preferences.
    st.session_state["workspace_trend_style_main"] = "Line"
    st.session_state["workspace_top_markets_main"] = 10
heading_col, reset_col = st.columns([5, 1])

with heading_col:
    section(
        "LIVE ANALYSIS CONTROLS",
        "Build your market view",
        "Set your reporting period, commodity scope, partner market and chart preferences."
    )

with reset_col:
    st.markdown("<div style='height: 1.45rem'></div>", unsafe_allow_html=True)

    st.button(
        "↺ Reset filters",
        key="reset_global_filters_button",
        on_click=reset_global_filters,
        use_container_width=True,
        help="Restore all global analysis filters to their defaults."
    )
with st.form("global_market_filters", border=True):
    row_one = st.columns([0.90, 1.10, 1.35, 1.20], gap="medium")
    with row_one[0]:
        selected_year = st.selectbox(
            "Reporting year",
            years,
            index=years.index(latest_year),
            format_func=year_label,
            key="workspace_year_main",
        )
    with row_one[1]:
        selected_trade_flow = st.selectbox(
            "Trade flow",
            ["All loaded flows"] + available_flows,
            key="workspace_flow_main",
            help="This is a global scope. Every DGCIS analysis and export follows it; page-level flow controls can only narrow it further.",
        )
    available_month_nums = select_months_for_cached_year(selected_year, selected_trade_flow)
    available_month_labels = [MONTH_ORDER[m - 1] for m in available_month_nums]
    flow_token = "all_loaded_flows" if selected_trade_flow == "All loaded flows" else re.sub(r"[^a-z0-9]+", "_", selected_trade_flow.lower()).strip("_")
    month_widget_key = f"workspace_months_{selected_year}_{flow_token}"
    with row_one[2]:
        selected_month_labels = st.multiselect(
            "Months included",
            options=available_month_labels,
            default=available_month_labels,
            key=month_widget_key,
            help="Choose a custom time window. Year-on-year comparisons use these same calendar months in the prior year where source observations are available.",
        )
    with row_one[3]:
        selected_market = st.selectbox(
            "Partner market",
            ["All partner markets"] + market_options,
            index=0,
            key="workspace_market_main",
            help="Choose a country to focus pages that use the global partner filter. Concentration and cross-market comparison pages explain their intentional all-market scope.",
        )

    row_two = st.columns([1.15, 1.45, 1.0, 1.0], gap="medium")
    with row_two[0]:
        selected_categories = st.multiselect(
            "Commodity families",
            options=category_options,
            default=category_options,
            key="workspace_categories_main",
            help="High-level grouping for the selected HS chapters.",
        )
    # Keep the chapter selector consistent with the selected families.
    family_chapter_options = sorted(
        {
            commodity
            for category in selected_categories
            for commodity in category_commodities.get(category, ())
        },
        key=lambda name: hs_code_by_commodity.get(name, 999),
    )
    prior_chapter_state = st.session_state.get("workspace_commodities_main", commodity_options)
    if "workspace_commodities_main" in st.session_state:
        cleaned_chapters = [name for name in prior_chapter_state if name in family_chapter_options]
        if cleaned_chapters != prior_chapter_state:
            st.session_state["workspace_commodities_main"] = cleaned_chapters or family_chapter_options
    with row_two[1]:
        selected_commodities = st.multiselect(
            "HS commodity chapters",
            options=family_chapter_options,
            default=family_chapter_options,
            key="workspace_commodities_main",
            help="Choose HS chapters within the selected families. Available groups: 27, 28, 29, 39 and 40.",
            format_func=lambda name: f"HS {hs_code_by_commodity[name]} · {name}" if name in hs_code_by_commodity else name,
        )
    with row_two[2]:
        selected_trend_style = st.selectbox(
            "Trend chart style",
            ["Line", "Area", "Grouped bars"],
            index=0,
            key="workspace_trend_style_main",
        )
    with row_two[3]:
        top_partner_count = st.selectbox(
            "Markets to rank",
            [5, 10, 15, 20],
            index=1,
            key="workspace_top_markets_main",
        )
    filter_action_cols = st.columns([1.25, 4], gap="medium")
    with filter_action_cols[0]:
        st.form_submit_button("Apply analysis filters  →", type="primary", use_container_width=True)
    with filter_action_cols[1]:
        st.caption("Selections are staged until you apply them. Reset filters restores the latest reporting year, all available months, all partner markets and all commodity chapters. Page-level flow controls can only narrow this global selection.")

if not selected_categories:
    empty_state(
        "No commodity family selected",
        "The dashboard needs at least one commodity family to calculate market analytics.",
        "Select one or more commodity families in Live Analysis Controls and apply the filters."
    )
    st.stop()

if not selected_commodities:
    empty_state(
        "No commodity chapter selected",
        "There are no HS chapters selected for the current analysis.",
        "Choose at least one HS chapter and apply the filters."
    )
    st.stop()

if not selected_month_labels:
    empty_state(
        "No reporting months selected",
        "The selected reporting period does not contain any active months.",
        "Select one or more months to continue."
    )
    st.stop()

months_present = sorted([MONTH_ORDER.index(m) + 1 for m in selected_month_labels])
if not months_present:
    empty_state(
        "No reporting months available",
        "The selected reporting year has no months available in the currently loaded trade data.",
        "Choose another reporting year or verify the source file's monthly columns.",
        severity="warning",
    )
    st.stop()

# Reuse the selected DGCIS filter frames when only workspace navigation changes.
# The fingerprint includes the source files and every applied global filter.
_filter_signature = (
    trade_metadata_signature,
    tuple(selected_commodities),
    tuple(selected_categories),
    selected_market,
    selected_trade_flow,
    int(selected_year),
    tuple(months_present),
)
_cached_filter_bundle = st.session_state.get("_trade_filter_cache")
if (
    st.session_state.get("_trade_filter_signature") == _filter_signature
    and isinstance(_cached_filter_bundle, tuple)
    and len(_cached_filter_bundle) == 4
):
    global_scope, base_filtered, current, prior = _cached_filter_bundle
else:
    # Build one shared all-market scope and one focused scope from the same
    # applied commodity, category and trade-flow filters.
    _global_mask = (
        data["Commodity"].isin(selected_commodities)
        & data["Commodity Category"].isin(selected_categories)
    )
    if selected_trade_flow != "All loaded flows":
        _global_mask &= data["Trade Flow"].eq(selected_trade_flow)
    global_scope = data.loc[_global_mask].copy()

    if selected_market != "All partner markets":
        _base_mask = _global_mask & data["DisplayCountry"].eq(selected_market)
        base_filtered = data.loc[_base_mask].copy()
    else:
        base_filtered = global_scope.copy()

    prior_year = selected_year - 1
    _current_mask = base_filtered["Year"].eq(selected_year) & base_filtered["MonthNum"].isin(months_present)
    _prior_mask = base_filtered["Year"].eq(prior_year) & base_filtered["MonthNum"].isin(months_present)
    current = base_filtered.loc[_current_mask].copy()
    prior = base_filtered.loc[_prior_mask].copy()
    st.session_state["_trade_filter_cache"] = (global_scope, base_filtered, current, prior)
    st.session_state["_trade_filter_signature"] = _filter_signature
prior_year = selected_year - 1
scoped_available_flows = sorted(global_scope["Trade Flow"].dropna().astype(str).unique().tolist())
selected_global_flow_label = (
    "All loaded flows" if selected_trade_flow == "All loaded flows"
    else f"{selected_trade_flow} only"
)

def flow_refinement_options(widget_key):
    """Return local flow choices that cannot broaden the applied global scope."""
    options = ["Use global flow"]
    if selected_trade_flow == "All loaded flows":
        options.extend(scoped_available_flows)
    if st.session_state.get(widget_key) not in options:
        st.session_state[widget_key] = "Use global flow"
    return options


if current.empty:
    empty_state(
        "No matching trade records",
        "The selected combination of reporting period, commodity groups and partner market did not produce any records.",
        "Try selecting a different reporting year, widening the month range, or choosing All partner markets."
    )
    st.stop()
month_labels = [pd.Timestamp(year=2000, month=m, day=1).strftime("%b") for m in months_present]
full_year_selected = months_present == list(range(1, 13))
contiguous_month_selection = months_present == list(range(min(months_present), max(months_present) + 1))
partial = not full_year_selected
if full_year_selected:
    period_label = f"Jan–Dec {selected_year}"
elif contiguous_month_selection:
    period_label = f"{month_labels[0]}–{month_labels[-1]} {selected_year}"
else:
    period_label = f"Custom months · {selected_year}"

# COMMIT 34: compact applied-filter snapshot shared across every workspace page.
# It reflects the submitted global controls and does not alter any calculations.
if len(selected_commodities) <= 3:
    _chapter_scope_label = ", ".join(selected_commodities)
else:
    _chapter_scope_label = ", ".join(selected_commodities[:3]) + f" +{len(selected_commodities) - 3} more"
if len(selected_categories) == len(category_options):
    _family_scope_label = "All families"
else:
    _family_scope_label = ", ".join(selected_categories)

# Count named partner markets and commodities in the currently applied scope.
# These are display-only summaries; they do not alter any analysis or filters.
_active_market_count = int(named_rows(current)["DisplayCountry"].nunique())
_active_commodity_count = int(current["Commodity"].nunique()) if "Commodity" in current.columns else 0
_scope_items = [
    ("PERIOD", period_label),
    ("TRADE FLOW", selected_trade_flow),
    ("PARTNER", selected_market),
    ("HS CHAPTERS", _chapter_scope_label),
    ("CURRENT ROWS", f"{len(current):,}"),
    ("ACTIVE MARKETS", f"{_active_market_count:,}"),
    ("ACTIVE COMMODITIES", f"{_active_commodity_count:,}"),
]
_scope_markup = "".join(
    "<div style='display:flex;flex-direction:column;gap:2px;min-width:0;'>"
    f"<span style='font-size:.63rem;letter-spacing:.08em;font-weight:750;opacity:.68;'>{safe(label)}</span>"
    f"<span style='font-size:.82rem;font-weight:650;overflow-wrap:anywhere;'>{safe(value)}</span>"
    "</div>"
    for label, value in _scope_items
)
st.markdown(
    "<div style='display:flex;flex-wrap:wrap;align-items:center;gap:12px 24px;"
    "padding:10px 14px;margin:0 0 1rem;border:1px solid rgba(148,163,184,.24);"
    "border-radius:12px;background:rgba(148,163,184,.055);'>"
    "<div style='font-size:.65rem;font-weight:800;letter-spacing:.1em;opacity:.72;'>APPLIED SCOPE</div>"
    f"{_scope_markup}"
    "</div>",
    unsafe_allow_html=True,
)
st.caption(f"Commodity families: {_family_scope_label} · Active markets count distinct named partners in the selected period after global filters.")

current_total_mn = current["Value_USD_Mn"].sum()
prior_total_mn = prior["Value_USD_Mn"].sum()
yoy_total = (current_total_mn / prior_total_mn - 1) * 100 if prior_total_mn > 0 else np.nan
commodity_totals = current.groupby(["Commodity", "Commodity Category"], as_index=False)["Value_USD_Mn"].sum().sort_values("Value_USD_Mn", ascending=False)
leader = commodity_totals.iloc[0] if not commodity_totals.empty else None
leader_share = leader["Value_USD_Mn"] / current_total_mn * 100 if leader is not None and current_total_mn > 0 else np.nan
named_current = named_rows(current)
named_prior = named_rows(prior)
partner_totals = named_current.groupby(["Country Name", "DisplayCountry"], as_index=False)["Value_USD_Mn"].sum().sort_values("Value_USD_Mn", ascending=False)
partner_sum = partner_totals["Value_USD_Mn"].sum() if not partner_totals.empty else 0
active_markets = int(partner_totals["Country Name"].nunique()) if not partner_totals.empty else 0
top_partner = partner_totals.iloc[0] if not partner_totals.empty else None
top5_share = partner_totals.head(5)["Value_USD_Mn"].sum() / partner_sum * 100 if partner_sum > 0 else np.nan
monthly_current = current.groupby(["MonthNum", "Month"], as_index=False)["Value_USD_Mn"].sum().sort_values("MonthNum")
peak = monthly_current.loc[monthly_current["Value_USD_Mn"].idxmax()] if not monthly_current.empty else None
known_flows = set(current["Trade Flow"].dropna().astype(str).unique())
has_imports = "Imports" in known_flows
has_exports = "Exports" in known_flows
has_both_flows = has_imports and has_exports

# =============================================================================
# Applied scope ribbon and top navigation
# =============================================================================
market_label = selected_market if selected_market != "All partner markets" else "All partner markets"
# Keep persistent context visible without placing large warning banners between
# navigation and the active analysis. Full explanations live in Data & methodology.
if selected_trade_flow == "All loaded flows":
    if has_both_flows:
        flow_status_label = "Imports + exports"
    elif known_flows:
        flow_status_label = " + ".join(sorted(known_flows))
    else:
        flow_status_label = "No flow rows in selected period"
else:
    flow_status_label = f"{selected_trade_flow} only"
comparison_status_label = f"Same selected months vs {prior_year}"
prior_months_with_rows = sorted(prior["MonthNum"].dropna().astype(int).unique().tolist())
prior_coverage_label = f"Prior-year records · {len(prior_months_with_rows)}/{len(months_present)} selected months"

st.markdown(
    "<div class='scope-strip'><b>APPLIED VIEW</b>"
    f"<span class='scope-pill'>{safe(period_label)}</span>"
    f"<span class='scope-pill'>{len(selected_categories)} families · {len(selected_commodities)} HS chapters</span>"
    f"<span class='scope-pill'>{safe(market_label)}</span>"
    f"<span class='scope-pill scope-pill-status'>{safe('Flow · ' + flow_status_label)}</span>"
    f"<span class='scope-pill scope-pill-muted'>{safe(comparison_status_label)}</span>"
    f"<span class='scope-pill scope-pill-muted'>{safe(prior_coverage_label)}</span></div>",
    unsafe_allow_html=True,
)
if len(prior_months_with_rows) < len(months_present):
    st.caption(
        "The filtered prior-year records do not represent every selected month. This may reflect sparse source records within the selected scope; "
        "Year-on-year calculations use records present in the source; interpret partial coverage cautiously."
    )

page = st.session_state.get("petrotrade_active_page", "Overview")

# Page-level help is available consistently across the workspace.
render_feature_guide(page)

# =============================================================================
# COMMIT 29: PAGE-LEVEL FRAGMENTS FOR RESPONSIVE INTERACTIONS
# Each page is rendered in a fragment so local controls do not rerun the full app.
# Requires Streamlit >= 1.40 (already specified in requirements).
# =============================================================================

@st.fragment
def render_overview_fragment():
    section("WELCOME / START HERE", "From raw trade records to market signals", "Use the live controls above to set the year, months, commodity families, HS chapters, partner market, chart style and market-ranking depth, then select Apply analysis filters. This page recalculates headline KPIs and the scenario lab from the applied data.")
    st.markdown(
        "<div class='info-panel'><b>How to use PetroTrade:</b><br>"
        "<b>1. Set your filters and apply them</b> to choose year, months, commodity families, HS chapters, and partner market. All metrics and charts respond to the applied selection.<br>"
        "<b>2. Read the signals</b> to see the largest commodity group, the leading named partner, and the strongest month in the selected period.<br>"
        "<b>3. Explore a question</b> using Commodity breakdown, Commodity deep dive, Market opportunity matrix, Concentration & risk, or Partner markets in the top navigation.<br>"
        "<b>4. Export evidence</b> from Data & methodology for further analysis. Values are in US dollars; chart scales use billions for readability.</div>",
        unsafe_allow_html=True,
    )

    combined_label = "Combined value in loaded flow data" if len(known_flows) > 1 else "Recorded value"
    c1, c2, c3, c4 = st.columns(4, gap="medium")
    with c1:
        kpi_card(combined_label.upper(), fmt_money_mn(current_total_mn), f"{period_label} · selected groups", TEAL)
    with c2:
        kpi_card("YEAR-ON-YEAR CHANGE", fmt_pct(yoy_total), f"vs. comparable months in {prior_year}", GREEN if pd.notna(yoy_total) and yoy_total >= 0 else RED)
    with c3:
        kpi_card("LEADING COMMODITY SHARE", f"{leader_share:.1f}%" if pd.notna(leader_share) else "—", f"{leader['Commodity']} · {fmt_money_mn(leader['Value_USD_Mn'])}" if leader is not None else "No value available", "#365B78")
    with c4:
        kpi_card("NAMED PARTNER MARKETS", f"{active_markets:,}", "Positive-value named markets", "#E0B15A")

    st.write("")
    section("EXECUTIVE READOUT", "Signals worth noticing", "These are descriptive observations from the selected data; they do not establish causes or forecast future performance.")
    i1, i2, i3 = st.columns(3, gap="medium")
    with i1:
        insight_card("01", "Commodity mix", f"{leader['Commodity']} represents {leader_share:.1f}% of the selected-period value ({fmt_money_mn(leader['Value_USD_Mn'])})." if leader is not None and pd.notna(leader_share) else "No commodity leader is available for this selection.")
    with i2:
        insight_card("02", "Largest named partner", f"{top_partner['DisplayCountry']} is the largest named market at {fmt_money_mn(top_partner['Value_USD_Mn'])}. The top five markets represent {top5_share:.1f}% of named-market value." if top_partner is not None else "No named markets are available for this selection.")
    with i3:
        insight_card("03", "Monthly high", f"{peak['Month']} is the strongest month in {selected_year} at {fmt_money_mn(peak['Value_USD_Mn'])}. This is a descriptive peak, not a forecast." if peak is not None else "No monthly peak is available.")

    # -------------------------------------------------------------------------
    # COMMIT 28: RULE-BASED AUTOMATED MARKET INSIGHTS
    # -------------------------------------------------------------------------
    st.write("")
    section(
        "AUTOMATED MARKET INSIGHTS",
        "What changed, and where should you look closer?",
        "Evidence-based observations generated from the currently applied filters. The comparison uses the same selected months in the prior year and does not infer causes.",
    )
    st.caption(
        f"Analysis scope: {period_label} versus the same months in {prior_year}. "
        "Only commodities and named markets present in both periods are ranked. Missing records are not assumed to represent zero trade."
    )

    commodity_movers = build_yoy_movers(current, prior, "Commodity")
    partner_movers = build_yoy_movers(named_rows(current), named_rows(prior), "DisplayCountry")

    top_commodity_gain = (
        commodity_movers[commodity_movers["Change (US$ M)"] > 0]
        .sort_values("Change (US$ M)", ascending=False).head(1)
    ) if not commodity_movers.empty else pd.DataFrame()
    top_commodity_decline = (
        commodity_movers[commodity_movers["Change (US$ M)"] < 0]
        .sort_values("Change (US$ M)", ascending=True).head(1)
    ) if not commodity_movers.empty else pd.DataFrame()
    top_partner_growth = (
        partner_movers.dropna(subset=["YoY change (%)"])
        .sort_values("YoY change (%)", ascending=False).head(1)
    ) if not partner_movers.empty else pd.DataFrame()

    auto_cols = st.columns(3, gap="medium")
    with auto_cols[0]:
        if not top_commodity_gain.empty:
            row = top_commodity_gain.iloc[0]
            insight_card(
                "A1", "Largest commodity gain",
                f"{row['Commodity']} added {fmt_money_mn(row['Change (US$ M)'])} versus the comparable period, moving from {fmt_money_mn(row['Prior value (US$ M)'])} to {fmt_money_mn(row['Current value (US$ M)'])}."
            )
        else:
            insight_card("A1", "Largest commodity gain", "No positive commodity movement can be ranked from entities present in both comparison periods.")
    with auto_cols[1]:
        if not top_commodity_decline.empty:
            row = top_commodity_decline.iloc[0]
            insight_card(
                "A2", "Largest commodity decline",
                f"{row['Commodity']} declined by {fmt_money_mn(abs(row['Change (US$ M)']))} versus the comparable period."
            )
        else:
            insight_card("A2", "Largest commodity decline", "No negative commodity movement was found among comparable entities.")
    with auto_cols[2]:
        if not top_partner_growth.empty:
            row = top_partner_growth.iloc[0]
            insight_card(
                "A3", "Fastest-growing named market",
                f"{row['DisplayCountry']} recorded {row['YoY change (%)']:+.1f}% growth, an absolute change of {fmt_money_mn(row['Change (US$ M)'])}. Check the absolute movement alongside the percentage."
            )
        else:
            insight_card("A3", "Fastest-growing named market", "No named market with a positive prior-period baseline is available for a growth-rate comparison.")

    if prior.empty:
        st.info(
            f"No comparable trade records are available for {prior_year} in the selected scope. "
            "Automated year-on-year movement insights will appear when both periods contain records."
        )
    else:
        left_movers, right_movers = st.columns(2, gap="large")

        def _top_and_bottom(frame):
            if frame.empty:
                return frame.copy()
            positive = frame[frame["Change (US$ M)"] > 0].nlargest(5, "Change (US$ M)")
            negative = frame[frame["Change (US$ M)"] < 0].nsmallest(5, "Change (US$ M)")
            return pd.concat([positive, negative], ignore_index=True).drop_duplicates().sort_values(
                "Change (US$ M)", ascending=False
            )

        commodity_detail = _top_and_bottom(commodity_movers)
        partner_detail = _top_and_bottom(partner_movers)
        with left_movers:
            st.markdown("**Commodity movement drivers**")
            if commodity_detail.empty:
                st.info("No commodities have records in both comparison periods.")
            else:
                st.dataframe(
                    commodity_detail,
                    use_container_width=True,
                    hide_index=True,
                    height=compact_height(len(commodity_detail), max_height=340),
                    column_config={
                        "Current value (US$ M)": st.column_config.NumberColumn(format="$%.2fM"),
                        "Prior value (US$ M)": st.column_config.NumberColumn(format="$%.2fM"),
                        "Change (US$ M)": st.column_config.NumberColumn(format="$%.2fM"),
                        "YoY change (%)": st.column_config.NumberColumn(format="%.1f%%"),
                    },
                )
        with right_movers:
            st.markdown("**Named partner-market movement drivers**")
            if partner_detail.empty:
                st.info("No named partner markets have records in both comparison periods.")
            else:
                st.dataframe(
                    partner_detail,
                    use_container_width=True,
                    hide_index=True,
                    height=compact_height(len(partner_detail), max_height=340),
                    column_config={
                        "Current value (US$ M)": st.column_config.NumberColumn(format="$%.2fM"),
                        "Prior value (US$ M)": st.column_config.NumberColumn(format="$%.2fM"),
                        "Change (US$ M)": st.column_config.NumberColumn(format="$%.2fM"),
                        "YoY change (%)": st.column_config.NumberColumn(format="%.1f%%"),
                    },
                )

        export_parts = []
        if not commodity_movers.empty:
            export_parts.append(commodity_movers.assign(Dimension="Commodity").rename(columns={"Commodity": "Entity"}))
        if not partner_movers.empty:
            export_parts.append(partner_movers.assign(Dimension="Partner market").rename(columns={"DisplayCountry": "Entity"}))
        if export_parts:
            insight_export = pd.concat(export_parts, ignore_index=True)
            insight_export = insight_export[["Dimension", "Entity", "Current value (US$ M)", "Prior value (US$ M)", "Change (US$ M)", "YoY change (%)"]]
            st.download_button(
                "Download market insight evidence · CSV",
                data=insight_export.to_csv(index=False).encode("utf-8-sig"),
                file_name=f"petrotrade_market_insights_{selected_year}.csv",
                mime="text/csv",
                key="commit28_market_insight_export",
            )

    st.caption(
        "These insights are rule-based summaries of recorded DGCIS values, not AI-generated explanations. "
        "Large percentage changes can occur from small baselines; use absolute value changes and source coverage when interpreting them."
    )

    st.write("")
    section("01 / TIME SERIES", "Is recorded value moving up or down?", "Monthly values compare the selected year with the same months in the preceding year.")
    left, right = st.columns([1.35, 1], gap="large")
    with left:
        chart_data = []
        for period_df, period_name in [(prior, f"{prior_year} · comparable"), (current, f"{selected_year}{' · YTD' if partial else ''}")]:
            if period_df.empty:
                continue
            if len(known_flows) > 1:
                monthly_flow = period_df.groupby(["MonthNum", "Month", "Trade Flow"], as_index=False)["Value_USD_Bn"].sum()
                monthly_flow["Period"] = period_name
                chart_data.append(monthly_flow)
            else:
                monthly_flow = period_df.groupby(["MonthNum", "Month"], as_index=False)["Value_USD_Bn"].sum()
                monthly_flow["Trade Flow"] = period_name
                chart_data.append(monthly_flow)
        if chart_data:
            line_data = pd.concat(chart_data, ignore_index=True)
            if len(known_flows) > 1:
                line_data["Series"] = line_data["Period"] + " · " + line_data["Trade Flow"]
                color_field = "Series"
                chart_labels = {"Value_USD_Bn": "Value (US$ billion)", "Month": "Month"}
                chart_colors = PALETTE
            else:
                color_field = "Trade Flow"
                chart_labels = {"Value_USD_Bn": "Value (US$ billion)", "Month": "Month", "Trade Flow": "Period"}
                chart_colors = ["#71849B", TEAL]

            if selected_trend_style == "Area":
                fig = px.area(line_data, x="Month", y="Value_USD_Bn", color=color_field,
                              category_orders={"Month": month_labels}, color_discrete_sequence=chart_colors,
                              labels=chart_labels)
            elif selected_trend_style == "Grouped bars":
                fig = px.bar(line_data, x="Month", y="Value_USD_Bn", color=color_field, barmode="group",
                             category_orders={"Month": month_labels}, color_discrete_sequence=chart_colors,
                             labels=chart_labels)
            else:
                fig = px.line(line_data, x="Month", y="Value_USD_Bn", color=color_field, markers=True,
                              category_orders={"Month": month_labels}, color_discrete_sequence=chart_colors,
                              labels=chart_labels)
                fig.update_traces(line_width=3, marker_size=7)
            fig.update_traces(hovertemplate="%{x}<br>US$%{y:,.2f}B<extra>%{fullData.name}</extra>")
            fig.update_layout(hovermode="x unified", legend_title_text="", legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="left", x=0))
            fig.update_yaxes(tickprefix="$", ticksuffix="B", title="Value (US$ billion)")
            render_chart(fig, "overview_monthly_trend", 380)
        else:
            st.info("No monthly values are available for this period.")
    with right:
        if not commodity_totals.empty:
            mix = commodity_totals.copy()
            mix["Value_USD_Bn"] = mix["Value_USD_Mn"] / 1000
            fig = px.pie(mix, names="Commodity", values="Value_USD_Bn", hole=.68, color="Commodity", color_discrete_sequence=PALETTE)
            fig.update_traces(textposition="inside", textinfo="percent", marker=dict(line=dict(color="white", width=2)),
                              hovertemplate="%{label}<br>US$%{value:,.2f}B<br>%{percent}<extra></extra>")
            fig.add_annotation(text=f"{fmt_money_mn(current_total_mn)}<br><sup>recorded value</sup>", x=.5, y=.5, showarrow=False,
                               font=dict(size=16, color=NAVY), align="center")
            fig.update_layout(legend=dict(orientation="h", yanchor="bottom", y=-.15, xanchor="center", x=.5))
            render_chart(fig, "overview_commodity_mix", 380)

    st.write("")
    section("02 / HISTORICAL CONTEXT", "How does the selected period compare with earlier years?", "A partial year is marked YTD and should not be read as a complete annual total.")
    annual_scope = base_filtered[base_filtered["MonthNum"].isin(months_present)].copy()
    annual = annual_scope.groupby(["Year", "Trade Flow"], as_index=False)["Value_USD_Bn"].sum()
    annual_months = annual_scope.groupby(["Year", "Trade Flow"])["MonthNum"].nunique().reset_index(name="Months")
    annual = annual.merge(annual_months, on=["Year", "Trade Flow"], how="left")
    annual["Period"] = annual.apply(lambda r: f"{int(r['Year'])} · YTD" if int(r["Months"]) < 12 else str(int(r["Year"])), axis=1)
    if len(known_flows) > 1:
        fig = px.bar(annual, x="Period", y="Value_USD_Bn", color="Trade Flow", barmode="group", color_discrete_sequence=PALETTE,
                     labels={"Value_USD_Bn": "Recorded value (US$ billion)", "Period": "Reporting period"})
    else:
        annual_sum = annual_scope.groupby("Year", as_index=False)["Value_USD_Bn"].sum()
        annual_sum["Period"] = annual_sum["Year"].astype(str)
        annual_sum.loc[annual_sum["Year"] == selected_year, "Period"] = f"{selected_year} · selected" if len(months_present) < 12 else str(selected_year)
        fig = px.bar(annual_sum, x="Period", y="Value_USD_Bn", color="Period", color_discrete_sequence=[TEAL, "#365B78", "#6E9F93", "#E0B15A", "#83919B"],
                     labels={"Value_USD_Bn": "Recorded value (US$ billion)", "Period": "Reporting period"})
    fig.update_traces(texttemplate="US$%{y:.1f}B", textposition="outside", cliponaxis=False, hovertemplate="%{x}<br>US$%{y:,.2f}B<extra></extra>")
    fig.update_layout(showlegend=len(known_flows) > 1, yaxis_title="Value (US$ billion)", xaxis_title="Reporting period")
    render_chart(fig, "overview_annual_context", 360, legend=len(known_flows) > 1)

    # COMMIT 18: QUARTERLY TRADE PERFORMANCE ANALYSIS
    st.write("")
    section(
        "03 / QUARTERLY PERFORMANCE",
        "How does trade perform by quarter?",
        "Compare quarterly recorded values, year-on-year movement and commodity contributions within the same selected reporting months.",
    )
    quarter_control, quarter_context = st.columns([1.15, 2.85], gap="medium")
    with quarter_control:
        quarter_flow_options = flow_refinement_options("quarterly_performance_flow_scope")
        selected_quarter_flow = st.selectbox(
            "Additional flow filter",
            options=quarter_flow_options,
            index=0,
            key="quarterly_performance_flow_scope",
            disabled=len(quarter_flow_options) == 1,
            help="Use the global flow scope or narrow it to one currently included flow.",
        )
    with quarter_context:
        st.caption(
            f"The analysis uses {', '.join(month_labels)} in every reporting year, "
            f"with the current commodity and partner-market filters. The selected year "
            f"({selected_year}) is compared with {prior_year}. Quarter values are not annualized."
        )

    quarterly_scope = base_filtered.copy()
    if selected_quarter_flow != "Use global flow":
        quarterly_scope = quarterly_scope[
            quarterly_scope["Trade Flow"] == selected_quarter_flow
        ].copy()
    quarterly_summary = build_quarterly_summary(quarterly_scope, months_present)

    quarter_numbers = [1, 2, 3, 4]
    quarter_labels = [f"Q{quarter}" for quarter in quarter_numbers]
    selected_months_by_quarter = {
        quarter: sum(1 for month_num in months_present if ((month_num - 1) // 3) + 1 == quarter)
        for quarter in quarter_numbers
    }
    quarter_current = quarterly_summary[
        quarterly_summary["Year"] == selected_year
    ].copy() if not quarterly_summary.empty else pd.DataFrame()
    quarter_prior = quarterly_summary[
        quarterly_summary["Year"] == prior_year
    ].copy() if not quarterly_summary.empty else pd.DataFrame()

    current_lookup = (
        quarter_current.set_index("QuarterNum").to_dict("index")
        if not quarter_current.empty else {}
    )
    prior_lookup = (
        quarter_prior.set_index("QuarterNum").to_dict("index")
        if not quarter_prior.empty else {}
    )

    quarter_rows = []
    for quarter_num in quarter_numbers:
        current_item = current_lookup.get(quarter_num, {})
        prior_item = prior_lookup.get(quarter_num, {})
        current_value = current_item.get("Value_USD_Mn", np.nan)
        prior_value = prior_item.get("Value_USD_Mn", np.nan)
        selected_month_count = selected_months_by_quarter[quarter_num]
        yoy_value = (
            (current_value / prior_value - 1) * 100
            if pd.notna(current_value) and pd.notna(prior_value) and prior_value > 0
            else np.nan
        )
        if selected_month_count == 0:
            selection_label = "Not in selected months"
        elif selected_month_count < 3:
            selection_label = f"Partial · {selected_month_count}/3 months"
        else:
            selection_label = "Full · 3/3 months"
        quarter_rows.append(
            {
                "Quarter": f"Q{quarter_num}",
                "Selection": selection_label,
                "Months represented (selected year)": (
                    f"{int(current_item.get('Months Represented', 0))}/{selected_month_count}"
                    if selected_month_count else "—"
                ),
                "Current value (US$ B)": current_value / 1000 if pd.notna(current_value) else np.nan,
                "Comparable prior (US$ B)": prior_value / 1000 if pd.notna(prior_value) else np.nan,
                "YoY change (%)": yoy_value,
                "_current_value_mn": current_value,
            }
        )
    quarter_table = pd.DataFrame(quarter_rows)
    selected_quarter_table = quarter_table[
        quarter_table["Selection"] != "Not in selected months"
    ].copy()
    valid_current_quarters = selected_quarter_table[
        selected_quarter_table["_current_value_mn"].notna()
    ].copy()
    valid_yoy_quarters = selected_quarter_table[
        selected_quarter_table["YoY change (%)"].notna()
    ].copy()

    quarter_kpis = st.columns(4, gap="medium")
    selected_period_quarter_total = (
        float(quarter_current["Value_USD_Mn"].sum()) if not quarter_current.empty else np.nan
    )
    with quarter_kpis[0]:
        kpi_card(
            "SELECTED-PERIOD VALUE",
            fmt_money_mn(selected_period_quarter_total),
            f"{selected_year} · selected months only",
            TEAL,
        )
    with quarter_kpis[1]:
        best_quarter = (
            valid_current_quarters.loc[valid_current_quarters["_current_value_mn"].idxmax()]
            if not valid_current_quarters.empty else None
        )
        kpi_card(
            "STRONGEST QUARTER",
            best_quarter["Quarter"] if best_quarter is not None else "—",
            fmt_money_mn(best_quarter["_current_value_mn"]) if best_quarter is not None else "No value available",
            GREEN,
        )
    with quarter_kpis[2]:
        weakest_quarter = (
            valid_current_quarters.loc[valid_current_quarters["_current_value_mn"].idxmin()]
            if not valid_current_quarters.empty else None
        )
        kpi_card(
            "LOWEST-VALUE QUARTER",
            weakest_quarter["Quarter"] if weakest_quarter is not None else "—",
            fmt_money_mn(weakest_quarter["_current_value_mn"]) if weakest_quarter is not None else "No value available",
            "#9A8CFF",
        )
    with quarter_kpis[3]:
        best_yoy_quarter = (
            valid_yoy_quarters.loc[valid_yoy_quarters["YoY change (%)"].idxmax()]
            if not valid_yoy_quarters.empty else None
        )
        kpi_card(
            "STRONGEST QUARTERLY YoY",
            fmt_pct(best_yoy_quarter["YoY change (%)"]) if best_yoy_quarter is not None else "—",
            f"{best_yoy_quarter['Quarter']} · vs. {prior_year}" if best_yoy_quarter is not None else "No positive prior-year baseline",
            GREEN if best_yoy_quarter is not None and best_yoy_quarter["YoY change (%)"] >= 0 else RED,
        )

    if quarterly_summary.empty or selected_quarter_table.empty:
        empty_state(
            "Quarterly analysis is unavailable",
            "No matching records were found for the selected flow, commodity, partner-market and month filters.",
            "Choose another trade-flow scope or broaden the global analysis filters.",
        )
    else:
        quarter_chart_col, quarter_history_col = st.columns([1.15, 1], gap="large")
        with quarter_chart_col:
            quarter_figure = go.Figure()
            current_values = [
                current_lookup.get(q, {}).get("Value_USD_Bn", np.nan)
                for q in quarter_numbers
            ]
            prior_values = [
                prior_lookup.get(q, {}).get("Value_USD_Bn", np.nan)
                for q in quarter_numbers
            ]
            current_custom = [
                [selected_months_by_quarter[q], current_lookup.get(q, {}).get("Months Represented", 0)]
                for q in quarter_numbers
            ]
            prior_custom = [
                [selected_months_by_quarter[q], prior_lookup.get(q, {}).get("Months Represented", 0)]
                for q in quarter_numbers
            ]
            quarter_figure.add_trace(
                go.Bar(
                    name=f"{selected_year} selected",
                    x=quarter_labels,
                    y=current_values,
                    customdata=current_custom,
                    marker_color=TEAL,
                    hovertemplate=(
                        "%{x}<br>Value: US$%{y:,.2f}B<br>"
                        "Months selected: %{customdata[0]}/3<br>"
                        "Months represented in this selection: %{customdata[1]}<extra>%{fullData.name}</extra>"
                    ),
                )
            )
            quarter_figure.add_trace(
                go.Bar(
                    name=f"{prior_year} comparable",
                    x=quarter_labels,
                    y=prior_values,
                    customdata=prior_custom,
                    marker_color="#9A8CFF",
                    hovertemplate=(
                        "%{x}<br>Value: US$%{y:,.2f}B<br>"
                        "Months selected: %{customdata[0]}/3<br>"
                        "Months represented in this selection: %{customdata[1]}<extra>%{fullData.name}</extra>"
                    ),
                )
            )
            quarter_figure.update_layout(
                title="Selected year vs. comparable prior year",
                barmode="group",
                hovermode="x unified",
                legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="left", x=0),
                yaxis_title="Recorded value (US$ billion)",
            )
            quarter_figure.update_yaxes(tickprefix="$", ticksuffix="B")
            quarter_figure.update_xaxes(
                categoryorder="array",
                categoryarray=quarter_labels,
                title="Quarter",
            )
            render_chart(quarter_figure, "overview_quarterly_current_vs_prior", 390)

        with quarter_history_col:
            all_quarter_years = sorted(quarterly_scope["Year"].dropna().astype(int).unique().tolist())
            history_grid = pd.MultiIndex.from_product(
                [all_quarter_years, quarter_numbers],
                names=["Year", "QuarterNum"],
            ).to_frame(index=False)
            history_summary = history_grid.merge(
                quarterly_summary[["Year", "QuarterNum", "Value_USD_Bn"]],
                on=["Year", "QuarterNum"],
                how="left",
            )
            history_summary["Quarter"] = "Q" + history_summary["QuarterNum"].astype(str)
            history_summary.loc[
                history_summary["QuarterNum"].map(selected_months_by_quarter) == 0,
                "Value_USD_Bn",
            ] = np.nan
            history_figure = px.line(
                history_summary,
                x="Year",
                y="Value_USD_Bn",
                color="Quarter",
                markers=True,
                category_orders={"Quarter": quarter_labels},
                color_discrete_sequence=[TEAL, "#9A8CFF", "#F2B66D", "#6FA7F8"],
                labels={"Value_USD_Bn": "Recorded value (US$ billion)", "Year": "Reporting year"},
            )
            history_figure.update_traces(
                connectgaps=False,
                line=dict(width=2.6),
                marker=dict(size=7),
                hovertemplate="%{x}<br>US$%{y:,.2f}B<extra>%{fullData.name}</extra>",
            )
            history_figure.update_layout(
                title="Quarterly trend across available years",
                hovermode="x unified",
                legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="left", x=0),
                yaxis_title="Recorded value (US$ billion)",
            )
            history_figure.update_yaxes(tickprefix="$", ticksuffix="B")
            render_chart(history_figure, "overview_quarterly_historical_trend", 390)

        st.caption(
            "A quarter is marked partial when fewer than three calendar months are included by the global month filter. "
            "Months represented counts months with matching records after the selected filters; it is not a source-completeness certification. "
            "A blank value means no matching records were found, not confirmed zero trade."
        )

        st.write("")
        section(
            "QUARTERLY COMPOSITION",
            f"Which commodities contribute to each quarter in {selected_year}?",
            "The chart uses the selected months and active commodity, partner-market and trade-flow scope.",
        )
        quarter_commodity = quarterly_scope[
            (quarterly_scope["Year"] == selected_year)
            & quarterly_scope["MonthNum"].isin(months_present)
        ].copy()
        if quarter_commodity.empty:
            st.info("No commodity contributions are available for the selected year and trade-flow scope.")
        else:
            quarter_commodity["QuarterNum"] = ((quarter_commodity["MonthNum"].astype(int) - 1) // 3) + 1
            quarter_commodity["Quarter"] = "Q" + quarter_commodity["QuarterNum"].astype(str)
            quarter_commodity_summary = (
                quarter_commodity.groupby(["QuarterNum", "Quarter", "Commodity"], as_index=False)["Value_USD_Bn"]
                .sum()
            )
            quarter_commodity_figure = px.bar(
                quarter_commodity_summary,
                x="Quarter",
                y="Value_USD_Bn",
                color="Commodity",
                barmode="stack",
                category_orders={"Quarter": quarter_labels},
                color_discrete_sequence=PALETTE,
                labels={"Value_USD_Bn": "Recorded value (US$ billion)", "Quarter": "Quarter"},
            )
            quarter_commodity_figure.update_layout(
                hovermode="x unified",
                legend_title_text="Commodity",
                legend=dict(orientation="h", yanchor="bottom", y=-.30, xanchor="left", x=0),
                yaxis_title="Recorded value (US$ billion)",
            )
            quarter_commodity_figure.update_yaxes(tickprefix="$", ticksuffix="B")
            render_chart(quarter_commodity_figure, "overview_quarterly_commodity_mix", 390)

        st.write("")
        section(
            "QUARTERLY DETAIL",
            "Quarter-by-quarter comparison",
            f"The current period uses {selected_year}; the comparable period uses the same selected months in {prior_year}.",
        )
        visible_quarter_table = quarter_table.drop(columns=["_current_value_mn"])
        st.dataframe(
            visible_quarter_table,
            use_container_width=True,
            hide_index=True,
            column_config={
                "Current value (US$ B)": st.column_config.NumberColumn(format="$%.3fB"),
                "Comparable prior (US$ B)": st.column_config.NumberColumn(format="$%.3fB"),
                "YoY change (%)": st.column_config.NumberColumn(format="%.1f%%"),
            },
        )
        st.caption(
            "Year-on-year growth is calculated only when the comparable prior-year quarter has a positive value. "
            "When more than one direction-labelled flow is loaded, All loaded flows shows their combined recorded values, not a net trade balance."
        )

    # COMMIT 19: TRADE VALUE CONTRIBUTION ANALYSIS
    st.write("")
    section(
        "VALUE DRIVERS",
        "What drove the year-on-year change?",
        f"Decompose the recorded value movement from the comparable months in {prior_year} to {selected_year}. Positive contributors increase the total; negative contributors reduce it.",
    )
    driver_controls = st.columns([1.15, 1.15, 0.85], gap="medium")
    with driver_controls[0]:
        contribution_dimension = st.selectbox(
            "Contribution breakdown",
            ["Commodities", "Partner markets"],
            key="contribution_dimension_main",
            help="Choose whether to explain the value change by HS commodity chapter or by named partner market.",
        )
    with driver_controls[1]:
        contribution_flow_options = flow_refinement_options("contribution_flow_main")
        contribution_flow = st.selectbox(
            "Additional flow filter",
            contribution_flow_options,
            key="contribution_flow_main",
            disabled=len(contribution_flow_options) == 1,
            help="Use the global flow scope or narrow it to one currently included flow.",
        )
    with driver_controls[2]:
        contribution_top_n = st.selectbox(
            "Contributors to show",
            [5, 10, 15, 20],
            index=1,
            key="contribution_top_n_main",
            help="The largest contributors by absolute value change are shown individually; the remainder is grouped as Other.",
        )

    contribution_base = global_scope.copy()
    if contribution_flow != "Use global flow":
        contribution_base = contribution_base[
            contribution_base["Trade Flow"] == contribution_flow
        ].copy()

    contribution_current = contribution_base[
        (contribution_base["Year"] == selected_year)
        & contribution_base["MonthNum"].isin(months_present)
    ].copy()
    contribution_prior = contribution_base[
        (contribution_base["Year"] == prior_year)
        & contribution_base["MonthNum"].isin(months_present)
    ].copy()

    if contribution_dimension == "Commodities":
        # Commodity analysis follows the active partner-market filter.
        if selected_market != "All partner markets":
            contribution_current = contribution_current[
                contribution_current["DisplayCountry"] == selected_market
            ].copy()
            contribution_prior = contribution_prior[
                contribution_prior["DisplayCountry"] == selected_market
            ].copy()
        contribution_group_column = "Commodity"
        contribution_scope_note = (
            f"Commodity contributions use the active partner-market scope: {selected_market}."
            if selected_market != "All partner markets"
            else "Commodity contributions use all named and other retained partner records in the active filters."
        )
    else:
        # Partner contribution view intentionally scans all named markets so a
        # single-market global filter does not collapse this comparison to one row.
        contribution_current = named_rows(contribution_current)
        contribution_prior = named_rows(contribution_prior)
        contribution_group_column = "DisplayCountry"
        contribution_scope_note = (
            "Partner-market contributions scan all named markets; the global partner-market selector is not applied to this breakdown. "
            "The selected reporting year, months, commodity chapters and trade-flow choice are still respected."
        )

    if contribution_current.empty:
        st.info("No current-period records are available for this contribution selection. Try another flow or adjust the global filters.")
    elif contribution_prior.empty:
        st.info(
            f"No comparable records were found for {prior_year} in this contribution selection. "
            "Absolute year-on-year contributions cannot be calculated without a prior-period baseline."
        )
    else:
        contribution_summary = build_contribution_summary(
            contribution_current,
            contribution_prior,
            contribution_group_column,
        )
        if contribution_summary.empty:
            st.info("No contributor groups are available for the selected period.")
        else:
            contribution_net_change = float(contribution_summary["Change (US$ M)"].sum())
            positive_contributors = contribution_summary[
                contribution_summary["Change (US$ M)"] > 0
            ]
            negative_contributors = contribution_summary[
                contribution_summary["Change (US$ M)"] < 0
            ]
            best_positive = (
                positive_contributors.sort_values("Change (US$ M)", ascending=False).iloc[0]
                if not positive_contributors.empty else None
            )
            largest_negative = (
                negative_contributors.sort_values("Change (US$ M)", ascending=True).iloc[0]
                if not negative_contributors.empty else None
            )

            driver_kpis = st.columns(3, gap="medium")
            with driver_kpis[0]:
                kpi_card(
                    "NET VALUE CHANGE",
                    fmt_money_mn(contribution_net_change),
                    f"{selected_year} vs. matching months in {prior_year}",
                    GREEN if contribution_net_change >= 0 else RED,
                )
            with driver_kpis[1]:
                kpi_card(
                    "LARGEST POSITIVE CONTRIBUTOR",
                    str(best_positive["Contributor"]) if best_positive is not None else "None",
                    fmt_money_mn(best_positive["Change (US$ M)"]) if best_positive is not None else "No positive movement",
                    GREEN,
                )
            with driver_kpis[2]:
                kpi_card(
                    "LARGEST NEGATIVE CONTRIBUTOR",
                    str(largest_negative["Contributor"]) if largest_negative is not None else "None",
                    fmt_money_mn(largest_negative["Change (US$ M)"]) if largest_negative is not None else "No negative movement",
                    RED,
                )

            # Keep the chart readable while retaining the full net change:
            # smaller groups are consolidated into a single Other bar.
            ranked_contributors = contribution_summary.assign(
                _absolute_change=contribution_summary["Change (US$ M)"].abs()
            ).sort_values("_absolute_change", ascending=False)
            visible_contributors = ranked_contributors.head(contribution_top_n).copy()
            remaining_contributors = ranked_contributors.iloc[contribution_top_n:]
            waterfall_rows = visible_contributors[
                ["Contributor", "Current value (US$ M)", "Prior value (US$ M)", "Change (US$ M)"]
            ].copy()
            if not remaining_contributors.empty:
                other_row = pd.DataFrame([{
                    "Contributor": "Other contributors",
                    "Current value (US$ M)": remaining_contributors["Current value (US$ M)"].sum(),
                    "Prior value (US$ M)": remaining_contributors["Prior value (US$ M)"].sum(),
                    "Change (US$ M)": remaining_contributors["Change (US$ M)"].sum(),
                }])
                waterfall_rows = pd.concat([waterfall_rows, other_row], ignore_index=True)
            waterfall_rows = waterfall_rows.sort_values("Change (US$ M)", ascending=False)

            waterfall_figure = go.Figure(
                go.Waterfall(
                    name="Contribution",
                    orientation="v",
                    measure=["relative"] * len(waterfall_rows) + ["total"],
                    x=waterfall_rows["Contributor"].tolist() + ["Net change"],
                    y=waterfall_rows["Change (US$ M)"].astype(float).tolist() + [contribution_net_change],
                    text=[
                        f"{value:+,.1f}M"
                        for value in waterfall_rows["Change (US$ M)"].astype(float).tolist()
                    ] + [f"{contribution_net_change:+,.1f}M"],
                    textposition="outside",
                    increasing={"marker": {"color": GREEN}},
                    decreasing={"marker": {"color": RED}},
                    totals={"marker": {"color": TEAL}},
                    connector={"line": {"color": "#61758F", "width": 1}},
                    hovertemplate="%{x}<br>Value change: US$%{y:,.1f}M<extra></extra>",
                )
            )
            waterfall_figure.update_layout(
                title="How each contributor adds to or reduces the net change",
                showlegend=False,
                yaxis_title="Change in recorded value (US$ million)",
                xaxis_title="",
                margin=dict(l=18, r=28, t=52, b=70),
            )
            waterfall_figure.update_yaxes(ticksuffix="M", zeroline=True, zerolinecolor="#60748D")
            waterfall_figure.update_xaxes(tickangle=-18)
            render_chart(waterfall_figure, "overview_value_contribution_waterfall", 440, legend=False)

            contribution_table = contribution_summary[
                [
                    "Contributor",
                    "Current value (US$ M)",
                    "Prior value (US$ M)",
                    "Change (US$ M)",
                    "YoY change (%)",
                ]
            ].copy()
            st.dataframe(
                contribution_table,
                use_container_width=True,
                hide_index=True,
                height=compact_height(len(contribution_table), max_height=420),
                column_config={
                    "Current value (US$ M)": st.column_config.NumberColumn(format="$%.1fM"),
                    "Prior value (US$ M)": st.column_config.NumberColumn(format="$%.1fM"),
                    "Change (US$ M)": st.column_config.NumberColumn(format="$%.1fM"),
                    "YoY change (%)": st.column_config.NumberColumn(format="%.1f%%"),
                },
            )
            st.caption(contribution_scope_note)
            if contribution_flow == "Use global flow" and selected_trade_flow == "All loaded flows" and len(scoped_available_flows) > 1:
                st.caption(
                    "All loaded flows combines the recorded values from each loaded source. "
                    "It is not a net import/export balance."
                )
            st.caption(
                "Absolute contribution is current-period value minus comparable prior-period value. "
                "YoY percentage is unavailable when the prior-period group value is zero. "
                "The chart groups smaller contributors into Other contributors when necessary; the table retains every group."
            )


    section("04 / LEADING MARKETS", "Which named markets have the largest recorded values?", "Aggregate labels are excluded from the ranking. Change the live scope above to recalculate these rankings.")
    top_markets = partner_totals.head(top_partner_count).sort_values("Value_USD_Mn")
    if not top_markets.empty:
        top_markets["Value_USD_Bn"] = top_markets["Value_USD_Mn"] / 1000
        fig = px.bar(top_markets, x="Value_USD_Bn", y="DisplayCountry", orientation="h", text="Value_USD_Bn",
                     color="Value_USD_Bn", color_continuous_scale=["#F8D6CA", TEAL, NAVY],
                     labels={"Value_USD_Bn": "Value (US$ billion)", "DisplayCountry": "Partner market"})
        fig.update_traces(texttemplate="US$%{x:.2f}B", textposition="outside", cliponaxis=False,
                          hovertemplate="%{y}<br>US$%{x:,.2f}B<extra></extra>")
        fig.update_layout(coloraxis_showscale=False, yaxis_title="", xaxis_title="Value (US$ billion)")
        render_chart(fig, "overview_top_markets", 400, legend=False)

    # COMMIT 20: TRADE SEASONALITY EXPLORER
    st.write("")
    section(
        "05 / SEASONALITY",
        "When does trade typically strengthen?",
        "Explore recurring monthly patterns across the available reporting years. The selected year is excluded from its historical benchmark; results describe past patterns and are not forecasts.",
    )
    season_controls = st.columns([1.1, 1.2, 1.0], gap="medium")
    with season_controls[0]:
        season_dimension = st.selectbox(
            "Seasonality scope",
            ["Overall", "Commodity", "Partner market"],
            key="seasonality_dimension_main",
        )
    with season_controls[1]:
        season_flow_options = flow_refinement_options("seasonality_flow_main")
        season_flow = st.selectbox(
            "Additional flow filter",
            season_flow_options,
            key="seasonality_flow_main",
            disabled=len(season_flow_options) == 1,
            help="Use the global flow scope or narrow it to one currently included flow.",
        )

    season_base = global_scope.copy()
    if selected_market != "All partner markets":
        season_base = season_base[season_base["DisplayCountry"].eq(selected_market)].copy()
    if season_flow != "Use global flow":
        season_base = season_base[season_base["Trade Flow"] == season_flow].copy()

    season_entity = None
    if season_dimension == "Commodity":
        season_entities = sorted(season_base["Commodity"].dropna().unique().tolist())
        if season_entities:
            with season_controls[2]:
                default_idx = season_entities.index(leader["Commodity"]) if leader is not None and leader["Commodity"] in season_entities else 0
                season_entity = st.selectbox("Commodity", season_entities, index=default_idx, key="seasonality_commodity_main")
            season_base = season_base[season_base["Commodity"] == season_entity].copy()
    elif season_dimension == "Partner market":
        season_base = named_rows(season_base)
        season_entities = sorted(season_base["DisplayCountry"].dropna().unique().tolist())
        if season_entities:
            default_market_idx = season_entities.index(selected_market) if selected_market in season_entities else 0
            with season_controls[2]:
                season_entity = st.selectbox("Partner market", season_entities, index=default_market_idx, key="seasonality_market_main")
            season_base = season_base[season_base["DisplayCountry"] == season_entity].copy()
        else:
            with season_controls[2]:
                st.selectbox("Partner market", ["No named markets available"], disabled=True, key="seasonality_market_empty")
    else:
        with season_controls[2]:
            st.caption("All selected commodities and partner markets")

    if season_base.empty:
        st.info("No records are available for this seasonality scope. Try another commodity, partner market or trade flow.")
    else:
        season_year_month = (
            season_base.groupby(["Year", "MonthNum"], as_index=False)["Value_USD_Mn"]
            .sum()
            .query("MonthNum >= 1 and MonthNum <= 12")
        )
        season_year_month["Month"] = season_year_month["MonthNum"].map(lambda n: MONTH_ORDER[int(n) - 1])
        season_year_month["Year"] = season_year_month["Year"].astype(int)
        season_year_month["Year total"] = season_year_month.groupby("Year")["Value_USD_Mn"].transform("sum")
        season_year_month["Monthly share (%)"] = np.where(
            season_year_month["Year total"] > 0,
            season_year_month["Value_USD_Mn"] / season_year_month["Year total"] * 100,
            np.nan,
        )

        season_history = season_year_month[season_year_month["Year"] != selected_year].copy()
        season_current = season_year_month[season_year_month["Year"] == selected_year].copy()
        if season_history.empty:
            st.info("At least one reporting year other than the selected year is needed to calculate a historical seasonal benchmark.")
        else:
            history_monthly = (
                season_history.groupby("MonthNum", as_index=False)
                .agg(**{
                    "Historical average value (US$ M)": ("Value_USD_Mn", "mean"),
                    "Historical average share (%)": ("Monthly share (%)", "mean"),
                    "Years represented": ("Year", "nunique"),
                })
            )
            current_monthly = season_current[["MonthNum", "Value_USD_Mn", "Monthly share (%)"]].rename(
                columns={
                    "Value_USD_Mn": "Selected-year value (US$ M)",
                    "Monthly share (%)": "Selected-year share (%)",
                }
            )
            season_comparison = pd.DataFrame({"MonthNum": range(1, 13)})
            season_comparison = season_comparison.merge(history_monthly, on="MonthNum", how="left")
            season_comparison = season_comparison.merge(current_monthly, on="MonthNum", how="left")
            season_comparison["Month"] = season_comparison["MonthNum"].map(lambda n: MONTH_ORDER[int(n) - 1])

            available_benchmark = season_comparison.dropna(subset=["Historical average share (%)"])
            if available_benchmark.empty:
                st.info("Historical monthly values are not sufficient to build a seasonal profile.")
            else:
                strongest = available_benchmark.loc[available_benchmark["Historical average share (%)"].idxmax()]
                weakest = available_benchmark.loc[available_benchmark["Historical average share (%)"].idxmin()]
                kpi_a, kpi_b, kpi_c = st.columns(3, gap="medium")
                with kpi_a:
                    kpi_card("HISTORICALLY STRONGEST MONTH", strongest["Month"], f"Average share: {strongest['Historical average share (%)']:.1f}%", TEAL)
                with kpi_b:
                    kpi_card("HISTORICALLY WEAKEST MONTH", weakest["Month"], f"Average share: {weakest['Historical average share (%)']:.1f}%", "#E0B15A")
                with kpi_c:
                    kpi_card("HISTORICAL BASELINE", f"{season_history['Year'].nunique()} years", "Selected year excluded", "#365B78")

                season_heat = season_year_month.pivot(
                    index="Year", columns="MonthNum", values="Monthly share (%)"
                ).reindex(columns=range(1, 13))
                season_heat.columns = MONTH_ORDER
                heat_fig = go.Figure(
                    go.Heatmap(
                        z=season_heat.values,
                        x=MONTH_ORDER,
                        y=season_heat.index.astype(str).tolist(),
                        colorscale=[[0, "#25364D"], [0.5, "#397F83"], [1, TEAL]],
                        colorbar=dict(title="Share (%)"),
                        hovertemplate="Year %{y}<br>%{x}<br>Share: %{z:.2f}%<extra></extra>",
                        connectgaps=False,
                    )
                )
                heat_fig.update_layout(title="Monthly share of each year's recorded value", xaxis_title="Month", yaxis_title="Reporting year")
                render_chart(heat_fig, "overview_seasonality_heatmap", max(330, 28 * len(season_heat) + 110), legend=False)

                profile_fig = go.Figure()
                profile_fig.add_trace(go.Bar(
                    x=season_comparison["Month"],
                    y=season_comparison["Historical average share (%)"],
                    name="Historical average",
                    marker_color="#6FA7F8",
                    hovertemplate="%{x}<br>Historical average: %{y:.2f}%<extra></extra>",
                ))
                profile_fig.add_trace(go.Scatter(
                    x=season_comparison["Month"],
                    y=season_comparison["Selected-year share (%)"],
                    name=f"{selected_year}",
                    mode="lines+markers",
                    line=dict(color=TEAL, width=3),
                    marker=dict(size=8),
                    connectgaps=False,
                    hovertemplate="%{x}<br>Selected year: %{y:.2f}%<extra></extra>",
                ))
                profile_fig.update_layout(
                    title=f"{selected_year} monthly profile vs. historical average",
                    xaxis_title="Month",
                    yaxis_title="Share of year's recorded value (%)",
                    barmode="group",
                )
                render_chart(profile_fig, "overview_seasonality_profile", 390)

                season_table = season_comparison[[
                    "Month", "Selected-year value (US$ M)", "Historical average value (US$ M)",
                    "Selected-year share (%)", "Historical average share (%)", "Years represented",
                ]].copy()
                st.dataframe(
                    season_table,
                    use_container_width=True,
                    hide_index=True,
                    column_config={
                        "Selected-year value (US$ M)": st.column_config.NumberColumn(format="$%.1fM"),
                        "Historical average value (US$ M)": st.column_config.NumberColumn(format="$%.1fM"),
                        "Selected-year share (%)": st.column_config.NumberColumn(format="%.2f%%"),
                        "Historical average share (%)": st.column_config.NumberColumn(format="%.2f%%"),
                        "Years represented": st.column_config.NumberColumn(format="%d"),
                    },
                )
                scope_label = season_dimension if season_dimension == "Overall" else f"{season_dimension}: {season_entity}"
                st.caption(
                    f"Scope: {scope_label} · Flow: {season_flow}. Monthly shares are calculated within each reporting year's available records. "
                    "Missing months remain blank rather than being treated as zero. The historical benchmark is the unweighted average of annual monthly shares, excluding the selected year."
                )
                if season_flow == "Use global flow" and selected_trade_flow == "All loaded flows" and len(scoped_available_flows) > 1:
                    st.caption("Combined flows show the sum of loaded recorded values, not a net import/export balance.")


    st.write("")
    st.write("")
    section("SCENARIO LAB", "Test a what-if change for one commodity", "Adjust the growth assumption to see how a hypothetical change would affect the selected-period value. This is a sensitivity exercise, not a forecast.")
    with st.container(border=True):
        scenario_left, scenario_right = st.columns([1.0, 1.5], gap="large")
        with scenario_left:
            scenario_commodity = st.selectbox(
                "Commodity to stress-test",
                options=selected_commodities,
                key="scenario_commodity_main",
                format_func=lambda name: f"HS {hs_code_by_commodity[name]} · {name}" if name in hs_code_by_commodity else name,
            )
            scenario_growth = st.slider(
                "Assumed value change (%)",
                min_value=-50,
                max_value=100,
                value=10,
                step=5,
                key="scenario_growth_main",
                help="For example, +10% tests a scenario where the selected commodity's value is 10% higher than its recorded baseline.",
            )
        scenario_base = current.loc[current["Commodity"] == scenario_commodity, "Value_USD_Mn"].sum()
        scenario_result = scenario_base * (1 + scenario_growth / 100)
        scenario_delta = scenario_result - scenario_base
        with scenario_right:
            s1, s2, s3 = st.columns(3)
            s1.metric("Recorded baseline", fmt_money_mn(scenario_base))
            s2.metric("Scenario value", fmt_money_mn(scenario_result), delta=fmt_money_mn(scenario_delta))
            s3.metric("Assumption", f"{scenario_growth:+d}%")
            scenario_plot = pd.DataFrame({
                "Scenario": ["Recorded baseline", f"What-if {scenario_growth:+d}%"],
                "Value (US$ billion)": [scenario_base / 1000, scenario_result / 1000],
            })
            fig = px.bar(
                scenario_plot, x="Scenario", y="Value (US$ billion)", color="Scenario",
                color_discrete_sequence=["#71849B", TEAL], text="Value (US$ billion)",
                labels={"Value (US$ billion)": "Value (US$ billion)"},
            )
            fig.update_traces(texttemplate="US$%{y:.2f}B", textposition="outside", cliponaxis=False,
                              hovertemplate="%{x}<br>US$%{y:,.2f}B<extra></extra>")
            fig.update_layout(showlegend=False, yaxis_title="Value (US$ billion)", xaxis_title="", margin=dict(l=10, r=15, t=25, b=15))
            render_chart(fig, "overview_scenario_lab", 300, legend=False)

    # =============================================================================
    # COMMIT 26: PRICE INTELLIGENCE
    # =============================================================================


@st.fragment
def render_price_intelligence_fragment():
    section(
        "GLOBAL COMMODITY CONTEXT / PRICE INTELLIGENCE",
        "Track crude benchmarks alongside India's trade activity",
        "Explore historical World Bank crude-oil benchmarks, compare monthly movements, and add PPAC consumption as domestic context. Price and trade values remain separate measures.",
    )

    price_data = load_prepared_price_dataset(WORLD_BANK_PRICE_FILE, "World Bank monthly price data")
    ppac_monthly_data = load_external_dataset(PPAC_MONTHLY_FILE, "PPAC monthly consumption data")
    ppac_annual_data = load_external_dataset(PPAC_ANNUAL_FILE, "PPAC annual consumption data")

    if price_data.empty:
        empty_state(
            "World Bank price data is unavailable",
            "The Price Intelligence page needs the processed World Bank monthly prices file.",
            "Check that `data/processed/worldbank/world_bank_monthly_prices.csv` exists, then run the preprocessing script.",
        )
    else:
        crude_benchmarks = [
            "Crude oil, average", "Crude oil, Brent", "Crude oil, Dubai", "Crude oil, WTI"
        ]
        available_benchmarks = [name for name in crude_benchmarks if name in set(price_data["Commodity"])]

        if not available_benchmarks:
            st.warning("The processed World Bank file does not contain the expected crude-oil benchmark series.")
        else:
            control_a, control_b, control_c = st.columns([1.1, 1, 1])
            with control_a:
                selected_benchmark = st.selectbox(
                    "Crude benchmark", available_benchmarks,
                    index=available_benchmarks.index("Crude oil, average") if "Crude oil, average" in available_benchmarks else 0,
                    key="price_intelligence_benchmark",
                )
            with control_b:
                history_choice = st.selectbox(
                    "Historical window", ["All available history", "Last 10 years", "Last 5 years", "Last 2 years"],
                    key="price_intelligence_window",
                )
            with control_c:
                show_trade_context = st.checkbox("Compare with DGCIS trade value", value=True, key="price_intelligence_trade_context")

            selected_prices = price_data[price_data["Commodity"] == selected_benchmark].copy()
            selected_prices = selected_prices.sort_values("Date")
            if history_choice != "All available history" and not selected_prices.empty:
                years_back = {"Last 10 years": 10, "Last 5 years": 5, "Last 2 years": 2}[history_choice]
                cutoff = selected_prices["Date"].max() - pd.DateOffset(years=years_back)
                selected_prices = selected_prices[selected_prices["Date"] >= cutoff].copy()

            if selected_prices.empty:
                empty_state("No benchmark observations", "No observations are available for this benchmark and historical window.")
            else:
                selected_prices = selected_prices.sort_values("Date").reset_index(drop=True)
                latest_row = selected_prices.iloc[-1]
                latest_date = latest_row["Date"]
                latest_price = float(latest_row["Price"])
                previous_month = selected_prices[selected_prices["Date"] == latest_date - pd.DateOffset(months=1)]
                previous_year = selected_prices[selected_prices["Date"] == latest_date - pd.DateOffset(years=1)]
                mom_change = ((latest_price / float(previous_month.iloc[-1]["Price"])) - 1) * 100 if not previous_month.empty and float(previous_month.iloc[-1]["Price"]) != 0 else np.nan
                yoy_change = ((latest_price / float(previous_year.iloc[-1]["Price"])) - 1) * 100 if not previous_year.empty and float(previous_year.iloc[-1]["Price"]) != 0 else np.nan
                unit_label = str(latest_row.get("Unit", "Source unit"))

                k1, k2, k3, k4 = st.columns(4, gap="medium")
                k1.metric("LATEST OBSERVATION", f"${latest_price:,.2f}", latest_date.strftime("%b %Y"))
                k2.metric("MONTH-ON-MONTH", f"{mom_change:+.1f}%" if pd.notna(mom_change) else "—", "vs. previous calendar month")
                k3.metric("YEAR-ON-YEAR", f"{yoy_change:+.1f}%" if pd.notna(yoy_change) else "—", "vs. same month previous year")
                k4.metric("AVAILABLE OBSERVATIONS", f"{len(selected_prices):,}", unit_label)

                st.caption(f"Source: World Bank Commodity Markets Pink Sheet · {selected_benchmark} · Unit: {unit_label}. Latest observation in the selected series: {latest_date:%B %Y}.")
                section("01 / BENCHMARK HISTORY", f"{selected_benchmark} price movement", "Monthly nominal benchmark values from the World Bank workbook. Gaps in the source are not interpolated.")
                price_fig = px.line(
                    selected_prices, x="Date", y="Price", markers=False,
                    labels={"Date": "Month", "Price": f"Price ({unit_label})"},
                    color_discrete_sequence=[TEAL],
                )
                price_fig.update_traces(hovertemplate="%{x|%b %Y}<br>Price: $%{y:,.2f}<extra></extra>")
                price_fig.update_layout(yaxis_title=f"{unit_label}", xaxis_title="", margin=dict(l=10, r=15, t=25, b=10))
                render_chart(price_fig, "price_intelligence_historical_trend", 390, legend=False)

                benchmark_compare = price_data[price_data["Commodity"].isin(available_benchmarks)].copy()
                benchmark_compare = benchmark_compare.sort_values("Date")
                section("02 / BENCHMARK COMPARISON", "How do the crude benchmarks differ?", "Compare the four benchmark series where observations overlap. The chart retains the source's USD-per-barrel units.")
                compare_fig = px.line(
                    benchmark_compare, x="Date", y="Price", color="Commodity",
                    labels={"Date": "Month", "Price": "Price (USD/barrel)", "Commodity": "Benchmark"},
                    color_discrete_sequence=PALETTE,
                )
                compare_fig.update_layout(yaxis_title="USD per barrel", xaxis_title="", margin=dict(l=10, r=15, t=25, b=10), legend_title_text="")
                render_chart(compare_fig, "price_intelligence_benchmark_comparison", 390, legend=True)

                if show_trade_context:
                    section("03 / TRADE CONTEXT", "Benchmark prices and recorded trade value", "Monthly DGCIS values are aggregated using the applied commodity, partner-market and month filters. The two measures use separate axes and should not be interpreted as a causal relationship.")
                    trade_monthly = base_filtered.groupby(["Year", "MonthNum"], as_index=False)["Value_USD_Mn"].sum()
                    trade_monthly["Date"] = pd.to_datetime(dict(year=trade_monthly["Year"], month=trade_monthly["MonthNum"], day=1), errors="coerce")
                    trade_monthly = trade_monthly.dropna(subset=["Date"])
                    trade_monthly = trade_monthly[trade_monthly["Date"].between(selected_prices["Date"].min(), selected_prices["Date"].max())]
                    price_trade = selected_prices[["Date", "Price"]].merge(trade_monthly[["Date", "Value_USD_Mn"]], on="Date", how="inner")
                    if price_trade.empty:
                        st.info("There are no overlapping months between the selected benchmark window and the currently loaded DGCIS trade records.")
                    else:
                        trade_fig = go.Figure()
                        trade_fig.add_trace(go.Scatter(x=price_trade["Date"], y=price_trade["Price"], name=f"{selected_benchmark} ({unit_label})", mode="lines", yaxis="y1", line=dict(color=TEAL, width=2.5)))
                        trade_fig.add_trace(go.Scatter(x=price_trade["Date"], y=price_trade["Value_USD_Mn"] / 1000, name="DGCIS recorded value (US$ B)", mode="lines", yaxis="y2", line=dict(color="#F2B84B", width=2.2)))
                        trade_fig.update_layout(
                            yaxis=dict(title=f"Crude price ({unit_label})"),
                            yaxis2=dict(title="DGCIS recorded value (US$ B)", overlaying="y", side="right"),
                            xaxis_title="", hovermode="x unified", margin=dict(l=10, r=20, t=25, b=10),
                            legend=dict(orientation="h", y=1.12),
                        )
                        render_chart(trade_fig, "price_intelligence_trade_context", 400, legend=True)
                        st.caption(f"Overlapping monthly observations: {len(price_trade):,}. DGCIS value is the sum of the applied trade-data scope; when multiple flows are loaded, it is a combined recorded value, not a net balance.")

                section("04 / DOMESTIC CONSUMPTION CONTEXT", "What does PPAC report about petroleum consumption?", "PPAC monthly and annual datasets are displayed separately because their reporting frequencies and units differ.")
                ppac_left, ppac_right = st.columns(2, gap="large")
                with ppac_left:
                    st.markdown("**Monthly product consumption**")
                    if not ppac_monthly_data.empty:
                        ppac_monthly_data["Date"] = pd.to_datetime(ppac_monthly_data["Date"], errors="coerce")
                        ppac_monthly_data["Quantity"] = pd.to_numeric(ppac_monthly_data["Quantity"], errors="coerce")
                        products = sorted(ppac_monthly_data["Product"].dropna().unique().tolist())
                        if products:
                            chosen_product = st.selectbox("PPAC product", products, key="price_intelligence_ppac_product")
                            product_history = ppac_monthly_data[ppac_monthly_data["Product"] == chosen_product].dropna(subset=["Date", "Quantity"]).sort_values("Date")
                            ppac_fig = px.line(product_history, x="Date", y="Quantity", markers=True, labels={"Date": "Month", "Quantity": "Consumption (000 metric tonnes)"}, color_discrete_sequence=["#62C6B8"])
                            ppac_fig.update_layout(xaxis_title="", yaxis_title="000 metric tonnes", margin=dict(l=10, r=10, t=20, b=10))
                            render_chart(ppac_fig, "price_intelligence_ppac_monthly", 300, legend=False)
                            st.caption(f"PPAC monthly CSV · {chosen_product} · quantity in thousand metric tonnes.")
                    else:
                        st.info("PPAC monthly consumption file is not available.")
                with ppac_right:
                    st.markdown("**Annual consumption (Ready Reckoner, table 6.1)**")
                    if not ppac_annual_data.empty:
                        ppac_annual_data["Consumption"] = pd.to_numeric(ppac_annual_data["Consumption"], errors="coerce")
                        annual_products = sorted(ppac_annual_data["Product"].dropna().unique().tolist())
                        if annual_products:
                            chosen_annual_product = st.selectbox("Annual product", annual_products, key="price_intelligence_ppac_annual_product")
                            annual_history = ppac_annual_data[ppac_annual_data["Product"] == chosen_annual_product].dropna(subset=["Consumption"]).copy()
                            annual_history = annual_history.sort_values("FinancialYear")
                            annual_fig = px.bar(annual_history, x="FinancialYear", y="Consumption", labels={"FinancialYear": "Financial year", "Consumption": "Consumption (MMT)"}, color_discrete_sequence=["#5B8DEF"])
                            annual_fig.update_layout(xaxis_title="", yaxis_title="Million metric tonnes", margin=dict(l=10, r=10, t=20, b=10))
                            render_chart(annual_fig, "price_intelligence_ppac_annual", 300, legend=False)
                            st.caption("PPAC Ready Reckoner worksheet 6.1 · annual quantities in million metric tonnes.")
                    else:
                        st.info("PPAC annual consumption file is not available.")

                with st.expander("Data sources, definitions and limitations", expanded=False):
                    st.markdown(
                        "- **World Bank:** Monthly Prices worksheet from the Commodity Markets Pink Sheet workbook. Benchmark prices are nominal USD series; units are retained from the source.\n"
                        "- **PPAC monthly:** Product consumption in thousand metric tonnes; uploaded coverage is April 2020 to August 2023.\n"
                        "- **PPAC annual:** Ready Reckoner worksheet 6.1, reported in million metric tonnes by financial year.\n"
                        "- **DGCIS:** Trade values are recorded in US dollars. They are not physical quantities and are not directly comparable to PPAC consumption.\n"
                        "- No annual-to-monthly interpolation, missing-value filling, or causal inference is performed."
                    )


    # =============================================================================
    # COMMIT 27: DOMESTIC PETROLEUM FUNDAMENTALS
    # =============================================================================


@st.fragment
def render_domestic_fundamentals_fragment():
    section(
        "PPAC / DOMESTIC FUNDAMENTALS",
        "How is India's domestic petroleum market moving?",
        "Explore domestic product consumption, LPG marketing and state-level petroleum sales using PPAC Ready Reckoner tables and the monthly consumption resource. Each frequency and source unit is kept separate.",
    )
    st.markdown(
        "<div class='info-panel'><b>Reading this page:</b> annual product consumption is reported in million metric tonnes (MMT); monthly product consumption and LPG marketing quantities are in thousand metric tonnes (TMT); state-wise sales are also in TMT. Annual data is not allocated across months. State totals exclude source regional subtotals.</div>",
        unsafe_allow_html=True,
    )

    ppac_monthly = load_external_dataset(PPAC_MONTHLY_FILE, "PPAC monthly consumption")
    ppac_annual = load_external_dataset(PPAC_ANNUAL_FILE, "PPAC annual consumption")
    ppac_lpg = load_external_dataset(PPAC_LPG_FILE, "PPAC LPG marketing (Table 7.1)")
    ppac_state_products = load_external_dataset(PPAC_STATE_PRODUCT_FILE, "PPAC state product sales (Tables 6.3A/6.3B)")
    ppac_state_annual = load_external_dataset(PPAC_STATE_ANNUAL_FILE, "PPAC state annual sales (Table 6.4A)")

    available_blocks = [
        not ppac_annual.empty or not ppac_monthly.empty,
        not ppac_lpg.empty,
        not ppac_state_annual.empty or not ppac_state_products.empty,
    ]
    if not any(available_blocks):
        st.warning(
            "The PPAC processed files for this page are not available yet. "
            "Place the raw PPAC files under `data/external/ppac/` and run `python preprocess_external_data.py`."
        )
    else:
        domestic_section = st.segmented_control(
            "Domestic analysis",
            options=["Consumption trends", "LPG fundamentals", "State analysis"],
            default="Consumption trends",
            key="domestic_fundamentals_section",
            label_visibility="collapsed",
            selection_mode="single",
        )
        domestic_section = domestic_section or "Consumption trends"

        # ---------------------------------------------------------------------
        # TAB 1: Consumption trends
        # ---------------------------------------------------------------------
        if domestic_section == "Consumption trends":
            section(
                "01 / CONSUMPTION",
                "Product consumption over time",
                "Use the annual Ready Reckoner series for long-run coverage and the monthly CSV for higher-frequency detail. Their units and reporting periods are not combined.",
            )
            annual_left, annual_right = st.columns([1.0, 1.0], gap="large")
            with annual_left:
                st.markdown("**Annual product consumption · Ready Reckoner Table 6.1**")
                if not ppac_annual.empty:
                    annual_view = ppac_annual.copy()
                    annual_view["Consumption"] = pd.to_numeric(annual_view["Consumption"], errors="coerce")
                    annual_view = annual_view.dropna(subset=["FinancialYear", "Product", "Consumption"])
                    annual_products = sorted(annual_view["Product"].unique().tolist())
                    default_annual = annual_products.index("HSD") if "HSD" in annual_products else 0
                    annual_product = st.selectbox(
                        "Annual product",
                        annual_products,
                        index=default_annual,
                        key="domestic_annual_product",
                    )
                    annual_history = annual_view[annual_view["Product"] == annual_product].copy()
                    annual_history["FYStart"] = pd.to_numeric(annual_history["FinancialYear"].str[:4], errors="coerce")
                    annual_history = annual_history.sort_values("FYStart")
                    latest_annual = annual_history.iloc[-1]
                    previous_annual = annual_history.iloc[-2] if len(annual_history) > 1 else None
                    annual_yoy = np.nan
                    if previous_annual is not None and previous_annual["Consumption"] != 0:
                        annual_yoy = (latest_annual["Consumption"] / previous_annual["Consumption"] - 1) * 100
                    a1, a2 = st.columns(2)
                    a1.metric(
                        "LATEST FINANCIAL YEAR",
                        f"{latest_annual['Consumption']:,.2f} MMT",
                        str(latest_annual["FinancialYear"]),
                    )
                    a2.metric(
                        "YEAR-ON-YEAR CHANGE",
                        f"{annual_yoy:+.1f}%" if pd.notna(annual_yoy) else "—",
                        "Compared with the preceding financial year",
                    )
                    annual_fig = px.line(
                        annual_history,
                        x="FinancialYear",
                        y="Consumption",
                        markers=True,
                        labels={"FinancialYear": "Financial year", "Consumption": "Consumption (MMT)"},
                        color_discrete_sequence=["#5B8DEF"],
                    )
                    annual_fig.update_layout(xaxis_title="", yaxis_title="Million metric tonnes", margin=dict(l=10, r=12, t=24, b=10))
                    render_chart(annual_fig, "domestic_annual_consumption_trend", 330, legend=False)
                    st.caption("Source: PPAC Ready Reckoner, Table 6.1. Annual consumption is reported in MMT.")
                else:
                    st.info("Annual PPAC consumption file is unavailable. Run the preprocessing script to generate it.")

            with annual_right:
                st.markdown("**Monthly product consumption · PPAC monthly CSV**")
                if not ppac_monthly.empty:
                    monthly_view = ppac_monthly.copy()
                    monthly_view["Date"] = pd.to_datetime(monthly_view["Date"], errors="coerce")
                    monthly_view["Quantity"] = pd.to_numeric(monthly_view["Quantity"], errors="coerce")
                    monthly_view = monthly_view.dropna(subset=["Date", "Quantity", "Product"])
                    monthly_products = sorted(monthly_view["Product"].unique().tolist())
                    default_monthly = monthly_products.index("HSD") if "HSD" in monthly_products else 0
                    monthly_product = st.selectbox(
                        "Monthly product",
                        monthly_products,
                        index=default_monthly,
                        key="domestic_monthly_product",
                    )
                    monthly_history = monthly_view[monthly_view["Product"] == monthly_product].sort_values("Date").copy()
                    latest_monthly = monthly_history.iloc[-1]
                    prior_month = monthly_history[monthly_history["Date"] == latest_monthly["Date"] - pd.DateOffset(months=1)]
                    prior_year_month = monthly_history[monthly_history["Date"] == latest_monthly["Date"] - pd.DateOffset(years=1)]
                    mom = np.nan
                    yoy = np.nan
                    if not prior_month.empty and float(prior_month.iloc[-1]["Quantity"]) != 0:
                        mom = (latest_monthly["Quantity"] / prior_month.iloc[-1]["Quantity"] - 1) * 100
                    if not prior_year_month.empty and float(prior_year_month.iloc[-1]["Quantity"]) != 0:
                        yoy = (latest_monthly["Quantity"] / prior_year_month.iloc[-1]["Quantity"] - 1) * 100
                    m1, m2 = st.columns(2)
                    m1.metric(
                        "LATEST MONTH",
                        f"{latest_monthly['Quantity']:,.1f} TMT",
                        latest_monthly["Date"].strftime("%b %Y"),
                    )
                    m2.metric(
                        "YEAR-ON-YEAR CHANGE",
                        f"{yoy:+.1f}%" if pd.notna(yoy) else "—",
                        "Same month in prior year; only if present",
                    )
                    monthly_fig = px.line(
                        monthly_history,
                        x="Date",
                        y="Quantity",
                        markers=True,
                        labels={"Date": "Month", "Quantity": "Consumption (TMT)"},
                        color_discrete_sequence=["#62C6B8"],
                    )
                    monthly_fig.update_layout(xaxis_title="", yaxis_title="Thousand metric tonnes", margin=dict(l=10, r=12, t=24, b=10))
                    render_chart(monthly_fig, "domestic_monthly_consumption_trend", 330, legend=False)
                    st.caption(
                        f"Source: PPAC monthly product-consumption CSV · {monthly_product} · "
                        f"{monthly_history['Date'].min():%b %Y} to {monthly_history['Date'].max():%b %Y}. "
                        "The uploaded monthly source has a shorter coverage window than the annual table."
                    )
                else:
                    st.info("Monthly PPAC consumption file is unavailable. Run the preprocessing script to generate it.")

        # ---------------------------------------------------------------------
        # TAB 2: LPG marketing and supply context
        # ---------------------------------------------------------------------
        elif domestic_section == "LPG fundamentals":
            section(
                "02 / LPG FUNDAMENTALS",
                "Production, consumption and imports",
                "PPAC Table 7.1 reports LPG production, consumption, marketing and imports in TMT. The reported import-dependency percentage is kept as a separate source metric.",
            )
            if ppac_lpg.empty:
                st.info("PPAC LPG marketing data is unavailable. Run the updated preprocessing script to extract Table 7.1.")
            else:
                lpg_view = ppac_lpg.copy()
                lpg_view["Value"] = pd.to_numeric(lpg_view["Value"], errors="coerce")
                lpg_view = lpg_view.dropna(subset=["FinancialYear", "Metric", "Value"])
                financial_years = sorted(lpg_view["FinancialYear"].unique().tolist())
                selected_lpg_fy = st.selectbox(
                    "Financial year",
                    financial_years,
                    index=len(financial_years) - 1,
                    key="domestic_lpg_financial_year",
                )
                year_lpg = lpg_view[lpg_view["FinancialYear"] == selected_lpg_fy]

                def lpg_value(metric_name):
                    match = year_lpg[year_lpg["Metric"].str.casefold() == metric_name.casefold()]
                    return float(match.iloc[0]["Value"]) if not match.empty else np.nan

                lpg_production = lpg_value("LPG production")
                lpg_consumption = lpg_value("LPG consumption")
                lpg_imports = lpg_value("Imports")
                dependency = lpg_value("Import dependency percentage of LPG^")
                lpg_kpis = st.columns(4, gap="medium")
                lpg_kpis[0].metric("LPG PRODUCTION", f"{lpg_production:,.0f} TMT" if pd.notna(lpg_production) else "—")
                lpg_kpis[1].metric("LPG CONSUMPTION", f"{lpg_consumption:,.0f} TMT" if pd.notna(lpg_consumption) else "—")
                lpg_kpis[2].metric("REPORTED IMPORTS", f"{lpg_imports:,.0f} TMT" if pd.notna(lpg_imports) else "—")
                lpg_kpis[3].metric("IMPORT DEPENDENCY", f"{dependency * 100:,.1f}%" if pd.notna(dependency) else "—", "PPAC reported fraction")

                comparable_metrics = ["LPG production", "LPG consumption", "Imports", "PSU sales"]
                lpg_trend = lpg_view[lpg_view["Metric"].isin(comparable_metrics)].copy()
                lpg_trend["Metric"] = pd.Categorical(lpg_trend["Metric"], categories=comparable_metrics, ordered=True)
                lpg_trend = lpg_trend.sort_values(["FinancialYear", "Metric"])
                trend_fig = px.line(
                    lpg_trend,
                    x="FinancialYear",
                    y="Value",
                    color="Metric",
                    markers=True,
                    labels={"FinancialYear": "Financial year", "Value": "Quantity (TMT)", "Metric": "LPG metric"},
                    color_discrete_sequence=["#5B8DEF", "#62C6B8", "#F2B84B", "#B69CFF"],
                )
                trend_fig.update_layout(xaxis_title="", yaxis_title="Thousand metric tonnes", margin=dict(l=10, r=12, t=24, b=10), legend_title_text="")
                render_chart(trend_fig, "domestic_lpg_supply_demand_trend", 380, legend=True)

                dependency_history = lpg_view[lpg_view["Metric"].str.casefold() == "import dependency percentage of lpg^"].sort_values("FinancialYear").copy()
                if not dependency_history.empty:
                    dependency_history["Dependency (%)"] = dependency_history["Value"] * 100
                    dependency_fig = px.bar(
                        dependency_history,
                        x="FinancialYear",
                        y="Dependency (%)",
                        labels={"FinancialYear": "Financial year", "Dependency (%)": "Reported import dependency (%)"},
                        color_discrete_sequence=["#F2B84B"],
                    )
                    dependency_fig.update_layout(xaxis_title="", yaxis_title="Percent", margin=dict(l=10, r=12, t=24, b=10))
                    render_chart(dependency_fig, "domestic_lpg_import_dependency", 280, legend=False)
                with st.expander("LPG metric definitions and caveats", expanded=False):
                    st.markdown(
                        "- **Production, consumption, imports and PSU sales:** values as reported in PPAC Table 7.1, in thousand metric tonnes (TMT).\n"
                        "- **Import dependency:** the source value is a fraction; the chart displays it as a percentage.\n"
                        "- Production minus consumption is not presented as an import requirement. Stock changes, exports and other supply-chain components are outside this simplified view.\n"
                        "- These are descriptive source indicators, not a full national energy-balance calculation."
                    )

        # ---------------------------------------------------------------------
        # TAB 3: State/UT analysis
        # ---------------------------------------------------------------------
        elif domestic_section == "State analysis":
            section(
                "03 / STATE & UT ANALYSIS",
                "Where are petroleum-product sales concentrated?",
                "Compare state-wise total POL sales over time using Table 6.4A and product-level state sales for FY 2025-26 using Tables 6.3A and 6.3B.",
            )
            if ppac_state_annual.empty and ppac_state_products.empty:
                st.info("State-wise PPAC files are unavailable. Run the updated preprocessing script to extract Tables 6.3A, 6.3B and 6.4A.")
            else:
                state_left, state_right = st.columns([1, 1], gap="large")
                with state_left:
                    if not ppac_state_annual.empty:
                        state_annual_view = ppac_state_annual.copy()
                        state_annual_view["Sales_TMT"] = pd.to_numeric(state_annual_view["Sales_TMT"], errors="coerce")
                        state_annual_view = state_annual_view.dropna(subset=["FinancialYear", "State", "Sales_TMT"])
                        state_years = sorted(state_annual_view["FinancialYear"].unique().tolist())
                        selected_state_fy = st.selectbox(
                            "State ranking financial year",
                            state_years,
                            index=len(state_years) - 1,
                            key="domestic_state_ranking_fy",
                        )
                        selected_state_year = state_annual_view[state_annual_view["FinancialYear"] == selected_state_fy]
                        top_states = selected_state_year.sort_values("Sales_TMT", ascending=False).head(15)
                        ranking_fig = px.bar(
                            top_states.sort_values("Sales_TMT"),
                            x="Sales_TMT",
                            y="State",
                            orientation="h",
                            labels={"Sales_TMT": "Total POL sales (TMT)", "State": "State / UT"},
                            color_discrete_sequence=["#5B8DEF"],
                        )
                        ranking_fig.update_layout(xaxis_title="Thousand metric tonnes", yaxis_title="", margin=dict(l=10, r=12, t=24, b=10))
                        render_chart(ranking_fig, "domestic_state_sales_ranking", 460, legend=False)
                        st.caption("Source: PPAC Ready Reckoner Table 6.4A. The source footnote says domestic sales figures include private imports and SEZ sales data.")
                    else:
                        st.info("State annual sales history is unavailable.")

                with state_right:
                    if not ppac_state_annual.empty:
                        state_options = sorted(state_annual_view["State"].unique().tolist())
                        preferred_state = "Uttar Pradesh" if "Uttar Pradesh" in state_options else state_options[0]
                        selected_state = st.selectbox(
                            "State / UT historical trend",
                            state_options,
                            index=state_options.index(preferred_state),
                            key="domestic_selected_state",
                        )
                        state_history = state_annual_view[state_annual_view["State"] == selected_state].copy()
                        state_history["FYStart"] = pd.to_numeric(state_history["FinancialYear"].str[:4], errors="coerce")
                        state_history = state_history.sort_values("FYStart")
                        state_trend_fig = px.line(
                            state_history,
                            x="FinancialYear",
                            y="Sales_TMT",
                            markers=True,
                            labels={"FinancialYear": "Financial year", "Sales_TMT": "Total POL sales (TMT)"},
                            color_discrete_sequence=["#62C6B8"],
                        )
                        state_trend_fig.update_layout(xaxis_title="", yaxis_title="Thousand metric tonnes", margin=dict(l=10, r=12, t=24, b=10))
                        render_chart(state_trend_fig, "domestic_state_historical_trend", 330, legend=False)
                    else:
                        selected_state = None
                        state_options = []

                if not ppac_state_products.empty:
                    product_view = ppac_state_products.copy()
                    product_view["Sales_TMT"] = pd.to_numeric(product_view["Sales_TMT"], errors="coerce")
                    product_view["PerCapitaSales_Kg"] = pd.to_numeric(product_view["PerCapitaSales_Kg"], errors="coerce")
                    state_products = sorted(product_view.loc[product_view["Product"] != "Total all POL products", "Product"].dropna().unique().tolist())
                    if state_products:
                        selected_state_product = st.selectbox(
                            "Product for state comparison · FY 2025-26",
                            state_products,
                            index=state_products.index("HSD") if "HSD" in state_products else 0,
                            key="domestic_state_product",
                        )
                        product_ranking = product_view[product_view["Product"] == selected_state_product].sort_values("Sales_TMT", ascending=False).head(15)
                        product_fig = px.bar(
                            product_ranking.sort_values("Sales_TMT"),
                            x="Sales_TMT",
                            y="State",
                            orientation="h",
                            labels={"Sales_TMT": f"{selected_state_product} sales (TMT)", "State": "State / UT"},
                            color_discrete_sequence=["#F2B84B"],
                        )
                        product_fig.update_layout(xaxis_title="Thousand metric tonnes", yaxis_title="", margin=dict(l=10, r=12, t=24, b=10))
                        render_chart(product_fig, "domestic_state_product_ranking", 410, legend=False)
                        if selected_state is not None:
                            state_product_mix = product_view[
                                (product_view["State"] == selected_state)
                                & (product_view["Product"] != "Total all POL products")
                            ].sort_values("Sales_TMT", ascending=False)
                            if not state_product_mix.empty:
                                st.markdown(f"**Reported product sales mix · {safe(selected_state)} · FY 2025-26**")
                                mix_fig = px.bar(
                                    state_product_mix,
                                    x="Product",
                                    y="Sales_TMT",
                                    labels={"Sales_TMT": "Sales (TMT)", "Product": "Product"},
                                    color_discrete_sequence=["#8FB5FF"],
                                )
                                mix_fig.update_layout(xaxis_title="", yaxis_title="Thousand metric tonnes", margin=dict(l=10, r=10, t=20, b=10))
                                render_chart(mix_fig, "domestic_state_product_mix", 300, legend=False)

                with st.expander("State data notes", expanded=False):
                    st.markdown(
                        "- **Tables 6.3A and 6.3B:** state/UT product-level sales for FY 2025-26, reported in TMT. Per-capita columns are retained from the source where available.\n"
                        "- **Table 6.4A:** state/UT annual total petroleum-product sales from FY 2018-19 to FY 2025-26, in TMT.\n"
                        "- Region headings, regional subtotal rows and the All India Total are excluded from state rankings to prevent double-counting.\n"
                        "- The Table 6.4A source note says domestic sales include private imports and SEZ sales data. These data are sales, not a direct measure of household use or total domestic production."
                    )


    # =============================================================================
    # COMMIT 23: TRADE ANOMALY & OUTLIER MONITOR
    # =============================================================================


@st.fragment
def render_anomaly_monitor_fragment():
    section(
        "TRADE SIGNALS / ANOMALY MONITOR",
        "Where has recorded trade moved unusually?",
        "Screen monthly commodity or partner-market values against their own trailing history. Alerts are statistical signals for investigation, not proof of errors or forecasts.",
    )
    st.markdown(
        "<div class='info-panel'><b>Detection method:</b> each entity-month is compared with up to the previous 12 calendar months. "
        "At least 6 prior observations are required. A robust Z-score based on median absolute deviation is preferred, "
        "with a standard-deviation fallback when the historical MAD is zero. The target month is excluded from its baseline.</div>",
        unsafe_allow_html=True,
    )

    anomaly_controls = st.columns([1.05, 1.15, 1.0, 1.15], gap="medium")
    with anomaly_controls[0]:
        anomaly_dimension = st.selectbox(
            "Entity dimension", ["Commodity", "Partner market"],
            key="anomaly_dimension_commit23",
            help="Detect unusual movements separately for each commodity chapter or named partner market.",
        )
    with anomaly_controls[1]:
        anomaly_flow_options = flow_refinement_options("anomaly_flow_commit23")
        anomaly_flow = st.selectbox(
            "Additional flow filter",
            anomaly_flow_options,
            key="anomaly_flow_commit23",
            disabled=len(anomaly_flow_options) == 1,
            help="Use the global flow scope or narrow it to one currently included flow.",
        )
    with anomaly_controls[2]:
        anomaly_lookback = st.selectbox(
            "Recent period", [6, 12, 18, 24, 36], index=1,
            format_func=lambda value: f"Last {value} months",
            key="anomaly_lookback_commit23",
        )
    with anomaly_controls[3]:
        anomaly_severity_filter = st.selectbox(
            "Show severity", ["All severities", "High & Critical", "Critical only"],
            key="anomaly_severity_commit23",
        )

    anomaly_scope = global_scope.copy()
    if selected_market != "All partner markets":
        anomaly_scope = anomaly_scope[anomaly_scope["DisplayCountry"] == selected_market].copy()
    if anomaly_flow != "Use global flow":
        anomaly_scope = anomaly_scope[anomaly_scope["Trade Flow"] == anomaly_flow].copy()

    if anomaly_dimension == "Partner market":
        anomaly_scope = named_rows(anomaly_scope)
        anomaly_entity_column = "DisplayCountry"
        anomaly_entity_label = "Partner market"
    else:
        anomaly_entity_column = "Commodity"
        anomaly_entity_label = "Commodity"

    if anomaly_scope.empty:
        st.info("No records are available for the selected anomaly-monitor scope. Adjust the global filters or trade-flow selection.")
    else:
        anomaly_monthly = (
            anomaly_scope.groupby([anomaly_entity_column, "Date"], as_index=False)["Value_USD_Mn"]
            .sum()
            .sort_values(["Date", anomaly_entity_column])
        )
        anomaly_results_all = detect_monthly_anomalies(
            anomaly_monthly, entity_column=anomaly_entity_column,
            baseline_months=12, min_history=6,
        )
        latest_anomaly_date = pd.to_datetime(anomaly_monthly["Date"]).max()
        anomaly_start_date = latest_anomaly_date.to_period("M").to_timestamp() - pd.DateOffset(months=anomaly_lookback - 1)
        recent_anomalies = (
            anomaly_results_all[anomaly_results_all["Date"] >= anomaly_start_date].copy()
            if not anomaly_results_all.empty else anomaly_results_all.copy()
        )
        if anomaly_severity_filter == "High & Critical" and not recent_anomalies.empty:
            recent_anomalies = recent_anomalies[recent_anomalies["Severity"].isin(["High", "Critical"])].copy()
        elif anomaly_severity_filter == "Critical only" and not recent_anomalies.empty:
            recent_anomalies = recent_anomalies[recent_anomalies["Severity"] == "Critical"].copy()

        all_recent_count = int((anomaly_results_all["Date"] >= anomaly_start_date).sum()) if not anomaly_results_all.empty else 0
        critical_count = int((recent_anomalies["Severity"] == "Critical").sum()) if not recent_anomalies.empty else 0
        high_count = int((recent_anomalies["Severity"] == "High").sum()) if not recent_anomalies.empty else 0
        moderate_count = int((recent_anomalies["Severity"] == "Moderate").sum()) if not recent_anomalies.empty else 0
        entity_count = int(anomaly_monthly[anomaly_entity_column].nunique())

        metric_cols = st.columns(4, gap="medium")
        with metric_cols[0]:
            kpi_card("ANOMALIES IN PERIOD", f"{all_recent_count:,}", f"Before severity filter · last {anomaly_lookback} months", "#5B8DEF")
        with metric_cols[1]:
            kpi_card("CRITICAL", f"{critical_count:,}", "Visible after severity filter", "#FF7182")
        with metric_cols[2]:
            kpi_card("HIGH", f"{high_count:,}", "Visible after severity filter", "#F2B84B")
        with metric_cols[3]:
            kpi_card("ENTITIES SCANNED", f"{entity_count:,}", f"{anomaly_entity_label.lower()} series", "#8FB5FF")

        if anomaly_results_all.empty:
            st.info("There are not enough historical monthly observations to calculate anomaly scores. Each entity needs at least 6 prior monthly observations before a month can be assessed.")
        elif recent_anomalies.empty:
            st.success("No observations meet the selected severity threshold in this recent period. This does not establish that all trade movements are normal; it means no values crossed the configured statistical thresholds.")
        else:
            severity_order = ["Moderate", "High", "Critical"]
            severity_colors = {"Moderate": "#5B8DEF", "High": "#F2B84B", "Critical": "#FF7182"}
            recent_anomalies["Severity"] = pd.Categorical(recent_anomalies["Severity"], categories=severity_order, ordered=True)
            recent_anomalies["Month"] = recent_anomalies["Date"].dt.strftime("%b %Y")
            timeline = px.scatter(
                recent_anomalies.sort_values("Date"),
                x="Date", y=anomaly_entity_column, color="Severity",
                size="Absolute anomaly score", size_max=20,
                color_discrete_map=severity_colors,
                category_orders={"Severity": severity_order},
                hover_data={
                    "Month": True,
                    "Actual value (US$ M)": ":.2f",
                    "Historical median (US$ M)": ":.2f",
                    "Deviation (%)": ":.1f",
                    "Robust Z-score": ":.2f",
                    "Absolute anomaly score": False,
                    "Direction": True,
                    "Date": False,
                },
                labels={anomaly_entity_column: anomaly_entity_label, "Date": "Reporting month", "Robust Z-score": "Absolute anomaly score"},
            )
            timeline.update_layout(
                title="Anomaly timeline · each marker is an unusual entity-month",
                xaxis_title="Reporting month", yaxis_title=anomaly_entity_label,
                legend_title="Severity", margin=dict(l=18, r=25, t=55, b=35),
            )
            render_chart(timeline, "commit23_anomaly_timeline", max(380, min(650, 34 * min(entity_count, 14) + 150)))

            display_columns = [
                "Date", anomaly_entity_column, "Actual value (US$ M)",
                "Historical median (US$ M)", "Deviation (%)", "Robust Z-score",
                "Direction", "Severity", "Baseline observations", "Scoring method",
            ]
            anomaly_table = recent_anomalies[display_columns].copy().sort_values(
                ["Date", "Robust Z-score"], ascending=[False, False]
            )
            anomaly_table["Date"] = anomaly_table["Date"].dt.strftime("%b %Y")
            st.markdown("#### Detected observations")
            st.dataframe(
                anomaly_table, use_container_width=True, hide_index=True,
                height=compact_height(len(anomaly_table), max_height=560),
                column_config={
                    "Actual value (US$ M)": st.column_config.NumberColumn(format="$%.2fM"),
                    "Historical median (US$ M)": st.column_config.NumberColumn(format="$%.2fM"),
                    "Deviation (%)": st.column_config.NumberColumn(format="%.1f%%"),
                    "Robust Z-score": st.column_config.NumberColumn(format="%.2f"),
                    "Baseline observations": st.column_config.NumberColumn(format="%d"),
                },
            )
            csv_bytes = anomaly_table.to_csv(index=False).encode("utf-8-sig")
            st.download_button(
                "Download anomaly observations · CSV", data=csv_bytes,
                file_name=f"petrotrade_anomalies_{anomaly_dimension.lower().replace(' ', '_')}_{anomaly_lookback}m.csv",
                mime="text/csv", key="download_commit23_anomalies",
            )

        with st.expander("How to interpret anomaly scores", expanded=False):
            st.markdown(
                "- **Moderate:** absolute score from 2.0 to below 2.5.\n"
                "- **High:** absolute score from 2.5 to below 3.5.\n"
                "- **Critical:** absolute score of 3.5 or higher.\n"
                "- A positive score means the recorded value is above its historical median; a negative score means it is below.\n"
                "- Percentage deviation is unavailable when the historical median is zero.\n"
                "- Missing months are not converted to zero, and each month is assessed only against earlier observations.\n"
                "- These are screening signals. Check source coverage, reporting revisions, commodity composition and market context before drawing conclusions."
            )
        if anomaly_flow == "Use global flow" and selected_trade_flow == "All loaded flows" and len(scoped_available_flows) > 1:
            st.caption("All loaded flows combines the recorded values from each loaded source. It is not a net import/export balance.")
        st.caption(
            f"Scope: {anomaly_entity_label} · {len(selected_commodities)} selected HS chapters · {selected_market}. "
            "Baseline: previous 12 calendar months, minimum 6 observed months. The recent-period selector filters displayed alerts; the historical baseline always uses prior observations only."
        )


    # =============================================================================
    # PAGE 2: COMMODITY BREAKDOWN
    # =============================================================================


@st.fragment
def render_commodity_breakdown_fragment():
    section("COMMODITY INTELLIGENCE", "Categorise every selected commodity group", "Each row combines the HS chapter, a readable commodity group, a higher-level segment, and recorded value for the selected year.")
    st.markdown(
        "<div class='info-panel'><b>What this page tells you:</b> compare the scale of each category, see which groups are strengthening or weakening year over year, and inspect the month-by-month pattern. These are broad HS chapter groups. The source does not provide product-level detail within a chapter.</div>",
        unsafe_allow_html=True,
    )

    left, right = st.columns([1.15, 1], gap="large")
    with left:
        commodity_bar = current.groupby(["Commodity", "Commodity Category", "Trade Flow"], as_index=False)["Value_USD_Bn"].sum()
        if len(known_flows) > 1:
            fig = px.bar(commodity_bar, x="Commodity", y="Value_USD_Bn", color="Trade Flow", barmode="group", color_discrete_sequence=PALETTE,
                         labels={"Value_USD_Bn": "Value (US$ billion)", "Commodity": "Commodity group"}, hover_data=["Commodity Category"])
        else:
            commodity_bar = current.groupby(["Commodity", "Commodity Category"], as_index=False)["Value_USD_Bn"].sum().sort_values("Value_USD_Bn")
            fig = px.bar(commodity_bar, x="Value_USD_Bn", y="Commodity", orientation="h", color="Value_USD_Bn", color_continuous_scale=["#F8D6CA", TEAL, NAVY],
                         labels={"Value_USD_Bn": "Value (US$ billion)", "Commodity": "Commodity group"}, hover_data=["Commodity Category"])
        fig.update_layout(coloraxis_showscale=False, xaxis_title="Value (US$ billion)", yaxis_title="" if len(known_flows) == 1 else "Commodity group")
        render_chart(fig, "commodity_current_value", 420, legend=len(known_flows) > 1)
    with right:
        if has_both_flows:
            both = current[current["Trade Flow"].isin(["Imports", "Exports"])].groupby(["Commodity", "Trade Flow"], as_index=False)["Value_USD_Bn"].sum()
            pivot = both.pivot(index="Commodity", columns="Trade Flow", values="Value_USD_Bn").fillna(0)
            pivot["Balance (Exports − Imports)"] = pivot.get("Exports", 0) - pivot.get("Imports", 0)
            bal = pivot.reset_index().sort_values("Balance (Exports − Imports)")
            fig = px.bar(bal, x="Balance (Exports − Imports)", y="Commodity", orientation="h", color="Balance (Exports − Imports)",
                         color_continuous_scale=[RED, "#24354B", GREEN], labels={"Balance (Exports − Imports)": "Net balance (US$ billion)"})
            fig.add_vline(x=0, line_dash="dash", line_color="#748394")
            fig.update_layout(coloraxis_showscale=False, xaxis_title="Exports minus imports (US$ billion)", yaxis_title="")
            render_chart(fig, "commodity_balance", 420, legend=False)
        else:
            segment = current.groupby("Commodity Category", as_index=False)["Value_USD_Bn"].sum().sort_values("Value_USD_Bn", ascending=False)
            fig = px.treemap(segment, path=["Commodity Category"], values="Value_USD_Bn", color="Value_USD_Bn",
                             color_continuous_scale=["#DDEFF0", "#6E9F93", TEAL, NAVY], labels={"Value_USD_Bn": "Value (US$ billion)"})
            fig.update_traces(texttemplate="%{label}<br>US$%{value:.2f}B", hovertemplate="%{label}<br>US$%{value:,.2f}B<extra></extra>")
            fig.update_layout(coloraxis_showscale=False)
            render_chart(fig, "commodity_segment_treemap", 420, legend=False)

    st.write("")
    section("MONTHLY PATTERN", "When does each commodity group run above its own average?", "Each row is indexed to that commodity's own monthly average in the selected year (=100), so the largest group does not dominate the colour scale.")
    heat = current.groupby(["Commodity", "MonthNum", "Month"], as_index=False)["Value_USD_Mn"].sum()
    if not heat.empty:
        pivot = heat.pivot(index="Commodity", columns="MonthNum", values="Value_USD_Mn").reindex(selected_commodities)
        pivot = pivot.reindex(columns=months_present)
        indexed = pivot.div(pivot.mean(axis=1).replace(0, np.nan), axis=0) * 100
        fig = go.Figure(data=go.Heatmap(
            z=indexed.values,
            x=[pd.Timestamp(year=2000, month=int(m), day=1).strftime("%b") for m in indexed.columns],
            y=indexed.index.tolist(),
            colorscale=[[0, "#14263C"], [.65, "#397F79"], [1, TEAL]],
            zmid=100,
            colorbar=dict(title="Index", thickness=13),
            hovertemplate="%{y}<br>%{x}<br>Index: %{z:.0f} (100 = category's own monthly average)<extra></extra>",
        ))
        fig.update_layout(xaxis_title="Month", yaxis_title="Commodity group")
        render_chart(fig, "commodity_monthly_heatmap", 330, legend=False)

    st.write("")
    section("COMMODITY LEDGER", "Annual imports, exports and trade balance by category", "Import/export columns are populated only for the flow-specific datasets you have loaded. Missing flows remain blank rather than being treated as zero.")
    ledger = build_commodity_ledger(current, prior, selected_commodities, known_flows)
    display_ledger = ledger.copy()
    for col in ["Recorded value (US$ B)", "Imports (US$ B)", "Exports (US$ B)", "Export − import (US$ B)"]:
        if col in display_ledger.columns:
            display_ledger[col] = display_ledger[col].map(lambda x: f"{x:,.2f}" if pd.notna(x) else "—")
    for col in ["YoY recorded change (%)", "Import YoY (%)", "Export YoY (%)"]:
        if col in display_ledger.columns:
            display_ledger[col] = display_ledger[col].map(fmt_pct)
    st.dataframe(display_ledger, use_container_width=True, hide_index=True, height=compact_height(len(display_ledger), max_height=360))
    st.download_button("Download commodity ledger", ledger.to_csv(index=False).encode("utf-8-sig"), file_name=f"petrotrade_commodity_ledger_{selected_year}.csv", mime="text/csv")

    # ============================================================
    # COMMIT 04: COMMODITY COMPARISON ANALYSIS
    # ============================================================

    st.write("")

    section(
        "COMMODITY COMPARISON",
        "Compare commodity performance side by side",
        "Select multiple commodity groups to compare recorded values, "
        "monthly movement and year-on-year performance."
    )

    comparison_options = list(selected_commodities)
    comparison_key = "commodity_comparison_selection"

    # Keep saved selections valid when global filters change.
    if comparison_key not in st.session_state:
        st.session_state[comparison_key] = comparison_options[:3]
    else:
        st.session_state[comparison_key] = [
            x for x in st.session_state[comparison_key]
            if x in comparison_options
        ]

    if not st.session_state[comparison_key] and comparison_options:
        st.session_state[comparison_key] = comparison_options[:2]

    comparison_selection = st.multiselect(
        "Select commodity groups to compare",
        options=comparison_options,
        key=comparison_key,
        help="Select at least two commodity groups."
    )

    comparison_flow_options = flow_refinement_options("comparison_flow_key")
    comparison_flow = st.selectbox(
        "Additional flow filter",
        options=comparison_flow_options,
        key="comparison_flow_key",
        disabled=len(comparison_flow_options) == 1,
        help="Use the global flow scope or narrow it to one currently included flow.",
    )

    if len(comparison_selection) < 2:

        empty_state(
            "Select at least two commodities",
            "Commodity comparison requires two or more selected HS chapters.",
            "Choose additional commodity groups using the selector above."
        )

    else:

        comparison_current = current[
            current["Commodity"].isin(comparison_selection)
        ].copy()

        comparison_prior = prior[
            prior["Commodity"].isin(comparison_selection)
        ].copy()

        if comparison_flow != "Use global flow":
            comparison_current = comparison_current[
                comparison_current["Trade Flow"] == comparison_flow
            ].copy()

            comparison_prior = comparison_prior[
                comparison_prior["Trade Flow"] == comparison_flow
            ].copy()

        if comparison_current.empty:

            empty_state(
                "No comparison records available",
                "The selected commodities and trade flow have no records "
                "for the current reporting period.",
                "Try another flow or widen the selected reporting months."
            )

        else:

            # Aggregate current-period values.
            current_summary = (
                comparison_current
                .groupby("Commodity", as_index=False)["Value_USD_Mn"]
                .sum()
                .rename(columns={
                    "Value_USD_Mn": "Current_Mn"
                })
            )

            # Aggregate matching prior-year values.
            prior_summary = (
                comparison_prior
                .groupby("Commodity", as_index=False)["Value_USD_Mn"]
                .sum()
                .rename(columns={
                    "Value_USD_Mn": "Prior_Mn"
                })
            )

            # Preserve selected commodities even if a prior observation
            # is unavailable for one of them.
            comparison_summary = pd.DataFrame({
                "Commodity": comparison_selection
            })

            comparison_summary = comparison_summary.merge(
                current_summary,
                on="Commodity",
                how="left"
            )

            comparison_summary = comparison_summary.merge(
                prior_summary,
                on="Commodity",
                how="left"
            )

            comparison_summary["Current_Mn"] = (
                comparison_summary["Current_Mn"].fillna(0)
            )

            comparison_summary["Current value (US$ B)"] = (
                comparison_summary["Current_Mn"] / 1000
            )

            comparison_summary["Comparable prior value (US$ B)"] = (
                comparison_summary["Prior_Mn"] / 1000
            )

            # Calculate growth only where the previous-period
            # denominator is positive.
            comparison_summary["YoY change (%)"] = np.nan

            valid_growth = comparison_summary["Prior_Mn"] > 0

            comparison_summary.loc[
                valid_growth,
                "YoY change (%)"
            ] = (
                comparison_summary.loc[
                    valid_growth, "Current_Mn"
                ]
                / comparison_summary.loc[
                    valid_growth, "Prior_Mn"
                ] - 1
            ) * 100

            # Calculate portfolio contribution.
            total_comparison_value = (
                comparison_summary["Current_Mn"].sum()
            )

            comparison_summary["Contribution (%)"] = np.where(
                total_comparison_value > 0,
                comparison_summary["Current_Mn"]
                / total_comparison_value * 100,
                np.nan
            )

            # ----------------------------------------------------
            # Comparison KPI cards
            # ----------------------------------------------------


            # ----------------------------------------------------
            # COMMIT 06: FOUR-CARD COMPARISON KPI STRIP
            # ----------------------------------------------------

            k1, k2, k3, k4 = st.columns(4, gap="medium")

            largest = comparison_summary.loc[
                comparison_summary["Current_Mn"].idxmax()
            ]

            valid_growth_rows = comparison_summary.dropna(
                subset=["YoY change (%)"]
            )

            with k1:
                kpi_card(
                    "COMMODITIES COMPARED",
                    str(len(comparison_selection)),
                    "Selected HS commodity groups",
                    TEAL
                )

            with k2:
                kpi_card(
                    "COMBINED RECORDED VALUE",
                    fmt_money_mn(total_comparison_value),
                    "Across all selected commodity groups",
                    "#365B78"
                )

            with k3:
                kpi_card(
                    "LARGEST RECORDED VALUE",
                    largest["Commodity"],
                    fmt_money_bn(
                        largest["Current value (US$ B)"]
                    ),
                    "#E0B15A"
                )

            with k4:
                if not valid_growth_rows.empty:
                    fastest = valid_growth_rows.loc[
                        valid_growth_rows["YoY change (%)"].idxmax()
                    ]

                    kpi_card(
                        "FASTEST YoY GROWTH",
                        fastest["Commodity"],
                        fmt_pct(fastest["YoY change (%)"]),
                        GREEN
                    )
                else:
                    kpi_card(
                        "FASTEST YoY GROWTH",
                        "Unavailable",
                        "No positive comparable prior-year baseline",
                        RED
                    )

            # ----------------------------------------------------
            # Current versus previous period chart
            # ----------------------------------------------------

            chart_left, chart_right = st.columns(2, gap="large")

            with chart_left:

                st.markdown("**Current vs previous-period value**")

                comparison_long = comparison_summary.melt(
                    id_vars=["Commodity"],
                    value_vars=[
                        "Current value (US$ B)",
                        "Comparable prior value (US$ B)"
                    ],
                    var_name="Period",
                    value_name="Value_USD_Bn"
                ).dropna(subset=["Value_USD_Bn"])

                fig = px.bar(
                    comparison_long,
                    x="Commodity",
                    y="Value_USD_Bn",
                    color="Period",
                    barmode="group",
                    color_discrete_sequence=[
                        TEAL,
                        "#AAB7C4"
                    ],
                    labels={
                        "Commodity": "Commodity group",
                        "Value_USD_Bn": "Value (US$ billion)"
                    }
                )

                fig.update_layout(
                    xaxis_title="Commodity group",
                    yaxis_title="Value (US$ billion)",
                    legend_title=""
                )

                fig.update_traces(
                    hovertemplate=(
                        "%{x}<br>"
                        "%{fullData.name}: US$%{y:,.3f}B"
                        "<extra></extra>"
                    )
                )

                render_chart(
                    fig,
                    "comparison_current_prior",
                    400,
                    legend=True
                )

            # ----------------------------------------------------
            # Monthly trend comparison
            # ----------------------------------------------------

            with chart_right:

                st.markdown("**Monthly commodity movement**")

                monthly_comparison = (
                    comparison_current
                    .groupby(
                        ["MonthNum", "Month", "Commodity"],
                        as_index=False
                    )["Value_USD_Bn"]
                    .sum()
                    .sort_values("MonthNum")
                )

                if not monthly_comparison.empty:

                    fig = px.line(
                        monthly_comparison,
                        x="Month",
                        y="Value_USD_Bn",
                        color="Commodity",
                        markers=True,
                        category_orders={
                            "Month": month_labels
                        },
                        color_discrete_sequence=PALETTE,
                        labels={
                            "Month": "Month",
                            "Value_USD_Bn": "Value (US$ billion)"
                        }
                    )

                    fig.update_layout(
                        hovermode="x unified",
                        xaxis_title="Month",
                        yaxis_title="Value (US$ billion)",
                        legend_title="Commodity"
                    )

                    render_chart(
                        fig,
                        "comparison_monthly_trend",
                        400,
                        legend=True
                    )

            # ----------------------------------------------------
            # Detailed comparison table
            # ----------------------------------------------------

            st.write("")

            section(
                "COMPARISON SUMMARY",
                "Inspect the selected commodity groups",
                "Values use the same months in the current and previous reporting years."
            )

            display_comparison = comparison_summary[
                [
                    "Commodity",
                    "Current value (US$ B)",
                    "Comparable prior value (US$ B)",
                    "YoY change (%)",
                    "Contribution (%)"
                ]
            ].copy()


            # ====================================================
            # COMMIT 07: CUSTOM COMMODITY SORTING
            # ====================================================

            st.markdown("**Rank comparison results**")

            sort_col, order_col = st.columns([2, 1])

            with sort_col:
                sort_option = st.selectbox(
                    "Rank commodities by",
                    options=[
                        "Recorded value",
                        "YoY growth",
                        "Portfolio contribution"
                    ],
                    key="commodity_comparison_sort"
                )

            sort_mapping = {
                "Recorded value": "Current value (US$ B)",
                "YoY growth": "YoY change (%)",
                "Portfolio contribution": "Contribution (%)"
            }

            with order_col:
                descending = st.checkbox(
                    "Highest first",
                    value=True,
                    key="commodity_comparison_descending"
                )

            display_comparison = display_comparison.sort_values(
                by=sort_mapping[sort_option],
                ascending=not descending,
                na_position="last",
                kind="stable"
            ).reset_index(drop=True)

            # Add ranking numbers.
            display_comparison.insert(
                0,
                "Rank",
                range(1, len(display_comparison) + 1)
            )


            st.dataframe(
                display_comparison,
                use_container_width=True,
                hide_index=True,
                column_config={
                    "Current value (US$ B)":
                        st.column_config.NumberColumn(
                            format="$%.3fB"
                        ),
                    "Comparable prior value (US$ B)":
                        st.column_config.NumberColumn(
                            format="$%.3fB"
                        ),
                    "YoY change (%)":
                        st.column_config.NumberColumn(
                            format="%+.1f%%"
                        ),
                    "Contribution (%)":
                        st.column_config.NumberColumn(
                            format="%.1f%%"
                        )
                }
            )

            st.download_button(
                "Download commodity comparison as CSV",
                data=display_comparison.to_csv(
                    index=False
                ).encode("utf-8-sig"),
                file_name=(
                    f"petrotrade_comparison_{selected_year}.csv"
                ),
                mime="text/csv",
                key="download_commodity_comparison"
            )

    with st.expander("Commodity categories explained"):
        explanations = []
        for code, info in COMMODITY_INFO.items():
            if info["commodity"] in selected_commodities:
                explanations.append({"HS chapter": code, "Commodity group": info["commodity"], "Analytical category": info["category"], "Scope note": info["description"]})
        st.dataframe(pd.DataFrame(explanations), use_container_width=True, hide_index=True)

    # =============================================================================
    # PAGE 3: COMMODITY DEEP DIVE
    # =============================================================================


@st.fragment
def render_commodity_deep_dive_fragment():
    section(
        "COMMODITY DEEP DIVE",
        "Understand one commodity from every angle",
        "Select an HS chapter to inspect its value, comparable-period movement, monthly profile and named partner-market structure."
    )
    st.markdown(
        "<div class='info-panel'><b>How to use this profile:</b> choose one commodity chapter, then optionally narrow the view to a trade flow or partner market. The annual chart uses the same selected months in each reporting year. Partner shares are calculated only across positive-value named markets.</div>",
        unsafe_allow_html=True,
    )

    # Commodity-specific controls. The global filters still define the available
    # chapters and selected reporting months; these controls refine this page.
    deep_control_cols = st.columns([1.35, 1.0, 1.25], gap="medium")
    with deep_control_cols[0]:
        deep_default_commodity = leader["Commodity"] if leader is not None and leader["Commodity"] in selected_commodities else selected_commodities[0]
        if st.session_state.get("commodity_deep_dive_selected") not in selected_commodities:
            st.session_state["commodity_deep_dive_selected"] = deep_default_commodity
        deep_commodity = st.selectbox(
            "Commodity to inspect",
            selected_commodities,
            index=selected_commodities.index(deep_default_commodity),
            key="commodity_deep_dive_selected",
            format_func=lambda name: f"HS {hs_code_by_commodity[name]} · {name}" if name in hs_code_by_commodity else name,
            help="Choose one of the HS chapters enabled in the live analysis controls.",
        )
    with deep_control_cols[1]:
        deep_flow_options = flow_refinement_options("commodity_deep_dive_flow")
        deep_flow = st.selectbox(
            "Additional flow filter",
            deep_flow_options,
            index=0,
            key="commodity_deep_dive_flow",
            disabled=len(deep_flow_options) == 1,
            help="Use the global flow scope or narrow it to one currently included flow.",
        )

    deep_all_commodity = global_scope[
        (global_scope["Commodity"] == deep_commodity)
        & (global_scope["MonthNum"].isin(months_present))
    ].copy()
    if selected_market != "All partner markets":
        deep_all_commodity = deep_all_commodity[deep_all_commodity["DisplayCountry"].eq(selected_market)].copy()
    if deep_flow != "Use global flow":
        deep_all_commodity = deep_all_commodity[deep_all_commodity["Trade Flow"] == deep_flow].copy()

    deep_current_all = deep_all_commodity[deep_all_commodity["Year"] == selected_year].copy()
    deep_partner_totals_all = (
        named_rows(deep_current_all)
        .groupby("DisplayCountry", as_index=False)["Value_USD_Mn"]
        .sum()
        .sort_values("Value_USD_Mn", ascending=False)
    )
    deep_partner_options = ["All partner markets"] + deep_partner_totals_all.loc[
        deep_partner_totals_all["Value_USD_Mn"] > 0, "DisplayCountry"
    ].astype(str).tolist()
    if selected_market != "All partner markets":
        deep_partner_options = [selected_market]
        deep_default_partner = selected_market
    else:
        deep_default_partner = "All partner markets"
    if st.session_state.get("commodity_deep_dive_partner") not in deep_partner_options:
        st.session_state["commodity_deep_dive_partner"] = deep_default_partner
    with deep_control_cols[2]:
        deep_partner = st.selectbox(
            "Partner market for this profile",
            deep_partner_options,
            index=deep_partner_options.index(deep_default_partner),
            key="commodity_deep_dive_partner",
            help="This page-level control can inspect one market or the full partner distribution for this commodity.",
        )

    deep_current = deep_current_all.copy()
    deep_prior = deep_all_commodity[deep_all_commodity["Year"] == prior_year].copy()
    if deep_partner != "All partner markets":
        deep_current = deep_current[deep_current["DisplayCountry"] == deep_partner].copy()
        deep_prior = deep_prior[deep_prior["DisplayCountry"] == deep_partner].copy()

    if deep_current.empty:
        empty_state(
            "Commodity data unavailable",
            "There are no recorded observations for this commodity under the selected reporting period and trade flow.",
            "Try another HS chapter, use the global flow scope, or widen the reporting period."
        )
    else:
        deep_value_mn = float(deep_current["Value_USD_Mn"].sum())
        deep_prior_mn = float(deep_prior["Value_USD_Mn"].sum())
        deep_yoy = (deep_value_mn / deep_prior_mn - 1) * 100 if deep_prior_mn > 0 else np.nan
        # Keep the full commodity partner distribution available for context,
        # even when the user drills into one market for the monthly profile.
        deep_current_named_all = named_rows(deep_current_all)
        deep_prior_all = deep_all_commodity[deep_all_commodity["Year"] == prior_year].copy()
        deep_prior_named_all = named_rows(deep_prior_all)
        deep_partner_summary = (
            deep_current_named_all.groupby("DisplayCountry", as_index=False)["Value_USD_Mn"]
            .sum()
            .rename(columns={"Value_USD_Mn": "Current_Mn"})
        )
        deep_partner_prior = (
            deep_prior_named_all.groupby("DisplayCountry", as_index=False)["Value_USD_Mn"]
            .sum()
            .rename(columns={"Value_USD_Mn": "Prior_Mn"})
        )
        deep_partner_summary = deep_partner_summary.merge(deep_partner_prior, on="DisplayCountry", how="left")
        deep_partner_summary["Prior_Mn"] = deep_partner_summary["Prior_Mn"].fillna(0.0)
        deep_named_total = float(deep_partner_summary["Current_Mn"].clip(lower=0).sum())
        if deep_named_total > 0:
            deep_partner_summary["Share (%)"] = deep_partner_summary["Current_Mn"].clip(lower=0) / deep_named_total * 100
        else:
            deep_partner_summary["Share (%)"] = np.nan
        deep_partner_summary["YoY change (%)"] = np.where(
            deep_partner_summary["Prior_Mn"] > 0,
            (deep_partner_summary["Current_Mn"] / deep_partner_summary["Prior_Mn"] - 1) * 100,
            np.nan,
        )
        deep_partner_summary = deep_partner_summary.sort_values("Current_Mn", ascending=False)
        deep_active_markets = int((deep_partner_summary["Current_Mn"] > 0).sum())
        deep_top_partner = deep_partner_summary.loc[deep_partner_summary["Current_Mn"] > 0].iloc[0] if (deep_partner_summary["Current_Mn"] > 0).any() else None
        deep_top_partner_share = float(deep_top_partner["Share (%)"]) if deep_top_partner is not None and pd.notna(deep_top_partner["Share (%)"]) else np.nan

        # Share within the currently selected commodity portfolio (same period,
        # selected chapters, local flow and page-level partner scope).
        deep_portfolio = global_scope[
            global_scope["Commodity"].isin(selected_commodities)
            & global_scope["Commodity Category"].isin(selected_categories)
            & (global_scope["Year"] == selected_year)
            & global_scope["MonthNum"].isin(months_present)
        ].copy()
        if deep_flow != "Use global flow":
            deep_portfolio = deep_portfolio[deep_portfolio["Trade Flow"] == deep_flow].copy()
        if deep_partner != "All partner markets":
            deep_portfolio = deep_portfolio[deep_portfolio["DisplayCountry"] == deep_partner].copy()
        deep_portfolio_total = float(deep_portfolio["Value_USD_Mn"].sum())
        deep_portfolio_share = deep_value_mn / deep_portfolio_total * 100 if deep_portfolio_total > 0 else np.nan

        commodity_meta = COMMODITY_INFO.get(int(deep_current["HS Code"].iloc[0]), {})
        deep_hs_code = int(deep_current["HS Code"].iloc[0])
        deep_category = str(deep_current["Commodity Category"].iloc[0])
        deep_description = commodity_meta.get("description", str(deep_current["HS Description"].iloc[0]))
        st.markdown(
            f"<div class='callout'><b>HS {deep_hs_code} · {safe(deep_commodity)}</b> &nbsp;|&nbsp; {safe(deep_category)}<br>{safe(deep_description)}</div>",
            unsafe_allow_html=True,
        )
        if deep_partner != "All partner markets":
            st.caption(
                f"Focused profile: {deep_partner}. The monthly and historical trend charts use this market; partner mix, rankings and concentration context continue to show the full named-market distribution for {deep_commodity}."
            )

        metric_cols = st.columns(4, gap="medium")
        with metric_cols[0]:
            kpi_card("RECORDED VALUE", fmt_money_bn(deep_value_mn / 1000), period_label, TEAL)
        with metric_cols[1]:
            kpi_card("YEAR-ON-YEAR CHANGE", fmt_pct(deep_yoy), f"Vs. same months in {prior_year}", GREEN if pd.notna(deep_yoy) and deep_yoy >= 0 else RED)
        with metric_cols[2]:
            kpi_card("NAMED PARTNER MARKETS", f"{deep_active_markets:,}", "Positive-value named markets in selected period", "#365B78")
        with metric_cols[3]:
            kpi_card("PORTFOLIO CONTRIBUTION", f"{deep_portfolio_share:.1f}%" if pd.notna(deep_portfolio_share) else "—", "Share of the currently selected commodity portfolio", "#E0B15A")

        # Computed observations: descriptive only, not causal explanations.
        signal_cols = st.columns(3, gap="medium")
        with signal_cols[0]:
            if deep_top_partner is not None:
                signal_text = f"{deep_top_partner['DisplayCountry']} is the largest named market at {fmt_money_mn(deep_top_partner['Current_Mn'])}, representing {deep_top_partner_share:.1f}% of named-market value." if pd.notna(deep_top_partner_share) else f"{deep_top_partner['DisplayCountry']} is the largest named market by recorded value."
            else:
                signal_text = "No positive named-market values are available for this selection."
            insight_card("01", "LEADING PARTNER", signal_text)
        with signal_cols[1]:
            deep_monthly = deep_current.groupby(["MonthNum", "Month"], as_index=False)["Value_USD_Mn"].sum().sort_values("MonthNum")
            if not deep_monthly.empty:
                peak_month = deep_monthly.loc[deep_monthly["Value_USD_Mn"].idxmax()]
                insight_card("02", "STRONGEST SELECTED MONTH", f"{peak_month['Month']} has the highest recorded value in the selected months ({fmt_money_mn(peak_month['Value_USD_Mn'])}).")
            else:
                insight_card("02", "MONTHLY PROFILE", "Monthly observations are unavailable for this selection.")
        with signal_cols[2]:
            if pd.notna(deep_yoy):
                movement_label = "increased" if deep_yoy > 0 else "decreased" if deep_yoy < 0 else "was unchanged"
                insight_card("03", "COMPARABLE-PERIOD MOVEMENT", f"Recorded value {movement_label} by {abs(deep_yoy):.1f}% against the same selected months in {prior_year}.")
            else:
                insight_card("03", "COMPARABLE-PERIOD MOVEMENT", f"A percentage comparison is unavailable because {prior_year} has no positive baseline for this selection.")

        st.write("")
        section(
            "MONTHLY PERFORMANCE",
            "How did the commodity move month by month?",
            f"The chart compares {selected_year} with the same selected months in {prior_year}. Change the global month selection to focus on a different period."
        )
        monthly_current = deep_current.groupby(["MonthNum", "Month"], as_index=False)["Value_USD_Bn"].sum()
        monthly_current["Period"] = str(selected_year)
        monthly_frames = [monthly_current]
        if not deep_prior.empty:
            monthly_prior = deep_prior.groupby(["MonthNum", "Month"], as_index=False)["Value_USD_Bn"].sum()
            monthly_prior["Period"] = str(prior_year) + " · comparable"
            monthly_frames.insert(0, monthly_prior)
        monthly_compare = pd.concat(monthly_frames, ignore_index=True)
        monthly_compare["Month"] = pd.Categorical(monthly_compare["Month"], categories=month_labels, ordered=True)
        left, right = st.columns([1.25, 1], gap="large")
        with left:
            if selected_trend_style == "Area":
                fig = px.area(monthly_compare, x="Month", y="Value_USD_Bn", color="Period", markers=True,
                              category_orders={"Month": month_labels}, color_discrete_sequence=["#71849B", TEAL],
                              labels={"Value_USD_Bn": "Value (US$ billion)", "Month": "Month"})
            elif selected_trend_style == "Grouped bars":
                fig = px.bar(monthly_compare, x="Month", y="Value_USD_Bn", color="Period", barmode="group",
                             category_orders={"Month": month_labels}, color_discrete_sequence=["#71849B", TEAL],
                             labels={"Value_USD_Bn": "Value (US$ billion)", "Month": "Month"})
            else:
                fig = px.line(monthly_compare, x="Month", y="Value_USD_Bn", color="Period", markers=True,
                              category_orders={"Month": month_labels}, color_discrete_sequence=["#71849B", TEAL],
                              labels={"Value_USD_Bn": "Value (US$ billion)", "Month": "Month"})
                fig.update_traces(line_width=3, marker_size=7)
            fig.update_layout(hovermode="x unified", legend_title_text="", xaxis_title="Month", yaxis_title="Value (US$ billion)")
            render_chart(fig, "deep_dive_monthly_trend", 390)
        with right:
            if not deep_partner_summary.empty and deep_partner_summary["Current_Mn"].clip(lower=0).sum() > 0:
                pie_data = deep_partner_summary.head(5).copy()
                other_val = max(0.0, deep_named_total - float(pie_data["Current_Mn"].clip(lower=0).sum()))
                pie_data = pie_data[["DisplayCountry", "Current_Mn"]].rename(columns={"DisplayCountry": "Market", "Current_Mn": "Value_USD_Bn"})
                pie_data["Value_USD_Bn"] = pie_data["Value_USD_Bn"] / 1000
                if other_val > 0:
                    pie_data = pd.concat([pie_data, pd.DataFrame([{"Market": "Other named markets", "Value_USD_Bn": other_val / 1000}])], ignore_index=True)
                fig = px.pie(pie_data, names="Market", values="Value_USD_Bn", hole=.66,
                             color_discrete_sequence=PALETTE,
                             labels={"Value_USD_Bn": "Value (US$ billion)"})
                fig.update_traces(textposition="inside", textinfo="percent", hovertemplate="%{label}<br>US$%{value:.3f}B<br>%{percent}<extra></extra>")
                fig.add_annotation(text=f"US${deep_named_total/1000:.2f}B<br><sup>named markets</sup>", x=.5, y=.5, showarrow=False,
                                   font=dict(size=15, color=NAVY))
                fig.update_layout(showlegend=True, legend_title_text="Partner market")
                render_chart(fig, "deep_dive_partner_mix", 390)
            else:
                st.info("Partner composition is unavailable because this selection has no positive named-market values.")

        st.write("")
        section(
            "HISTORICAL CONTEXT",
            "How does this commodity compare across reporting years?",
            f"Each year uses the same selected month set ({', '.join(month_labels)}). Values are not annualized; years with incomplete source coverage should be interpreted with their observed month counts."
        )
        historical = global_scope[
            (global_scope["Commodity"] == deep_commodity)
            & (global_scope["MonthNum"].isin(months_present))
        ].copy()
        if selected_market != "All partner markets":
            historical = historical[historical["DisplayCountry"].eq(selected_market)].copy()
        if deep_flow != "Use global flow":
            historical = historical[historical["Trade Flow"] == deep_flow].copy()
        if deep_partner != "All partner markets":
            historical = historical[historical["DisplayCountry"] == deep_partner].copy()
        annual_history = historical.groupby("Year", as_index=False).agg(
            Value_USD_Bn=("Value_USD_Bn", "sum"),
            Months_available=("MonthNum", "nunique"),
        ).sort_values("Year")
        if not annual_history.empty:
            annual_history["Period"] = annual_history.apply(
                lambda row: f"{int(row['Year'])}" + (" · selected" if int(row["Year"]) == selected_year else ""), axis=1
            )
            annual_history["Coverage"] = annual_history["Months_available"].astype(int).astype(str) + " months"
            fig = px.bar(
                annual_history, x="Year", y="Value_USD_Bn", color="Year",
                color_continuous_scale=["#E7C5B8", TEAL, NAVY],
                hover_data={"Months_available": True, "Coverage": True, "Value_USD_Bn": ":.3f"},
                labels={"Value_USD_Bn": "Recorded value (US$ billion)", "Year": "Reporting year", "Months_available": "Months present"},
            )
            fig.update_layout(coloraxis_showscale=False, xaxis_title="Reporting year", yaxis_title="Value (US$ billion)")
            render_chart(fig, "deep_dive_annual_history", 360, legend=False)
        else:
            st.info("Historical records are not available for this commodity and selection.")

        st.write("")
        section(
            "PARTNER MARKET PERFORMANCE",
            "Which markets lead, and which are gaining value?",
            "The ranking uses current-period recorded value. Growth is shown only where the comparable prior-period partner value is positive."
        )
        partner_chart_left, partner_chart_right = st.columns([1.1, 1], gap="large")
        partner_plot = deep_partner_summary[deep_partner_summary["Current_Mn"] > 0].head(top_partner_count).copy()
        with partner_chart_left:
            if not partner_plot.empty:
                partner_plot = partner_plot.sort_values("Current_Mn", ascending=True)
                partner_plot["Current_USD_Bn"] = partner_plot["Current_Mn"] / 1000
                fig = px.bar(
                    partner_plot, x="Current_USD_Bn", y="DisplayCountry", orientation="h",
                    color="Current_USD_Bn", color_continuous_scale=["#E7C5B8", TEAL, NAVY],
                    labels={"Current_USD_Bn": "Recorded value (US$ billion)", "DisplayCountry": "Named partner market"},
                )
                fig.update_layout(coloraxis_showscale=False, xaxis_title="Value (US$ billion)", yaxis_title="")
                fig.update_traces(hovertemplate="%{y}<br>US$%{x:.3f}B<extra></extra>")
                render_chart(fig, "deep_dive_partner_ranking", 390, legend=False)
            else:
                st.info("No positive named partner values are available for the selected scope.")
        with partner_chart_right:
            deep_growth = deep_partner_summary[
                (deep_partner_summary["Current_Mn"] > 0) & (deep_partner_summary["Prior_Mn"] > 0)
            ].nlargest(top_partner_count, "Current_Mn").copy()
            if not deep_growth.empty:
                deep_growth["Current_USD_Bn"] = deep_growth["Current_Mn"] / 1000
                deep_growth["YoY change (%)"] = deep_growth["YoY change (%)"].astype(float)
                fig = px.scatter(
                    deep_growth, x="Current_USD_Bn", y="YoY change (%)", size="Current_USD_Bn",
                    color="YoY change (%)", hover_name="DisplayCountry", size_max=34,
                    color_continuous_scale=[RED, "#24354B", GREEN],
                    labels={"Current_USD_Bn": "Current value (US$ billion)", "YoY change (%)": "YoY change (%)"},
                )
                fig.add_hline(y=0, line_dash="dash", line_color=SLATE)
                fig.update_layout(coloraxis_colorbar_title="YoY %", xaxis_title="Current value (US$ billion)", yaxis_title="YoY change (%)")
                render_chart(fig, "deep_dive_partner_momentum", 390)
            else:
                st.info("Partner-level growth cannot be calculated for this selection because comparable positive prior-year values are unavailable.")

        st.write("")
        deep_table = deep_partner_summary.copy()

        deep_table["Current value (US$ B)"] = (
            deep_table["Current_Mn"] / 1000
        )

        deep_table["Comparable prior value (US$ B)"] = (
            deep_table["Prior_Mn"] / 1000
        )

        deep_table = deep_table.rename(columns={
            "DisplayCountry": "Partner market",
            "Share (%)": "Share of named-market value (%)",
        })

        # Remove accidental whitespace from all column names.
        deep_table.columns = deep_table.columns.astype(str).str.strip()

        required_columns = [
            "Partner market",
            "Current value (US$ B)",
            "Comparable prior value (US$ B)",
            "Share of named-market value (%)",
            "YoY change (%)",
        ]

        # Validate the ledger before displaying it.
        missing_columns = [
            col for col in required_columns
            if col not in deep_table.columns
        ]

        if missing_columns:
            st.error(
                f"Partner ledger is missing columns: {missing_columns}"
            )
        else:
            deep_table = (
                deep_table[required_columns]
                .sort_values(
                    "Current value (US$ B)",
                    ascending=False
                )
            )

            st.dataframe(
                deep_table,
                use_container_width=True,
                hide_index=True,
                height=compact_height(
                    len(deep_table),
                    max_height=420
                ),
                column_config={
                    "Current value (US$ B)": (
                        st.column_config.NumberColumn(format="$%.3fB")
                    ),
                    "Comparable prior value (US$ B)": (
                        st.column_config.NumberColumn(format="$%.3fB")
                    ),
                    "Share of named-market value (%)": (
                        st.column_config.NumberColumn(format="%.1f%%")
                    ),
                    "YoY change (%)": (
                        st.column_config.NumberColumn(format="%+.1f%%")
                    ),
                },
            )

            deep_export = deep_table.to_csv(index=False).encode("utf-8-sig")

            st.download_button(
                "Download commodity partner profile as CSV",
                data=deep_export,
                file_name=(
                    f"petrotrade_HS{deep_hs_code}_"
                    f"partner_profile_{selected_year}.csv"
                ),
                mime="text/csv",
                type="primary",
            )
    with st.expander("Commodity profile methodology and limitations", expanded=False):
        st.write(
            "The selected HS chapter is a broad product group. The profile aggregates the selected month's USD million values across the selected trade flow and partner scope. Year-on-year growth compares the same selected months in the previous year and is shown only when the previous-period value is positive. Partner shares and rankings exclude aggregate or unspecified country labels. The annual history chart uses the same selected months for each year and shows the count of months available. These outputs describe the supplied data; they do not identify causes or forecast future trade."
        )

    # =============================================================================
    # PAGE 4: MARKET OPPORTUNITY MATRIX
    # =============================================================================


@st.fragment
def render_market_opportunity_matrix_fragment():
    section(
        "MARKET OPPORTUNITY MATRIX",
        "Where should an analyst look first?",
        "Compare current recorded value with year-on-year change to screen commodity groups or partner markets for further investigation."
    )
    st.markdown(
        "<div class='info-panel'><b>How to read the matrix:</b> each point is a commodity group or a named partner. The horizontal position shows current-period recorded value; the vertical position shows change against the same months in the previous year. The vertical divider is the median value in this selection, and the horizontal divider is your chosen growth threshold. Quadrants are relative screening labels, not investment recommendations or forecasts.</div>",
        unsafe_allow_html=True,
    )

    lens_col, flow_col, growth_col = st.columns([1.15, 1.0, 1.2], gap="medium")
    with lens_col:
        matrix_lens = st.radio(
            "Analyze",
            ["Commodity groups", "Partner markets"],
            horizontal=True,
            key="opportunity_matrix_lens",
            help="Choose whether each point represents an HS commodity group or a named trading partner.",
        )
    matrix_flow_options = flow_refinement_options("opportunity_matrix_flow")
    with flow_col:
        matrix_flow = st.selectbox(
            "Additional flow filter",
            matrix_flow_options,
            index=0,
            key="opportunity_matrix_flow",
            disabled=len(matrix_flow_options) == 1,
            help="Use the global flow scope or narrow it to one currently included flow.",
        )
    with growth_col:
        growth_threshold = st.slider(
            "Growth threshold (%)",
            min_value=-50,
            max_value=200,
            value=0,
            step=5,
            key="opportunity_growth_threshold",
            help="The horizontal divider. Above-threshold means growth is at or above this selected percentage.",
        )

    coverage = "All named markets"
    if matrix_lens == "Partner markets":
        cov_col, label_col = st.columns([1.2, 1], gap="medium")
        with cov_col:
            coverage = st.selectbox(
                "Partner coverage",
                ["All named markets", f"Top {top_partner_count} by current value"],
                index=0,
                key="opportunity_partner_coverage",
                help="All named markets helps reveal smaller but fast-growing markets. Top N simplifies the display to the largest current values.",
            )
        with label_col:
            label_points = st.checkbox(
                "Label points on chart",
                value=False,
                key="opportunity_label_points",
                help="For partner markets, labels are limited to a small set to avoid chart clutter. Hover over any point for the full details.",
            )
    else:
        label_points = st.checkbox(
            "Label points on chart",
            value=True,
            key="opportunity_label_points_commodities",
            help="Commodity labels are short enough to show directly on the chart.",
        )

    matrix_current = current.copy()
    matrix_prior = prior.copy()
    if matrix_flow != "Use global flow":
        matrix_current = matrix_current[matrix_current["Trade Flow"] == matrix_flow].copy()
        matrix_prior = matrix_prior[matrix_prior["Trade Flow"] == matrix_flow].copy()

    if matrix_lens == "Commodity groups":
        cur_entities = (
            matrix_current.groupby(["Commodity", "Commodity Category"], as_index=False)["Value_USD_Mn"]
            .sum()
            .rename(columns={"Commodity": "Entity", "Value_USD_Mn": "Current_Mn"})
        )
        prior_entities = (
            matrix_prior.groupby(["Commodity"], as_index=False)["Value_USD_Mn"]
            .sum()
            .rename(columns={"Commodity": "Entity", "Value_USD_Mn": "Prior_Mn"})
        )
        entity_type_label = "commodity groups"
    else:
        cur_named = named_rows(matrix_current)
        prior_named = named_rows(matrix_prior)
        cur_entities = (
            cur_named.groupby("DisplayCountry", as_index=False)["Value_USD_Mn"]
            .sum()
            .rename(columns={"DisplayCountry": "Entity", "Value_USD_Mn": "Current_Mn"})
        )
        prior_entities = (
            prior_named.groupby("DisplayCountry", as_index=False)["Value_USD_Mn"]
            .sum()
            .rename(columns={"DisplayCountry": "Entity", "Value_USD_Mn": "Prior_Mn"})
        )
        entity_type_label = "named partner markets"

    matrix_df = cur_entities.merge(prior_entities, on="Entity", how="left")
    if "Prior_Mn" not in matrix_df.columns:
        matrix_df["Prior_Mn"] = np.nan
    matrix_df["Prior_Mn"] = pd.to_numeric(matrix_df["Prior_Mn"], errors="coerce")
    matrix_df["Current_Mn"] = pd.to_numeric(matrix_df["Current_Mn"], errors="coerce").fillna(0)
    matrix_df["Current_USD_Bn"] = matrix_df["Current_Mn"] / 1000
    matrix_df["Prior_USD_Bn"] = matrix_df["Prior_Mn"] / 1000
    matrix_df["YoY change (%)"] = np.where(
        matrix_df["Prior_Mn"] > 0,
        (matrix_df["Current_Mn"] / matrix_df["Prior_Mn"] - 1) * 100,
        np.nan,
    )

    # Optional top-N view is applied after the partner aggregates are created.
    if matrix_lens == "Partner markets" and coverage.startswith("Top "):
        matrix_limit = int(re.search(r"Top (\d+)", coverage).group(1))
        matrix_df = matrix_df.nlargest(matrix_limit, "Current_Mn").copy()

    # Growth is not meaningful when the comparable prior-period denominator is zero or missing.
    assessed = matrix_df[matrix_df["Prior_Mn"].gt(0) & matrix_df["YoY change (%)"].notna()].copy()
    unassessed_count = int(len(matrix_df) - len(assessed))

    if assessed.empty:
        st.warning(
            f"There is no positive comparable prior-year baseline for these {entity_type_label} in {selected_year}. "
            "Choose a year with prior-year data or broaden the current filters to build the opportunity matrix."
        )
        current_rank = matrix_df.sort_values("Current_Mn", ascending=False).head(15).copy()
        if not current_rank.empty:
            current_rank["Recorded value (US$ B)"] = current_rank["Current_USD_Bn"]
            st.dataframe(
                current_rank[["Entity", "Recorded value (US$ B)"]],
                use_container_width=True,
                hide_index=True,
                column_config={"Recorded value (US$ B)": st.column_config.NumberColumn(format="$%.3fB")},
            )
    else:
        value_threshold = float(assessed["Current_USD_Bn"].median())
        assessed["Value segment"] = np.where(
            assessed["Current_USD_Bn"] >= value_threshold,
            "Higher value",
            "Lower value",
        )
        assessed["Growth segment"] = np.where(
            assessed["YoY change (%)"] >= growth_threshold,
            "Above threshold",
            "Below threshold",
        )
        assessed["Quadrant"] = assessed.apply(
            lambda row: f"{row['Value segment']} · {row['Growth segment']}", axis=1
        )
        quadrant_colors = {
            "Higher value · Above threshold": "#23745B",
            "Higher value · Below threshold": "#365B78",
            "Lower value · Above threshold": "#E46F4A",
            "Lower value · Below threshold": "#83919B",
        }

        priority_entities = assessed[
            (assessed["Current_USD_Bn"] >= value_threshold)
            & (assessed["YoY change (%)"] >= growth_threshold)
        ].copy()
        value_leader = assessed.loc[assessed["Current_USD_Bn"].idxmax()]
        growth_leader = assessed.loc[assessed["YoY change (%)"].idxmax()]

        k1, k2, k3, k4 = st.columns(4, gap="medium")
        with k1:
            kpi_card("ENTITIES ASSESSED", f"{len(assessed):,}", f"Comparable {selected_year} vs {prior_year}", TEAL)
        with k2:
            kpi_card("HIGHER VALUE + ABOVE THRESHOLD", f"{len(priority_entities):,}", f"Growth ≥ {growth_threshold:.0f}% and value ≥ median", GREEN)
        with k3:
            kpi_card("VALUE LEADER", str(value_leader["Entity"]), fmt_money_mn(value_leader["Current_Mn"]), "#365B78")
        with k4:
            kpi_card("FASTEST COMPARABLE GROWTH", fmt_pct(growth_leader["YoY change (%)"]), str(growth_leader["Entity"]), "#E0B15A")

        st.write("")
        chart_left, chart_right = st.columns([1.55, 1], gap="large")
        with chart_left:
            section(
                "OPPORTUNITY SCATTER",
                "Value versus year-on-year change",
                f"Vertical line = median value ({fmt_money_bn(value_threshold)}); horizontal line = selected growth threshold ({growth_threshold:.0f}%). Bubble size reflects current-period recorded value."
            )
            plot_df = assessed.copy()
            # Keep this column present for Plotly's hover schema even when labels are off.
            plot_df["Plot label"] = ""
            # To keep the partner view readable, label only the 12 largest entities if requested.
            if label_points and matrix_lens == "Partner markets":
                label_entities = set(plot_df.nlargest(12, "Current_Mn")["Entity"].tolist())
                plot_df["Plot label"] = plot_df["Entity"].where(plot_df["Entity"].isin(label_entities), "")
                text_arg = "Plot label"
            elif label_points:
                plot_df["Plot label"] = plot_df["Entity"]
                text_arg = "Plot label"
            else:
                text_arg = None

            fig = px.scatter(
                plot_df,
                x="Current_USD_Bn",
                y="YoY change (%)",
                size="Current_USD_Bn",
                color="Quadrant",
                text=text_arg,
                hover_name="Entity",
                hover_data={
                    "Current_USD_Bn": ":.3f",
                    "Prior_USD_Bn": ":.3f",
                    "YoY change (%)": ":+.1f",
                    "Quadrant": True,
                    "Current_Mn": False,
                    "Prior_Mn": False,
                    "Value segment": False,
                    "Growth segment": False,
                    "Plot label": False,
                },
                size_max=32 if matrix_lens == "Partner markets" else 48,
                color_discrete_map=quadrant_colors,
                labels={
                    "Current_USD_Bn": "Current value (US$ billion)",
                    "YoY change (%)": "YoY change (%)",
                    "Quadrant": "Relative segment",
                    "Prior_USD_Bn": "Comparable prior value (US$ billion)",
                },
            )
            fig.add_vline(x=value_threshold, line_dash="dash", line_color="#68727D", line_width=1.5)
            fig.add_hline(y=growth_threshold, line_dash="dash", line_color="#68727D", line_width=1.5)
            fig.update_traces(marker=dict(opacity=0.83, line=dict(width=1, color="#FFFEFC")))
            if text_arg:
                fig.update_traces(textposition="top center", textfont=dict(size=10, color=NAVY))
            fig.update_layout(
                xaxis_title="Current-period value (US$ billion)",
                yaxis_title="Year-on-year change (%)",
                legend_title_text="Relative segment",
                hovermode="closest",
            )
            fig.update_yaxes(ticksuffix="%", zeroline=True, zerolinecolor="#BFC8CE")
            render_chart(fig, "market_opportunity_matrix_scatter", 500)

            # ========================================================
            # COMMIT 08: EXPORT THE CURRENT OPPORTUNITY MATRIX AS PNG
            # ========================================================
            # Keep the export control beside the chart. Prepare the image
            # only when requested, then retain it in session state so the
            # download button remains available after Streamlit reruns.
            with st.expander("Export opportunity chart", expanded=False):
                st.caption(
                    "Prepare a high-resolution PNG of the chart using the "
                    "current lens, reporting period, growth threshold and filters."
                )
                opportunity_figure_json = fig.to_json()
                opportunity_signature = hashlib.sha256(
                    opportunity_figure_json.encode("utf-8")
                ).hexdigest()
                png_state_key = "opportunity_matrix_png_bytes"
                signature_state_key = "opportunity_matrix_png_signature"

                # Invalidate a previously prepared image when chart inputs change.
                if st.session_state.get(signature_state_key) != opportunity_signature:
                    st.session_state.pop(png_state_key, None)
                    st.session_state[signature_state_key] = opportunity_signature

                prepare_png = st.button(
                    "Prepare high-resolution PNG",
                    key="prepare_opportunity_matrix_png",
                    type="primary",
                    help="Render the current opportunity matrix as a PNG image.",
                )

                if prepare_png:
                    try:
                        with st.spinner("Preparing chart image…"):
                            prepared_png = export_chart_png(
                                opportunity_figure_json,
                                width=1800,
                                height=1125,
                                scale=2,
                            )
                        st.session_state[png_state_key] = prepared_png
                        st.success("Chart image is ready to download.")
                    except Exception as exc:
                        st.session_state.pop(png_state_key, None)
                        st.error(
                            "PNG export could not be prepared. Install Kaleido and "
                            "make sure Chrome or Chromium is available."
                        )
                        st.caption(f"Export detail: {exc}")

                if st.session_state.get(png_state_key) and st.session_state.get(signature_state_key) == opportunity_signature:
                    matrix_view_slug = (
                        "commodities"
                        if matrix_lens == "Commodity groups"
                        else "partner_markets"
                    )
                    matrix_flow_slug = re.sub(
                        r"[^a-z0-9]+",
                        "_",
                        matrix_flow.lower(),
                    ).strip("_")
                    st.download_button(
                        "Download opportunity matrix (PNG)",
                        data=st.session_state[png_state_key],
                        file_name=(
                            f"petrotrade_opportunity_matrix_{matrix_view_slug}_"
                            f"{selected_year}_{matrix_flow_slug}.png"
                        ),
                        mime="image/png",
                        key="download_opportunity_matrix_png",
                        help="Download the prepared high-resolution chart image.",
                    )

        with chart_right:
            section(
                "HOW TO INTERPRET",
                "Read the four quadrants",
                "Quadrants are calculated relative to the selected entities, months, commodities and flow."
            )
            insight_card("01", "HIGHER VALUE · ABOVE THRESHOLD", "Large recorded value with growth at or above the selected threshold. These entities are worth prioritising for deeper review.")
            st.write("")
            insight_card("02", "HIGHER VALUE · BELOW THRESHOLD", "Large recorded value but growth below the selected threshold. Established markets may warrant monitoring.")
            st.write("")
            insight_card("03", "LOWER VALUE · ABOVE THRESHOLD", "Smaller recorded value with growth at or above the threshold. These can be emerging signals, but check the baseline and value size.")
            st.write("")
            insight_card("04", "LOWER VALUE · BELOW THRESHOLD", "Smaller value and growth below the threshold. Review selectively in light of the project or business context.")

        st.write("")
        high_growth_count = int((assessed["YoY change (%)"] >= growth_threshold).sum())
        st.markdown(
            f"<div class='callout'><b>Selected-scope readout:</b> {len(priority_entities)} of {len(assessed)} assessed {entity_type_label} sit in the higher-value / above-threshold quadrant. {high_growth_count} entities are at or above the {growth_threshold:.0f}% growth threshold. These are screening signals only; they do not establish causes or predict future results.</div>",
            unsafe_allow_html=True,
        )
        if unassessed_count > 0:
            st.caption(
                f"{unassessed_count} additional entities were not plotted because the comparable prior-period value was zero or missing. Growth percentages are not defined for those records."
            )

        section(
            "OPPORTUNITY TABLE",
            "Inspect and export every point",
            "Sort by current value or growth to investigate the strongest signals."
        )
        display_matrix = assessed.copy()
        display_matrix = display_matrix.rename(columns={
            "Entity": "Commodity / market",
            "Current_USD_Bn": "Current value (US$ B)",
            "Prior_USD_Bn": "Comparable prior value (US$ B)",
        })
        display_matrix = display_matrix[[
            "Commodity / market", "Current value (US$ B)", "Comparable prior value (US$ B)",
            "YoY change (%)", "Quadrant"
        ]].sort_values(["Quadrant", "Current value (US$ B)"], ascending=[True, False])
        st.dataframe(
            display_matrix,
            use_container_width=True,
            hide_index=True,
            height=compact_height(len(display_matrix), max_height=520),
            column_config={
                "Current value (US$ B)": st.column_config.NumberColumn(format="$%.3fB"),
                "Comparable prior value (US$ B)": st.column_config.NumberColumn(format="$%.3fB"),
                "YoY change (%)": st.column_config.NumberColumn(format="%+.1f%%"),
            },
        )
        st.download_button(
            "Download opportunity matrix as CSV",
            data=display_matrix.to_csv(index=False).encode("utf-8-sig"),
            file_name=f"petrotrade_opportunity_matrix_{selected_year}.csv",
            mime="text/csv",
            type="primary",
        )

    # =============================================================================
    # PAGE 5: MARKET CONCENTRATION & RISK ANALYSIS
    # =============================================================================


@st.fragment
def render_concentration_risk_fragment():
    section(
        "MARKET CONCENTRATION & RISK",
        "How dependent is each commodity on a small set of markets?",
        "Measure how recorded values are distributed across named partner markets, compare concentration with the comparable period, and flag commodity groups for further review."
    )
    st.markdown(
        "<div class='info-panel'><b>What this analysis measures:</b> concentration of recorded value across named country labels. Top-3 and top-5 shares show how much value sits with the largest markets; HHI is the sum of squared market shares (shares expressed as percentages), on a 0–10,000 scale. These are screening indicators, not predictions or formal legal risk assessments.</div>",
        unsafe_allow_html=True,
    )
    with st.expander("Why the partner-market filter is ignored here", expanded=False):
        st.write(
            "Concentration must be measured across all named markets. This page ignores "
            "the single Partner market selection in the global controls; otherwise a "
            "one-country filter could make that country appear to represent 100% of the "
            "market. Your selected year, months, commodity families, HS chapters and global trade-flow scope still apply."
        )

    risk_flow_options = flow_refinement_options("risk_analysis_flow")
    risk_ctrl1, risk_ctrl2, risk_ctrl3 = st.columns([1.2, 1, 1], gap="medium")
    with risk_ctrl1:
        risk_flow = st.selectbox(
            "Additional flow filter",
            risk_flow_options,
            index=0,
            key="risk_analysis_flow",
            disabled=len(risk_flow_options) == 1,
            help="Use the global flow scope or narrow concentration analysis to one included flow.",
        )
    if risk_flow == "Use global flow":
        if selected_trade_flow != "All loaded flows":
            risk_flow_interpretation = selected_trade_flow
        elif set(scoped_available_flows) == {"Imports", "Exports"}:
            risk_flow_interpretation = "Combined flows"
        elif len(scoped_available_flows) == 1:
            risk_flow_interpretation = scoped_available_flows[0]
        elif "Direction not verified" in scoped_available_flows:
            risk_flow_interpretation = "Mixed / includes unverified direction"
        else:
            risk_flow_interpretation = "All loaded flows"
    else:
        risk_flow_interpretation = risk_flow
    with risk_ctrl2:
        top5_flag_threshold = st.slider(
            "Flag top-5 share at or above (%)",
            min_value=30,
            max_value=95,
            value=45,
            step=5,
            key="risk_top5_threshold",
            help="A user-defined screening threshold, not an official risk or regulatory cutoff.",
        )
    with risk_ctrl3:
        hhi_flag_threshold = st.slider(
            "Flag HHI at or above",
            min_value=500,
            max_value=8000,
            value=600,
            step=100,
            key="risk_hhi_threshold",
            help="A user-defined screening threshold on the 0–10,000 HHI scale.",
        )

    # Build the risk scope independently of the global partner-market filter.
    risk_scope = global_scope[
        global_scope["MonthNum"].isin(months_present)
    ].copy()
    risk_current = risk_scope[risk_scope["Year"] == selected_year].copy()
    risk_prior = risk_scope[risk_scope["Year"] == prior_year].copy()
    if risk_flow != "Use global flow":
        risk_current = risk_current[risk_current["Trade Flow"] == risk_flow].copy()
        risk_prior = risk_prior[risk_prior["Trade Flow"] == risk_flow].copy()

    risk_current_named = named_rows(risk_current)
    risk_prior_named = named_rows(risk_prior)

    def concentration_stats(country_values):
        """Compute concentration measures from positive named-market values."""
        clean = country_values.copy()
        if clean.empty:
            return {
                "Total_Mn": np.nan, "Named markets": 0, "Largest market": "—",
                "Top-1 share (%)": np.nan, "Top-3 share (%)": np.nan,
                "Top-5 share (%)": np.nan, "HHI": np.nan,
            }
        clean = clean.groupby("DisplayCountry", as_index=False)["Value_USD_Mn"].sum()
        clean = clean[clean["Value_USD_Mn"] > 0].sort_values("Value_USD_Mn", ascending=False)
        total = float(clean["Value_USD_Mn"].sum())
        if total <= 0 or clean.empty:
            return {
                "Total_Mn": total, "Named markets": 0, "Largest market": "—",
                "Top-1 share (%)": np.nan, "Top-3 share (%)": np.nan,
                "Top-5 share (%)": np.nan, "HHI": np.nan,
            }
        shares = clean["Value_USD_Mn"] / total * 100
        return {
            "Total_Mn": total,
            "Named markets": int(clean["DisplayCountry"].nunique()),
            "Largest market": str(clean.iloc[0]["DisplayCountry"]),
            "Top-1 share (%)": float(shares.head(1).sum()),
            "Top-3 share (%)": float(shares.head(3).sum()),
            "Top-5 share (%)": float(shares.head(5).sum()),
            "HHI": float((shares ** 2).sum()),
        }

    def summarize_by_commodity(frame):
        if frame.empty:
            return pd.DataFrame(columns=[
                "Commodity", "Total_Mn", "Named markets", "Largest market",
                "Top-1 share (%)", "Top-3 share (%)", "Top-5 share (%)", "HHI"
            ])
        rows = []
        for commodity_name, group in frame.groupby("Commodity"):
            stats = concentration_stats(group)
            stats["Commodity"] = commodity_name
            rows.append(stats)
        return pd.DataFrame(rows)

    if risk_current_named.empty:
        st.warning("No named partner-market records are available for this flow and selection. Widen the commodity or period filters, or verify the dataset direction.")
    else:
        risk_now_summary = summarize_by_commodity(risk_current_named)
        risk_prev_summary = summarize_by_commodity(risk_prior_named)
        if risk_prev_summary.empty:
            risk_prev_summary = pd.DataFrame(columns=["Commodity", "Top-5 share (%)", "HHI"])
        risk_prev_summary = risk_prev_summary.rename(columns={
            "Top-5 share (%)": "Prior top-5 share (%)",
            "HHI": "Prior HHI",
        })
        risk_summary = risk_now_summary.merge(
            risk_prev_summary[[c for c in ["Commodity", "Prior top-5 share (%)", "Prior HHI"] if c in risk_prev_summary.columns]],
            on="Commodity", how="left"
        )
        risk_summary["Top-5 share change (pp)"] = risk_summary["Top-5 share (%)"] - risk_summary["Prior top-5 share (%)"]
        risk_summary["HHI change"] = risk_summary["HHI"] - risk_summary["Prior HHI"]

        def risk_flag(row):
            high_top5 = pd.notna(row["Top-5 share (%)"]) and row["Top-5 share (%)"] >= top5_flag_threshold
            high_hhi = pd.notna(row["HHI"]) and row["HHI"] >= hhi_flag_threshold
            if high_top5 and high_hhi:
                return "Flagged on both measures"
            if high_top5:
                return "Flagged: top-5 share"
            if high_hhi:
                return "Flagged: HHI"
            return "Below selected thresholds"

        def concentration_movement(row):
            hhi_delta = row.get("HHI change", np.nan)
            top5_delta = row.get("Top-5 share change (pp)", np.nan)
            if pd.isna(hhi_delta) and pd.isna(top5_delta):
                return "No comparable baseline"
            if pd.notna(hhi_delta) and hhi_delta >= 100:
                return "Concentration rising"
            if pd.notna(hhi_delta) and hhi_delta <= -100:
                return "Concentration easing"
            if pd.notna(top5_delta) and top5_delta >= 3:
                return "Top-5 share rising"
            if pd.notna(top5_delta) and top5_delta <= -3:
                return "Top-5 share easing"
            return "Broadly stable"

        risk_summary["Screening signal"] = risk_summary.apply(risk_flag, axis=1)
        risk_summary["YoY concentration movement"] = risk_summary.apply(concentration_movement, axis=1)
        risk_summary["Total value (US$ B) in scope"] = risk_summary["Total_Mn"] / 1000

        portfolio_now = concentration_stats(risk_current_named)
        portfolio_prev = concentration_stats(risk_prior_named)
        portfolio_top5_change = (
            portfolio_now["Top-5 share (%)"] - portfolio_prev["Top-5 share (%)"]
            if pd.notna(portfolio_now["Top-5 share (%)"]) and pd.notna(portfolio_prev["Top-5 share (%)"])
            else np.nan
        )
        portfolio_hhi_change = (
            portfolio_now["HHI"] - portfolio_prev["HHI"]
            if pd.notna(portfolio_now["HHI"]) and pd.notna(portfolio_prev["HHI"])
            else np.nan
        )

        flagged_count = int(risk_summary["Screening signal"].str.startswith("Flagged").sum())
        metric_cols = st.columns(4, gap="medium")
        with metric_cols[0]:
            kpi_card("TOP-5 MARKET SHARE", f"{portfolio_now['Top-5 share (%)']:.1f}%" if pd.notna(portfolio_now["Top-5 share (%)"]) else "—", "Across named partner values", TEAL)
        with metric_cols[1]:
            kpi_card("PORTFOLIO HHI", f"{portfolio_now['HHI']:,.0f}" if pd.notna(portfolio_now["HHI"]) else "—", "0–10,000 index; descriptive", "#365B78")
        with metric_cols[2]:
            kpi_card("COMMODITIES FLAGGED", f"{flagged_count} / {len(risk_summary)}", f"Top-5 ≥ {top5_flag_threshold}% or HHI ≥ {hhi_flag_threshold:,}", RED if flagged_count else GREEN)
        with metric_cols[3]:
            kpi_card("TOP-5 SHARE CHANGE", f"{portfolio_top5_change:+.1f} pp" if pd.notna(portfolio_top5_change) else "—", f"Vs. comparable months in {prior_year}", RED if pd.notna(portfolio_top5_change) and portfolio_top5_change > 0 else GREEN)

        st.write("")
        section(
            "CONCENTRATION PROFILE",
            "Which commodity groups rely on the fewest partner markets?",
            "Top-5 share and HHI summarize the partner-value distribution within each commodity. The thresholds below are editable screening settings, not official classifications."
        )
        chart_left, chart_right = st.columns([1.1, 1], gap="large")
        with chart_left:
            top5_plot = risk_summary.sort_values("Top-5 share (%)", ascending=True).copy()
            top5_plot["Threshold status"] = np.where(top5_plot["Top-5 share (%)"] >= top5_flag_threshold, "At / above threshold", "Below threshold")
            fig = px.bar(
                top5_plot, x="Top-5 share (%)", y="Commodity", orientation="h",
                color="Threshold status",
                color_discrete_map={"At / above threshold": RED, "Below threshold": "#6E9F93"},
                text="Top-5 share (%)",
                labels={"Top-5 share (%)": "Top-5 share (%)", "Commodity": "Commodity group"},
            )
            fig.add_vline(x=top5_flag_threshold, line_dash="dash", line_color=NAVY, line_width=1.4)
            fig.update_traces(texttemplate="%{text:.1f}%", textposition="outside", cliponaxis=False, hovertemplate="%{y}<br>Top-5 share: %{x:.1f}%<extra></extra>")
            fig.update_layout(xaxis_range=[0, min(110, max(100, float(top5_plot["Top-5 share (%)"].max()) + 12))], xaxis_title="Top-5 named-market share", yaxis_title="", legend_title_text="")
            render_chart(fig, "risk_top5_share_by_commodity", 380)
        with chart_right:
            hhi_plot = risk_summary.sort_values("HHI", ascending=True).copy()
            hhi_plot["Threshold status"] = np.where(hhi_plot["HHI"] >= hhi_flag_threshold, "At / above threshold", "Below threshold")
            fig = px.bar(
                hhi_plot, x="HHI", y="Commodity", orientation="h",
                color="Threshold status",
                color_discrete_map={"At / above threshold": RED, "Below threshold": "#365B78"},
                text="HHI",
                labels={"HHI": "HHI (0–10,000)", "Commodity": "Commodity group"},
            )
            fig.add_vline(x=hhi_flag_threshold, line_dash="dash", line_color=NAVY, line_width=1.4)
            fig.update_traces(texttemplate="%{text:.0f}", textposition="outside", cliponaxis=False, hovertemplate="%{y}<br>HHI: %{x:.0f}<extra></extra>")
            hhi_max_value = float(hhi_plot["HHI"].max()) if hhi_plot["HHI"].notna().any() else float(hhi_flag_threshold)
            hhi_axis_max = min(10000, max(1000, max(hhi_max_value, float(hhi_flag_threshold)) * 1.15))
            fig.update_layout(xaxis_range=[0, hhi_axis_max], xaxis_title="HHI (squared percentage shares)", yaxis_title="", legend_title_text="")
            render_chart(fig, "risk_hhi_by_commodity", 380)

        st.write("")
        section(
            "PARTNER DEPENDENCY MAP",
            "Which named markets contribute to each commodity?",
            "Each horizontal bar totals 100%. The five largest named markets across the selected scope are shown separately; the remaining named markets are combined as Other."
        )
        partner_commodity = (
            risk_current_named.groupby(["Commodity", "DisplayCountry"], as_index=False)["Value_USD_Mn"]
            .sum()
        )
        partner_commodity = partner_commodity[partner_commodity["Value_USD_Mn"] > 0].copy()
        if not partner_commodity.empty:
            top_global_markets = (
                partner_commodity.groupby("DisplayCountry")["Value_USD_Mn"].sum()
                .nlargest(5).index.tolist()
            )
            mix_rows = []
            for commodity_name, group in partner_commodity.groupby("Commodity"):
                total = float(group["Value_USD_Mn"].sum())
                if total <= 0:
                    continue
                values = group.set_index("DisplayCountry")["Value_USD_Mn"]
                assigned = 0.0
                for market_name in top_global_markets:
                    value = float(values.get(market_name, 0.0))
                    assigned += value
                    mix_rows.append({"Commodity": commodity_name, "Market segment": market_name, "Share (%)": value / total * 100})
                other_value = max(0.0, total - assigned)
                mix_rows.append({"Commodity": commodity_name, "Market segment": "Other named markets", "Share (%)": other_value / total * 100})
            mix_df = pd.DataFrame(mix_rows)
            mix_colors = {market: PALETTE[i % len(PALETTE)] for i, market in enumerate(top_global_markets)}
            mix_colors["Other named markets"] = "#C8C9C3"
            fig = px.bar(
                mix_df, x="Share (%)", y="Commodity", color="Market segment", orientation="h", barmode="stack",
                color_discrete_map=mix_colors,
                category_orders={"Market segment": top_global_markets + ["Other named markets"]},
                labels={"Commodity": "Commodity group", "Share (%)": "Share of commodity value (%)"},
            )
            fig.update_layout(xaxis_range=[0, 100], xaxis_ticksuffix="%", xaxis_title="Share of commodity value", yaxis_title="", legend_title_text="Named market")
            fig.update_traces(hovertemplate="%{y}<br>%{fullData.name}: %{x:.1f}%<extra></extra>")
            render_chart(fig, "risk_partner_mix_by_commodity", 410)
        else:
            st.info("Partner contribution chart is unavailable because no positive named-market values exist for the selected scope.")

        st.write("")
        section(
            "RISK REGISTER",
            "Inspect and export concentration signals",
            "Top-1/3/5 shares are calculated from positive values for named markets only. HHI = sum of each market's percentage share squared."
        )
        show_risk = risk_summary.sort_values(["Screening signal", "HHI"], ascending=[True, False]).copy()
        risk_display = show_risk[[
            "Commodity", "Total value (US$ B) in scope", "Named markets", "Largest market",
            "Top-1 share (%)", "Top-3 share (%)", "Top-5 share (%)", "HHI",
            "HHI change", "Top-5 share change (pp)", "YoY concentration movement", "Screening signal"
        ]].rename(columns={
            "Total value (US$ B) in scope": "Recorded value (US$ B)",
            "HHI change": "HHI change vs prior",
            "Top-5 share change (pp)": "Top-5 change (pp)",
        })
        st.dataframe(
            risk_display,
            use_container_width=True,
            hide_index=True,
            height=compact_height(len(risk_display), max_height=460),
            column_config={
                "Recorded value (US$ B)": st.column_config.NumberColumn(format="$%.3fB"),
                "Top-1 share (%)": st.column_config.NumberColumn(format="%.1f%%"),
                "Top-3 share (%)": st.column_config.NumberColumn(format="%.1f%%"),
                "Top-5 share (%)": st.column_config.NumberColumn(format="%.1f%%"),
                "HHI": st.column_config.NumberColumn(format="%.0f"),
                "HHI change vs prior": st.column_config.NumberColumn(format="%+.0f"),
                "Top-5 change (pp)": st.column_config.NumberColumn(format="%+.1f"),
            },
        )
        st.download_button(
            "Download concentration & risk register as CSV",
            data=risk_display.to_csv(index=False).encode("utf-8-sig"),
            file_name=f"petrotrade_concentration_risk_{selected_year}.csv",
            mime="text/csv",
            type="primary",
        )
        if risk_flow_interpretation == "Imports":
            flow_interpretation = "Because the selected flow is Imports, concentration can be interpreted as a descriptive signal of supplier-market exposure in this dataset. It does not by itself measure disruption probability or supplier substitutability."
        elif risk_flow_interpretation == "Exports":
            flow_interpretation = "Because the selected flow is Exports, concentration can be interpreted as a descriptive signal of destination-market exposure in this dataset. It does not by itself establish demand risk."
        elif risk_flow_interpretation == "Combined flows":
            flow_interpretation = "The selected view combines imports and exports. Treat this as overall recorded-value concentration, not supplier dependency or export-destination dependency."
        else:
            flow_interpretation = "The direction of the selected flow is unverified. Results describe named-market concentration in recorded values only and should not be described as supplier or destination dependency."
        with st.expander("Interpretation and limitations", expanded=False):
            st.write(
                flow_interpretation
                + " The top-5 and HHI thresholds are analyst-defined screening settings. "
                "They flag records for investigation; they do not prove that a commodity is risky."
            )

    # =============================================================================
    # PAGE 6: IMPORTS VS EXPORTS
    # =============================================================================


@st.fragment
def render_imports_vs_exports_fragment():
    section("TRADE-FLOW COMPARISON", "See imports, exports and net trade position", "This page requires flow-specific datasets. The app does not infer import/export direction from the value columns.")
    st.markdown(
        "<div class='info-panel'><b>Definitions:</b> Imports are goods brought into the country; exports are goods sent out of the country. For this dashboard, <b>trade balance = exports − imports</b>. A positive balance means exports exceed imports for the selected commodity group and period; a negative balance means imports exceed exports.</div>",
        unsafe_allow_html=True,
    )

    if has_both_flows:
        imports_mn = current.loc[current["Trade Flow"] == "Imports", "Value_USD_Mn"].sum()
        exports_mn = current.loc[current["Trade Flow"] == "Exports", "Value_USD_Mn"].sum()
        balance_mn = exports_mn - imports_mn
        import_share = imports_mn / (imports_mn + exports_mn) * 100 if (imports_mn + exports_mn) > 0 else np.nan
        a, b, c, d = st.columns(4, gap="medium")
        with a:
            kpi_card("IMPORTS", fmt_money_mn(imports_mn), period_label, "#365B78")
        with b:
            kpi_card("EXPORTS", fmt_money_mn(exports_mn), period_label, TEAL)
        with c:
            kpi_card("TRADE BALANCE", fmt_money_mn(balance_mn), "Exports − imports", GREEN if balance_mn >= 0 else RED)
        with d:
            kpi_card("IMPORT SHARE", f"{import_share:.1f}%" if pd.notna(import_share) else "—", "Of combined import + export value", "#E0B15A")

        st.write("")
        flow_by_commodity = current[current["Trade Flow"].isin(["Imports", "Exports"])].groupby(["Commodity", "Trade Flow"], as_index=False)["Value_USD_Bn"].sum()
        left, right = st.columns([1.15, 1], gap="large")
        with left:
            fig = px.bar(flow_by_commodity, x="Commodity", y="Value_USD_Bn", color="Trade Flow", barmode="group", color_discrete_map={"Imports": "#365B78", "Exports": TEAL},
                         labels={"Value_USD_Bn": "Value (US$ billion)", "Commodity": "Commodity group"})
            fig.update_layout(xaxis_title="Commodity group", yaxis_title="Value (US$ billion)")
            render_chart(fig, "flow_import_export_commodity", 420)
        with right:
            balances = flow_by_commodity.pivot(index="Commodity", columns="Trade Flow", values="Value_USD_Bn").fillna(0)
            balances["Balance"] = balances.get("Exports", 0) - balances.get("Imports", 0)
            balances = balances.reset_index().sort_values("Balance")
            fig = px.bar(balances, x="Balance", y="Commodity", orientation="h", color="Balance", color_continuous_scale=[RED, "#24354B", GREEN],
                         labels={"Balance": "Net balance (US$ billion)", "Commodity": "Commodity group"})
            fig.add_vline(x=0, line_dash="dash", line_color="#68727D")
            fig.update_layout(coloraxis_showscale=False, xaxis_title="Exports minus imports (US$ billion)", yaxis_title="")
            render_chart(fig, "flow_trade_balance", 420, legend=False)

        st.write("")
        section("MONTHLY FLOW MOVEMENT", "Do imports and exports follow the same monthly pattern?", "Use the legend to focus on a flow. Hover over a point to inspect the month's value.")
        monthly_flow = current.groupby(["MonthNum", "Month", "Trade Flow"], as_index=False)["Value_USD_Bn"].sum()
        fig = px.line(monthly_flow, x="Month", y="Value_USD_Bn", color="Trade Flow", markers=True,
                      category_orders={"Month": month_labels}, color_discrete_map={"Imports": "#365B78", "Exports": TEAL},
                      labels={"Value_USD_Bn": "Value (US$ billion)", "Month": "Month"})
        fig.update_traces(line_width=3, marker_size=8)
        fig.update_layout(hovermode="x unified", legend_title_text="")
        render_chart(fig, "flow_monthly_trend", 380)
    else:
        st.warning("Both Imports and Exports must be present in the applied global flow scope. Set the global Trade flow control to All loaded flows to compare both directions; direction is never inferred.")
        st.markdown("""
        **How to enable this page**

        1. Confirm the direction used for your existing `DGCIS_DATA.csv` download.
        2. In the left sidebar, choose **Imports** or **Exports** for that file.
        3. Download the opposite flow from DGCIS using matching HS chapters and the same period, then upload it in the corresponding **Import dataset CSV** or **Export dataset CSV** field.
        4. Keep the same HS chapters (27, 28, 29, 39 and 40) and compare like-for-like months.

        Once both are available, this page displays imports, exports, net trade balance, commodity comparisons and monthly trends.
        """)
        available_summary = current.groupby(["Commodity", "Trade Flow"], as_index=False)["Value_USD_Bn"].sum().sort_values("Value_USD_Bn", ascending=False)
        if not available_summary.empty:
            fig = px.bar(available_summary, x="Value_USD_Bn", y="Commodity", color="Trade Flow", orientation="h", color_discrete_sequence=PALETTE,
                         labels={"Value_USD_Bn": "Recorded value (US$ billion)", "Commodity": "Commodity group"})
            fig.update_layout(xaxis_title="Recorded value (US$ billion)", yaxis_title="")
            render_chart(fig, "flow_available_only", 350)

    # =============================================================================
    # PAGE 7: PARTNER MARKETS
    # =============================================================================


@st.fragment
def render_partner_markets_fragment():
    section("PARTNER EXPLORER", "Understand which markets drive recorded value", "Choose a partner to inspect its monthly trajectory, commodity mix, and year-on-year movement.")

    # ============================================================
    # COMMIT 16: SIDE-BY-SIDE PARTNER MARKET COMPARISON
    # The comparison keeps the applied year, months and commodity scope,
    # but deliberately includes all named markets so two countries can be
    # compared even when the global single-market filter is set.
    # ============================================================
    section(
        "MARKET INTELLIGENCE",
        "Compare two partner markets",
        "Compare recorded value, comparable-period growth, market share, monthly movement and commodity mix.",
    )
    st.caption(
        "This comparison uses your applied reporting year, selected months, commodity filters and global trade-flow scope. "
        "It compares across all named partner markets, independently of the single-market focus "
        "in the global filter bar."
    )

    comparison_scope = global_scope.copy()
    comparison_current = named_rows(
        comparison_scope[
            (comparison_scope["Year"] == selected_year)
            & comparison_scope["MonthNum"].isin(months_present)
        ].copy()
    )
    comparison_prior = named_rows(
        comparison_scope[
            (comparison_scope["Year"] == prior_year)
            & comparison_scope["MonthNum"].isin(months_present)
        ].copy()
    )

    comparison_totals = (
        comparison_current.groupby("DisplayCountry", as_index=False)["Value_USD_Mn"]
        .sum()
        .sort_values("Value_USD_Mn", ascending=False)
    )
    comparison_totals = comparison_totals[comparison_totals["Value_USD_Mn"] > 0].copy()
    comparison_market_options = comparison_totals["DisplayCountry"].dropna().tolist()

    if len(comparison_market_options) < 2:
        empty_state(
            "Not enough partner markets to compare",
            "At least two named partner markets with positive recorded value are needed for a side-by-side comparison.",
            "Widen the reporting period or commodity selection, or check whether the loaded data contains multiple named markets.",
        )
    else:
        preferred_market_a = (
            selected_market
            if selected_market in comparison_market_options
            else comparison_market_options[0]
        )
        preferred_market_b = next(
            market for market in comparison_market_options if market != preferred_market_a
        )

        # Keep widget state valid when the user changes the global filter scope.
        if st.session_state.get("partner_compare_market_a") not in comparison_market_options:
            st.session_state["partner_compare_market_a"] = preferred_market_a
        if (
            st.session_state.get("partner_compare_market_b") not in comparison_market_options
            or st.session_state.get("partner_compare_market_b") == st.session_state.get("partner_compare_market_a")
        ):
            st.session_state["partner_compare_market_b"] = preferred_market_b

        compare_a_col, compare_b_col = st.columns(2, gap="medium")
        with compare_a_col:
            compare_market_a = st.selectbox(
                "Market A",
                options=comparison_market_options,
                key="partner_compare_market_a",
                help="Choose the first named partner market to compare.",
            )
        with compare_b_col:
            available_market_b = [
                market for market in comparison_market_options if market != compare_market_a
            ]
            if st.session_state.get("partner_compare_market_b") not in available_market_b:
                st.session_state["partner_compare_market_b"] = next(
                    market for market in available_market_b
                )
            compare_market_b = st.selectbox(
                "Market B",
                options=available_market_b,
                key="partner_compare_market_b",
                help="Choose a different partner market for the comparison.",
            )

        selected_compare_markets = [compare_market_a, compare_market_b]
        comparison_named_total = comparison_current["Value_USD_Mn"].sum()
        market_comparison_rows = []
        market_comparison_metrics = {}

        for market_name in selected_compare_markets:
            market_current_rows = comparison_current[
                comparison_current["DisplayCountry"] == market_name
            ]
            market_prior_rows = comparison_prior[
                comparison_prior["DisplayCountry"] == market_name
            ]
            current_value = market_current_rows["Value_USD_Mn"].sum()
            prior_value = market_prior_rows["Value_USD_Mn"].sum()
            growth = (current_value / prior_value - 1) * 100 if prior_value > 0 else np.nan
            share = (
                current_value / comparison_named_total * 100
                if comparison_named_total > 0
                else np.nan
            )
            market_comparison_metrics[market_name] = {
                "current_value": current_value,
                "prior_value": prior_value,
                "growth": growth,
                "share": share,
            }
            market_comparison_rows.append(
                {
                    "Partner market": market_name,
                    "Current value (US$ B)": current_value / 1000,
                    "Comparable prior (US$ B)": prior_value / 1000,
                    "YoY change (%)": growth,
                    "Share of named market value (%)": share,
                }
            )

        metric_cols = st.columns(2, gap="medium")
        market_accents = [TEAL, "#9A8CFF"]
        for metric_col, market_name, accent in zip(
            metric_cols, selected_compare_markets, market_accents
        ):
            metric = market_comparison_metrics[market_name]
            with metric_col:
                kpi_card(
                    f"{market_name.upper()} · RECORDED VALUE",
                    fmt_money_mn(metric["current_value"]),
                    (
                        f"YoY {fmt_pct(metric['growth'])} · "
                        f"{metric['share']:.1f}% of named market value"
                        if pd.notna(metric["share"])
                        else f"YoY {fmt_pct(metric['growth'])} · market share unavailable"
                    ),
                    accent,
                )

        st.dataframe(
            pd.DataFrame(market_comparison_rows),
            use_container_width=True,
            hide_index=True,
            column_config={
                "Current value (US$ B)": st.column_config.NumberColumn(
                    "Current value (US$ B)", format="$%.2fB"
                ),
                "Comparable prior (US$ B)": st.column_config.NumberColumn(
                    "Comparable prior (US$ B)", format="$%.2fB"
                ),
                "YoY change (%)": st.column_config.NumberColumn(
                    "YoY change (%)", format="%.1f%%"
                ),
                "Share of named market value (%)": st.column_config.NumberColumn(
                    "Share of named market value (%)", format="%.1f%%"
                ),
            },
        )

        comparison_left, comparison_right = st.columns([1.15, 1], gap="large")
        with comparison_left:
            trend_parts = []
            for period_frame, period_name in [
                (comparison_prior, f"{prior_year} comparable"),
                (comparison_current, f"{selected_year} selected"),
            ]:
                market_period = period_frame[
                    period_frame["DisplayCountry"].isin(selected_compare_markets)
                ]
                if not market_period.empty:
                    monthly_market = (
                        market_period.groupby(
                            ["DisplayCountry", "MonthNum", "Month"], as_index=False
                        )["Value_USD_Bn"]
                        .sum()
                    )
                    monthly_market["Period"] = period_name
                    trend_parts.append(monthly_market)

            if trend_parts:
                comparison_trend = pd.concat(trend_parts, ignore_index=True)
                comparison_period_order = [
                    f"{prior_year} comparable",
                    f"{selected_year} selected",
                ]
                fig = px.line(
                    comparison_trend,
                    x="Month",
                    y="Value_USD_Bn",
                    color="DisplayCountry",
                    line_dash="Period",
                    markers=True,
                    category_orders={
                        "Month": month_labels,
                        "DisplayCountry": selected_compare_markets,
                        "Period": comparison_period_order,
                    },
                    color_discrete_map={
                        compare_market_a: TEAL,
                        compare_market_b: "#9A8CFF",
                    },
                    line_dash_map={
                        comparison_period_order[0]: "dash",
                        comparison_period_order[1]: "solid",
                    },
                    labels={
                        "Value_USD_Bn": "Recorded value (US$ billion)",
                        "Month": "Month",
                        "DisplayCountry": "Partner market",
                        "Period": "Comparison period",
                    },
                )
                fig.update_traces(line_width=2.8, marker_size=6, connectgaps=False)
                fig.update_layout(
                    hovermode="x unified",
                    legend_title_text="Partner market / period",
                    xaxis_title="Selected month",
                    yaxis_title="Recorded value (US$ billion)",
                )
                render_chart(fig, "partner_market_comparison_trend", 380)
            else:
                empty_state(
                    "Monthly comparison is unavailable",
                    "No monthly records were found for these markets in the selected and comparable periods.",
                )

        with comparison_right:
            comparison_commodity = comparison_current[
                comparison_current["DisplayCountry"].isin(selected_compare_markets)
            ].groupby(
                ["Commodity", "DisplayCountry"], as_index=False
            )["Value_USD_Bn"].sum()
            if not comparison_commodity.empty:
                fig = px.bar(
                    comparison_commodity,
                    x="Value_USD_Bn",
                    y="Commodity",
                    color="DisplayCountry",
                    barmode="group",
                    orientation="h",
                    category_orders={
                        "Commodity": selected_commodities,
                        "DisplayCountry": selected_compare_markets,
                    },
                    color_discrete_map={
                        compare_market_a: TEAL,
                        compare_market_b: "#9A8CFF",
                    },
                    labels={
                        "Value_USD_Bn": "Recorded value (US$ billion)",
                        "Commodity": "Commodity group",
                        "DisplayCountry": "Partner market",
                    },
                )
                fig.update_layout(
                    xaxis_title="Recorded value (US$ billion)",
                    yaxis_title="",
                    legend_title_text="Partner market",
                )
                render_chart(fig, "partner_market_comparison_commodities", 380)
            else:
                empty_state(
                    "Commodity comparison is unavailable",
                    "No current-period commodity values were found for the selected markets.",
                )

        st.caption(
            f"Year-on-year growth compares {selected_year} with {prior_year} using the same selected months: "
            f"{', '.join(month_labels)}. Market share uses the combined recorded value across named "
            "markets in the current comparison scope as its denominator."
        )

        # ============================================================
        # COMMIT 17: EXPORT THE CURRENT PARTNER MARKET COMPARISON
        # The workbook uses the same market pair and analysis scope as the
        # comparison above; it does not apply the global single-market filter.
        # ============================================================
        monthly_report_parts = []
        for period_frame, period_name, period_order in [
            (comparison_prior, f"{prior_year} comparable", 0),
            (comparison_current, f"{selected_year} selected", 1),
        ]:
            period_market_rows = period_frame[
                period_frame["DisplayCountry"].isin(selected_compare_markets)
            ]
            if not period_market_rows.empty:
                period_monthly = (
                    period_market_rows.groupby(
                        ["DisplayCountry", "MonthNum", "Month"], as_index=False
                    )["Value_USD_Bn"].sum()
                )
                period_monthly["Comparison period"] = period_name
                period_monthly["_period_order"] = period_order
                monthly_report_parts.append(period_monthly)

        if monthly_report_parts:
            comparison_monthly_report = pd.concat(
                monthly_report_parts, ignore_index=True
            )
            comparison_monthly_report = comparison_monthly_report.rename(
                columns={
                    "DisplayCountry": "Partner market",
                    "Value_USD_Bn": "Recorded value (US$ B)",
                    "MonthNum": "Month number",
                }
            )
            comparison_monthly_report = comparison_monthly_report.sort_values(
                ["_period_order", "Month number", "Partner market"],
                kind="stable",
            ).drop(columns="_period_order").reset_index(drop=True)
            comparison_monthly_report = comparison_monthly_report[
                [
                    "Partner market",
                    "Comparison period",
                    "Month number",
                    "Month",
                    "Recorded value (US$ B)",
                ]
            ]
        else:
            comparison_monthly_report = pd.DataFrame(
                columns=[
                    "Partner market", "Comparison period", "Month number",
                    "Month", "Recorded value (US$ B)",
                ]
            )

        current_commodity_values = (
            comparison_current[
                comparison_current["DisplayCountry"].isin(selected_compare_markets)
            ]
            .groupby(
                ["Commodity", "Commodity Category", "DisplayCountry"],
                as_index=False,
            )["Value_USD_Mn"]
            .sum()
            .rename(columns={"Value_USD_Mn": "Current value (US$ Mn)"})
        )
        prior_commodity_values = (
            comparison_prior[
                comparison_prior["DisplayCountry"].isin(selected_compare_markets)
            ]
            .groupby(
                ["Commodity", "Commodity Category", "DisplayCountry"],
                as_index=False,
            )["Value_USD_Mn"]
            .sum()
            .rename(columns={"Value_USD_Mn": "Comparable prior (US$ Mn)"})
        )
        comparison_commodity_report = current_commodity_values.merge(
            prior_commodity_values,
            on=["Commodity", "Commodity Category", "DisplayCountry"],
            how="outer",
        )
        comparison_commodity_report["Current value (US$ Mn)"] = (
            comparison_commodity_report["Current value (US$ Mn)"].fillna(0)
        )
        comparison_commodity_report["Comparable prior (US$ Mn)"] = (
            comparison_commodity_report["Comparable prior (US$ Mn)"].fillna(0)
        )
        comparison_commodity_report["YoY change (%)"] = np.nan
        valid_prior_commodity = comparison_commodity_report[
            "Comparable prior (US$ Mn)"
        ].gt(0)
        comparison_commodity_report.loc[
            valid_prior_commodity, "YoY change (%)"
        ] = (
            comparison_commodity_report.loc[
                valid_prior_commodity, "Current value (US$ Mn)"
            ]
            / comparison_commodity_report.loc[
                valid_prior_commodity, "Comparable prior (US$ Mn)"
            ]
            - 1
        ) * 100

        market_current_totals = (
            comparison_current.groupby("DisplayCountry")["Value_USD_Mn"].sum()
        )
        comparison_commodity_report["Market share (%)"] = (
            comparison_commodity_report.apply(
                lambda row: (
                    row["Current value (US$ Mn)"]
                    / market_current_totals.get(row["DisplayCountry"], 0)
                    * 100
                    if market_current_totals.get(row["DisplayCountry"], 0) > 0
                    else np.nan
                ),
                axis=1,
            )
        )
        comparison_commodity_report["Current value (US$ B)"] = (
            comparison_commodity_report["Current value (US$ Mn)"] / 1000
        )
        comparison_commodity_report["Comparable prior (US$ B)"] = (
            comparison_commodity_report["Comparable prior (US$ Mn)"] / 1000
        )
        comparison_commodity_report = comparison_commodity_report.rename(
            columns={"DisplayCountry": "Partner market"}
        )
        comparison_commodity_report = comparison_commodity_report[
            [
                "Commodity",
                "Commodity Category",
                "Partner market",
                "Current value (US$ B)",
                "Comparable prior (US$ B)",
                "YoY change (%)",
                "Market share (%)",
            ]
        ].sort_values(
            ["Partner market", "Current value (US$ B)"],
            ascending=[True, False],
            kind="stable",
        ).reset_index(drop=True)

        comparison_report_info = [
            ("Project", "PetroTrade Intelligence"),
            ("Reporting year", str(selected_year)),
            ("Comparable prior year", str(prior_year)),
            ("Selected months", ", ".join(month_labels)),
            ("Market A", compare_market_a),
            ("Market B", compare_market_b),
            ("Commodity families", ", ".join(selected_categories)),
            ("HS commodity chapters", ", ".join(selected_commodities)),
            (
                "Trade-flow labels included",
                ", ".join(
                    sorted(
                        set(comparison_current["Trade Flow"].dropna().astype(str))
                        | set(comparison_prior["Trade Flow"].dropna().astype(str))
                    )
                ),
            ),
            (
                "Global market filter",
                f"{selected_market} (not applied to this two-market comparison)",
            ),
            (
                "Comparison scope",
                "The selected pair is compared across all named partner markets in the selected commodity and period scope.",
            ),
            (
                "Market-share denominator",
                "Combined current-period recorded value across all named partner markets in the selected commodity and month scope.",
            ),
            (
                "Year-on-year method",
                "Selected months in the reporting year are compared with the same months in the prior year. YoY is left blank when the comparable prior value is not positive.",
            ),
            (
                "Trade direction note",
                "Trade-flow labels are retained as supplied. Direction not verified must not be interpreted as imports or exports.",
            ),
            ("Monetary units", "US$ billion in value columns unless the column heading states otherwise."),
        ]

        comparison_report_bytes = build_partner_comparison_report(
            pd.DataFrame(market_comparison_rows),
            comparison_monthly_report,
            comparison_commodity_report,
            comparison_report_info,
        )
        st.markdown("**Download partner comparison report**")
        st.caption(
            "Export the selected pair's summary, monthly trends and commodity breakdown, "
            "along with the exact reporting scope and interpretation notes."
        )
        st.download_button(
            "Download Comparison Report",
            data=comparison_report_bytes,
            file_name=(
                f"Partner_Market_Comparison_{selected_year}.xlsx"
            ),
            mime=(
                "application/vnd.openxmlformats-officedocument."
                "spreadsheetml.sheet"
            ),
            type="primary",
            key="download_partner_market_comparison",
        )

    st.write("")
    partner_options_df = partner_totals.copy()
    if partner_options_df.empty:
        st.info("No named positive-value partner markets are available for this selection.")
    else:
        option_rows = partner_options_df["Country Name"].tolist()
        display_by_country = dict(zip(partner_options_df["Country Name"], partner_options_df["DisplayCountry"]))
        selected_partner = st.selectbox("Choose a partner market", option_rows, index=0, format_func=lambda c: display_by_country.get(c, c))
        market_current = named_current[named_current["Country Name"] == selected_partner].copy()
        market_prior = named_prior[named_prior["Country Name"] == selected_partner].copy()
        market_value = market_current["Value_USD_Mn"].sum()
        market_prev_value = market_prior["Value_USD_Mn"].sum()
        market_yoy = (market_value / market_prev_value - 1) * 100 if market_prev_value > 0 else np.nan
        market_share = market_value / partner_sum * 100 if partner_sum > 0 else np.nan
        mc1, mc2, mc3, mc4 = st.columns(4, gap="medium")
        with mc1:
            kpi_card("PARTNER VALUE", fmt_money_mn(market_value), period_label, TEAL)
        with mc2:
            kpi_card("YEAR-ON-YEAR", fmt_pct(market_yoy), f"Comparable months in {prior_year}", GREEN if pd.notna(market_yoy) and market_yoy >= 0 else RED)
        with mc3:
            kpi_card("SHARE OF NAMED MARKETS", f"{market_share:.1f}%" if pd.notna(market_share) else "—", "Within current filters", "#365B78")
        with mc4:
            market_commodity = market_current.groupby("Commodity")["Value_USD_Mn"].sum().sort_values(ascending=False)
            kpi_card("TOP COMMODITY", market_commodity.index[0] if not market_commodity.empty else "—", fmt_money_mn(market_commodity.iloc[0]) if not market_commodity.empty else "No value", "#E0B15A")

        left, right = st.columns([1.15, 1], gap="large")
        with left:
            market_monthly = []
            for frame, name in [(market_prior, f"{prior_year} · comparable"), (market_current, f"{selected_year}{' · YTD' if partial else ''}")]:
                if not frame.empty:
                    mm = frame.groupby(["MonthNum", "Month"], as_index=False)["Value_USD_Bn"].sum()
                    mm["Period"] = name
                    market_monthly.append(mm)
            if market_monthly:
                trend = pd.concat(market_monthly, ignore_index=True)
                fig = px.line(trend, x="Month", y="Value_USD_Bn", color="Period", markers=True,
                              category_orders={"Month": month_labels}, color_discrete_sequence=["#71849B", TEAL],
                              labels={"Value_USD_Bn": "Value (US$ billion)", "Month": "Month"})
                fig.update_traces(line_width=3, marker_size=7)
                fig.update_layout(hovermode="x unified", legend_title_text="")
                render_chart(fig, "partner_monthly_trend", 370)
        with right:
            market_commodity = market_current.groupby("Commodity", as_index=False)["Value_USD_Bn"].sum().sort_values("Value_USD_Bn")
            if not market_commodity.empty:
                fig = px.bar(market_commodity, x="Value_USD_Bn", y="Commodity", orientation="h", color="Commodity", color_discrete_sequence=PALETTE,
                             labels={"Value_USD_Bn": "Value (US$ billion)", "Commodity": "Commodity group"})
                fig.update_layout(showlegend=False, xaxis_title="Value (US$ billion)", yaxis_title="")
                render_chart(fig, "partner_commodity_mix", 370, legend=False)

        st.write("")
        section("MARKET RANKING", "Compare the largest named partner markets", "The table and chart exclude aggregate or unspecified country labels.")
        top = partner_totals.head(15).sort_values("Value_USD_Mn")
        top["Value_USD_Bn"] = top["Value_USD_Mn"] / 1000
        fig = px.bar(top, x="Value_USD_Bn", y="DisplayCountry", orientation="h", color="Value_USD_Bn", color_continuous_scale=["#F8D6CA", TEAL, NAVY],
                     labels={"Value_USD_Bn": "Value (US$ billion)", "DisplayCountry": "Partner market"})
        fig.update_layout(coloraxis_showscale=False, yaxis_title="", xaxis_title="Value (US$ billion)")
        render_chart(fig, "partner_ranking", 470, legend=False)

        compare_rows = []
        for commodity in selected_commodities:
            cv = market_current.loc[market_current["Commodity"] == commodity, "Value_USD_Mn"].sum()
            pv = market_prior.loc[market_prior["Commodity"] == commodity, "Value_USD_Mn"].sum()
            compare_rows.append({"Commodity": commodity, "Selected period (US$ B)": cv / 1000, "Comparable prior (US$ B)": pv / 1000, "YoY change (%)": (cv / pv - 1) * 100 if pv > 0 else np.nan})
        compare = pd.DataFrame(compare_rows)
        st.dataframe(compare, use_container_width=True, hide_index=True, height=compact_height(len(compare), max_height=320),
                     column_config={"Selected period (US$ B)": st.column_config.NumberColumn(format="$%.2fB"), "Comparable prior (US$ B)": st.column_config.NumberColumn(format="$%.2fB"), "YoY change (%)": st.column_config.NumberColumn(format="%.1f%%")})

    # =============================================================================
    # PAGE 8: DATA & METHODOLOGY
    # =============================================================================


@st.fragment
def render_data_methodology_fragment():
    section("DATA & METHODOLOGY", "Inspect, validate and export the underlying records", "Use this page to check the data behind the visuals and download a filtered extract for further analysis.")
    st.markdown(
        "<div class='info-panel'><b>How the dashboard calculates values:</b> each monthly USD million column is reshaped into one row per HS chapter, partner, month, and flow. The app removes aggregate TOTAL country rows, maps the five selected HS chapters to readable commodity labels, and converts USD million to USD billion for selected charts. Year-on-year comparisons use matching months.</div>",
        unsafe_allow_html=True,
    )
    with st.expander("Data-flow status and comparison rules", expanded=False):
        status_left, status_right = st.columns(2, gap="large")
        with status_left:
            st.markdown("**Trade-flow status**")
            if has_both_flows:
                st.write("Both direction-labelled Imports and Exports datasets are loaded. Flow comparisons and trade balance can be calculated for overlapping selected periods.")
            elif "Direction not verified" in known_flows:
                st.write("The primary dataset is marked **Direction not verified**. Its values are presented as recorded trade values only. The app does not infer whether they are imports or exports.")
                st.write("To enable flow comparison, verify the primary file's DGCIS query settings and load the opposite direction with matching HS chapters and reporting months.")
            else:
                st.write("Currently loaded flow(s): " + ", ".join(available_flows) + ". Import/export comparisons require both direction-labelled datasets.")
        with status_right:
            st.markdown("**Comparable-period rule**")
            st.write(
                f"Current selection: {period_label}. Applied trade-flow scope: {selected_global_flow_label}. Year-on-year values use the selected calendar months in {prior_year}. "
                "This avoids comparing a partial year against a full year. If the prior-period denominator is zero or missing, percentage growth is left unavailable."
            )
            st.caption("These notes explain the calculations; they do not indicate a data error by themselves.")

    search = st.text_input("Search country, commodity, category or HS code", placeholder="e.g. United States, plastics, chemical intermediates, 39")
    table = current[["Date", "Year", "Trade Flow", "Country Name", "HS Code", "HS Description", "Commodity", "Commodity Category", "Value_USD_Mn"]].copy()
    table = table.rename(columns={"Value_USD_Mn": "Value (US$ million)"})
    if search.strip():
        query = search.strip().casefold()
        searchable = ["Country Name", "HS Description", "Commodity", "Commodity Category", "HS Code", "Trade Flow"]
        mask = pd.Series(False, index=table.index)
        for col in searchable:
            mask = mask | table[col].astype(str).str.casefold().str.contains(query, na=False)
        table = table[mask]
    a, b, c, d = st.columns(4, gap="medium")
    with a:
        kpi_card("ROWS IN CURRENT VIEW", f"{len(table):,}", "After year, commodity and search filters", TEAL)
    with b:
        filtered_value_bn = table["Value (US$ million)"].sum() / 1000
        filtered_value_label = f"${filtered_value_bn:,.2f}B" if not table.empty else "—"
        kpi_card("VALUE IN CURRENT VIEW", filtered_value_label, "Combined value of the filtered records", GREEN)
    with c:
        kpi_card("SOURCE YEARS", f"{min(years)}–{max(years)}", "Available reporting years", "#365B78")
    with d:
        latest_date = data["Date"].max()
        kpi_card("LATEST SOURCE MONTH", latest_date.strftime("%b %Y"), "Latest date present in loaded data", "#E0B15A")

    st.write("")
    with st.expander("Commodity taxonomy and scope", expanded=True):
        tax_rows = []
        for code, info in COMMODITY_INFO.items():
            if info["commodity"] in selected_commodities:
                tax_rows.append({"HS chapter": code, "Commodity group": info["commodity"], "Analytical category": info["category"], "Description / limitation": info["description"]})
        st.dataframe(pd.DataFrame(tax_rows), use_container_width=True, hide_index=True)

    st.markdown("**Definitions and limitations**")
    st.markdown("""
- **HS chapters:** 27 mineral fuels and oils; 28 inorganic chemicals; 29 organic chemicals; 39 plastics and articles; 40 rubber and articles.
- **Analytical category:** a human-readable grouping added by this app to help organize the broad HS chapters; it is not a separate official DGCIS field.
- **Units:** source values are in US$ million; some charts divide by 1,000 and show US$ billion.
- **Import/export direction:** the CSV itself does not identify direction. Only a dataset you explicitly classify as Imports or Exports appears in that flow. Unknown direction is retained as “Direction not verified”.
- **Trade balance:** calculated as exports minus imports only when both datasets are loaded. Missing direction is never silently treated as zero.
- **Partial year:** year-on-year comparison uses the months common to all loaded flows in the selected year and the same months from the prior year.
- **Scope limitation:** these are broad HS chapters related to petroleum, chemicals, plastics and rubber. They are not an exact list of every petrochemical product.
- **Market Opportunity Matrix:** current value is compared with same-month prior-year value. Entities with a positive prior-period denominator receive a year-on-year rate. The horizontal divider is user-selected; the vertical divider is the median current value within the assessed selection. Quadrants are relative screening labels, not recommendations.
- **Chart image export:** the Opportunity Matrix can be downloaded as a high-resolution PNG. Static image export uses Plotly and Kaleido; Kaleido 1.x also requires Chrome or Chromium.
- **Interpretation:** trends and concentration measures describe this dataset; they do not establish the causes behind a change or forecast future values.
    """)

    st.write("")
    section("FILTERED RECORDS", "Browse the source observations", f"Showing {len(table):,} filtered rows for the selected period and commodity groups.")
    # ============================================================
    # COMMIT 10: FRIENDLY EMPTY STATE FOR FILTERED RECORDS
    # ============================================================
    if table.empty:
        empty_state(
            "No matching records found",
            (
                f"No records match '{search.strip()}' in the current reporting "
                "period and commodity selection."
                if search.strip()
                else "There are no records available for the current selection."
            ),
            "Try another country, commodity, category or HS code, or clear the search field.",
        )
    else:
        # COMMIT 12: ALLOW USERS TO SORT THE FILTERED RECORDS
        sort_col, limit_col = st.columns(2, gap="medium")
        with sort_col:
            sort_choice = st.selectbox(
                "Sort records by",
                options=[
                    "Highest trade value",
                    "Lowest trade value",
                    "Latest month",
                    "Oldest month",
                    "Country (A–Z)",
                    "Commodity (A–Z)",
                ],
                index=0,
                key="filtered_records_sort_order",
                help="The selected order is applied to both the table preview and CSV download.",
            )
        sort_rules = {
            "Highest trade value": ("Value (US$ million)", False),
            "Lowest trade value": ("Value (US$ million)", True),
            "Latest month": ("Date", False),
            "Oldest month": ("Date", True),
            "Country (A–Z)": ("Country Name", True),
            "Commodity (A–Z)": ("Commodity", True),
        }
        sort_column, sort_ascending = sort_rules[sort_choice]
        table = table.sort_values(
            by=sort_column,
            ascending=sort_ascending,
            kind="stable",
            na_position="last",
        )

        # COMMIT 11: LIMIT THE ON-SCREEN PREVIEW WITHOUT LIMITING THE EXPORT
        with limit_col:
            row_limit = st.selectbox(
                "Maximum rows to display",
                options=[25, 50, 100, 250, "All"],
                index=2,
                key="filtered_records_display_limit",
                help="This controls the table preview only. The CSV download still includes every matching record.",
            )
        display_table = table if row_limit == "All" else table.head(int(row_limit))
        st.caption(
            f"Displaying {len(display_table):,} of {len(table):,} matching records. "
            "The CSV download includes all matching records."
        )
        st.dataframe(
            display_table,
            use_container_width=True,
            hide_index=True,
            height=480,
            column_config={
                "Date": st.column_config.DateColumn("Month", format="MMM YYYY"),
                "Value (US$ million)": st.column_config.NumberColumn("Value (US$ million)", format="%.3f"),
            },
        )

    st.download_button(
        "Download filtered data as CSV",
        data=table.to_csv(index=False).encode("utf-8-sig"),
        file_name=f"petrotrade_{selected_year}_filtered.csv",
        mime="text/csv",
        type="primary",
        disabled=table.empty,
        help=(
            "No matching records are available to download."
            if table.empty
            else "Download every matching record in the selected sort order, not just the visible preview."
        ),
    )

    # ============================================================
    # COMMIT 05: EXCEL ANALYTICS EXPORT
    # ============================================================

    report_metadata = {
        "Project": "PetroTrade Intelligence",
        "Reporting year": selected_year,
        "Reporting period": period_label,
        "Selected months": ", ".join(month_labels),
        "Commodity families": ", ".join(selected_categories),
        "HS chapters": ", ".join(selected_commodities),
        "Partner market": selected_market,
        "Applied trade-flow scope": selected_global_flow_label,
        "Available source flow labels": ", ".join(available_flows),
        "Trade direction status": flow_status_label,
        "Total recorded value (USD Mn)": current_total_mn,
        "Comparable prior value (USD Mn)": prior_total_mn,
        "Year-on-year change (%)": yoy_total,
        "Filtered record count": len(table),
        "Source": "DGCIS monthly trade extract",
    }

    excel_bytes = build_excel_report(
        current,
        prior,
        table,
        report_metadata
    )

    st.write("")

    st.markdown(
        "**Complete analytical workbook**"
    )

    st.caption(
        "Download the current analytical scope across multiple "
        "worksheets. The workbook now opens with a guide to the tabs "
        "and highlights positive and negative year-on-year changes."
    )

    st.download_button(
        "Download PetroTrade Excel Report",
        data=excel_bytes,
        file_name=(
            f"PetroTrade_Analytics_{selected_year}.xlsx"
        ),
        mime=(
            "application/vnd.openxmlformats-officedocument."
            "spreadsheetml.sheet"
        ),
        type="primary",
        key="download_petrotrade_excel"
    )





# =============================================================================
# COMMIT 30: EXECUTIVE TRADE REPORT PAGE
# =============================================================================
def _load_optional_report_csv(path):
    """Load an optional processed report dataset quietly; missing files stay optional."""
    if not path.exists():
        return pd.DataFrame()
    try:
        stat = path.stat()
        return load_external_csv(str(path), stat.st_mtime_ns, stat.st_size)
    except Exception as exc:
        st.warning(f"An optional report dataset could not be loaded ({path.name}): {exc}")
        return pd.DataFrame()


@st.fragment
def render_executive_reports_fragment():
    section(
        "REPORTING / PDF EXPORT",
        "Create an executive trade intelligence report",
        "Generate a source-based PDF from the currently applied global filters. The report is created only when you request it, so it does not add work to normal dashboard navigation.",
    )
    st.markdown(
        "<div class='info-panel'><b>Report scope:</b> the DGCIS section follows the currently applied reporting year, selected months, HS chapters, partner-market filter and global trade-flow selection. World Bank prices are cut off at the latest selected DGCIS month. PPAC monthly and annual observations are shown at their own source frequencies and are not interpolated.</div>",
        unsafe_allow_html=True,
    )

    mode = st.radio(
        "Choose report depth",
        ["Executive summary · 3 pages", "Detailed report · 6 pages"],
        horizontal=True,
        key="executive_report_mode_commit30",
    )
    mode_key = "Detailed report" if mode.startswith("Detailed") else "Executive summary"

    report_metadata = {
        "generated_on": pd.Timestamp.now().strftime("%d %b %Y"),
        "selected_year": int(selected_year),
        "prior_year": int(prior_year),
        "period_label": period_label,
        "prior_period_label": f"Same selected months · {prior_year}",
        "month_labels": ", ".join(month_labels),
        "categories": ", ".join(selected_categories),
        "commodities": ", ".join(selected_commodities),
        "market": selected_market,
        "flows": selected_global_flow_label,
        "flow_status": flow_status_label,
        "current_total_mn": float(current_total_mn),
        "prior_total_mn": float(prior_total_mn) if pd.notna(prior_total_mn) else None,
        "yoy_total": float(yoy_total) if pd.notna(yoy_total) else None,
        "record_count": int(len(current)),
        "report_cutoff": current["Date"].max().strftime("%Y-%m-%d") if not current.empty else None,
    }
    scope_fingerprint = hashlib.sha256(
        repr((trade_metadata_signature, tuple(selected_commodities), tuple(selected_categories),
              selected_market, selected_trade_flow, int(selected_year), tuple(months_present), mode_key)).encode("utf-8")
    ).hexdigest()

    status_cols = st.columns(3, gap="medium")
    status_cols[0].metric("DGCIS TRADE DATA", "Available", f"{len(current):,} current-period rows")
    status_cols[1].metric("WORLD BANK PRICES", "Optional", "Loaded when the processed file exists")
    status_cols[2].metric("PPAC CONTEXT", "Optional", "Consumption, LPG and state data when available")

    st.markdown("#### Included in the report")
    if mode_key == "Executive summary":
        st.markdown("- Executive summary and applied filter scope\n- Commodity and partner-market performance\n- Global crude-price and domestic petroleum context\n- Source and interpretation notes")
    else:
        st.markdown("- Executive summary and applied filter scope\n- Commodity performance and comparable movements\n- Partner-market performance and comparable movements\n- Crude benchmark history and latest price changes\n- PPAC monthly/annual consumption, LPG and state sales context\n- Automated observations, sources and methodology")

    generate_col, info_col = st.columns([1.1, 2.4], gap="large")
    with generate_col:
        generate_clicked = st.button(
            "Generate PDF report",
            type="primary",
            use_container_width=True,
            key="generate_executive_pdf_commit30",
        )
    with info_col:
        st.caption("PDF creation runs only after you click Generate. If a source is unavailable, its section is labelled as unavailable rather than filled with assumed values.")

    if generate_clicked:
        with st.spinner("Preparing filtered analysis and building your PDF report..."):
            price_frame = pd.DataFrame()
            if WORLD_BANK_PRICE_FILE.exists():
                try:
                    stat = WORLD_BANK_PRICE_FILE.stat()
                    price_frame = load_prepared_price_csv(
                        str(WORLD_BANK_PRICE_FILE), stat.st_mtime_ns, stat.st_size
                    )
                    price_frame = price_frame[
                        price_frame["Commodity"].isin([
                            "Crude oil, average", "Crude oil, Brent", "Crude oil, Dubai", "Crude oil, WTI"
                        ])
                    ].copy()
                except Exception as exc:
                    st.warning(f"World Bank price context could not be loaded: {exc}")
                    price_frame = pd.DataFrame()

            ppac_monthly_report = _load_optional_report_csv(PPAC_MONTHLY_FILE)
            ppac_annual_report = _load_optional_report_csv(PPAC_ANNUAL_FILE)
            ppac_lpg_report = _load_optional_report_csv(PPAC_LPG_FILE)
            ppac_state_report = _load_optional_report_csv(PPAC_STATE_ANNUAL_FILE)

            try:
                pdf_bytes = build_executive_trade_pdf(
                    current,
                    prior,
                    price_frame,
                    ppac_monthly_report,
                    ppac_annual_report,
                    ppac_lpg_report,
                    ppac_state_report,
                    report_metadata,
                    mode_key,
                )
                st.session_state["_executive_report_pdf_commit30"] = {
                    "scope": scope_fingerprint,
                    "mode": mode_key,
                    "bytes": pdf_bytes,
                    "filename": f"PetroTrade_{mode_key.replace(' ', '_')}_{selected_year}.pdf",
                }
                st.success("Your PDF report is ready.")
            except Exception as exc:
                st.error(f"The PDF report could not be generated: {exc}")

    cached_report = st.session_state.get("_executive_report_pdf_commit30")
    if cached_report and cached_report.get("scope") == scope_fingerprint:
        st.download_button(
            "Download PDF report",
            data=cached_report["bytes"],
            file_name=cached_report["filename"],
            mime="application/pdf",
            type="primary",
            use_container_width=True,
            key="download_executive_pdf_commit30",
        )
        st.caption(f"Prepared {cached_report['mode']} · {len(cached_report['bytes']):,} bytes. Changing the applied global filters requires generating a new report.")
    elif cached_report:
        st.info("The applied report filters have changed. Generate a fresh PDF to replace the previous report.")

# =============================================================================
# COMMIT 31: DATA QUALITY & VALIDATION CENTER
# =============================================================================
def _quality_check(check_rows, source, check, status, detail, affected=0):
    check_rows.append({
        "Source": source,
        "Check": check,
        "Status": status,
        "Affected records / cells": int(affected) if affected is not None else 0,
        "Details": str(detail),
    })


@st.cache_data(show_spinner=False, max_entries=8)
def _quality_audit_dgcis_bytes(payload, source_label):
    """Audit the raw, wide DGCIS CSV before parser transformations discard blanks."""
    checks = []
    info = {"Source": source_label, "Status": "Available", "Records": 0, "Coverage": "—", "Size (MB)": round(len(payload) / (1024 ** 2), 2)}
    try:
        raw = pd.read_csv(BytesIO(payload), low_memory=False)
        raw.columns = raw.columns.astype(str).str.strip()
        info["Records"] = len(raw)
        required = ["HS Code", "HS Description", "Country Name"]
        missing_columns = [column for column in required if column not in raw.columns]
        if missing_columns:
            _quality_check(checks, source_label, "Required columns", "Fail", "Missing: " + ", ".join(missing_columns), len(missing_columns))
            info["Status"] = "Schema issue"
            return checks, info
        _quality_check(checks, source_label, "Required columns", "Pass", "All required DGCIS identifier columns are present.")

        month_columns = [column for column in raw.columns if MONTH_RE.match(column)]
        if not month_columns:
            _quality_check(checks, source_label, "Monthly value columns", "Fail", "No columns matching Month-Year_USD_Mn were found.", 1)
            info["Status"] = "Schema issue"
            return checks, info
        _quality_check(checks, source_label, "Monthly value columns", "Pass", f"Found {len(month_columns)} monthly USD_Mn columns.")

        missing_ids = int(raw[required].isna().sum().sum())
        _quality_check(
            checks, source_label, "Missing identifiers",
            "Review" if missing_ids else "Pass",
            f"Missing cells across HS Code, HS Description and Country Name: {missing_ids:,}.", missing_ids,
        )

        hs_numeric = pd.to_numeric(raw["HS Code"], errors="coerce")
        invalid_hs = int(hs_numeric.isna().sum())
        _quality_check(
            checks, source_label, "Numeric HS codes",
            "Review" if invalid_hs else "Pass",
            f"Rows with blank or non-numeric HS Code: {invalid_hs:,}.", invalid_hs,
        )

        exact_duplicates = int(raw.duplicated().sum())
        _quality_check(
            checks, source_label, "Exact duplicate rows",
            "Review" if exact_duplicates else "Pass",
            f"Fully duplicated raw rows: {exact_duplicates:,}.", exact_duplicates,
        )
        pair_duplicates = int(raw.duplicated(subset=["HS Code", "Country Name"], keep=False).sum())
        _quality_check(
            checks, source_label, "Repeated HS-code / country pairs",
            "Review" if pair_duplicates else "Pass",
            f"Rows sharing an HS Code and Country Name combination: {pair_duplicates:,}. Review these as potential repeats; they are not automatically deleted.", pair_duplicates,
        )

        month_values = raw[month_columns].copy()
        text_values = month_values.astype(str).apply(lambda col: col.str.strip())
        blank_mask = month_values.isna() | text_values.isin(["", "nan", "None"])
        numeric_values = month_values.apply(
            lambda col: pd.to_numeric(col.astype(str).str.replace(",", "", regex=False).replace({"": np.nan, "nan": np.nan, "None": np.nan}), errors="coerce")
        )
        invalid_numeric = int((~blank_mask & numeric_values.isna()).sum().sum())
        missing_numeric = int(blank_mask.sum().sum())
        negative_values = int((numeric_values < 0).sum().sum())
        _quality_check(
            checks, source_label, "Unparseable monthly values",
            "Review" if invalid_numeric else "Pass",
            f"Non-blank monthly cells that could not be parsed as numbers: {invalid_numeric:,}.", invalid_numeric,
        )
        _quality_check(
            checks, source_label, "Blank monthly values",
            "Review" if missing_numeric else "Pass",
            f"Blank monthly value cells: {missing_numeric:,}. Blank cells are not treated as zero trade.", missing_numeric,
        )
        _quality_check(
            checks, source_label, "Negative trade values",
            "Review" if negative_values else "Pass",
            f"Negative monthly USD_Mn cells: {negative_values:,}. Check source conventions before interpreting them.", negative_values,
        )

        periods = []
        for column in month_columns:
            period_label = column.replace("_USD_Mn", "")
            period = pd.to_datetime(period_label, format="%B-%Y", errors="coerce")
            if pd.notna(period):
                periods.append(period.to_period("M"))
        unique_periods = sorted(set(periods))
        gap_count = 0
        if unique_periods:
            expected_periods = pd.period_range(unique_periods[0], unique_periods[-1], freq="M")
            gap_count = len(set(expected_periods) - set(unique_periods))
            info["Coverage"] = f"{unique_periods[0]} to {unique_periods[-1]} ({len(unique_periods)} months)"
        _quality_check(
            checks, source_label, "Monthly period continuity",
            "Review" if gap_count else "Pass",
            f"Missing month columns inside the first-to-last period range: {gap_count}.", gap_count,
        )
    except Exception as exc:
        info["Status"] = "Read error"
        _quality_check(checks, source_label, "File readability", "Fail", f"Could not audit source CSV: {exc}", 1)
    return checks, info


@st.cache_data(show_spinner=False, max_entries=24)
def _quality_read_processed_csv(file_path, modified_ns, file_size):
    return pd.read_csv(file_path, low_memory=False)


def _quality_audit_processed_frame(frame, source_label, required_columns, key_columns, numeric_column=None, date_column=None):
    checks = []
    missing_columns = [column for column in required_columns if column not in frame.columns]
    if missing_columns:
        _quality_check(checks, source_label, "Required schema", "Fail", "Missing columns: " + ", ".join(missing_columns), len(missing_columns))
        return checks
    _quality_check(checks, source_label, "Required schema", "Pass", "All expected columns are present.")

    missing_key_cells = int(frame[key_columns].isna().sum().sum())
    _quality_check(
        checks, source_label, "Missing key fields",
        "Review" if missing_key_cells else "Pass",
        f"Missing cells across key fields {', '.join(key_columns)}: {missing_key_cells:,}.", missing_key_cells,
    )
    duplicate_keys = int(frame.duplicated(subset=key_columns).sum())
    _quality_check(
        checks, source_label, "Duplicate observation keys",
        "Review" if duplicate_keys else "Pass",
        f"Repeated keys ({', '.join(key_columns)}): {duplicate_keys:,}.", duplicate_keys,
    )

    if numeric_column and numeric_column in frame.columns:
        numeric = pd.to_numeric(frame[numeric_column], errors="coerce")
        invalid = int((frame[numeric_column].notna() & numeric.isna()).sum())
        missing = int(frame[numeric_column].isna().sum())
        negative = int((numeric < 0).sum())
        _quality_check(
            checks, source_label, f"Numeric validity · {numeric_column}",
            "Review" if invalid or missing else "Pass",
            f"Unparseable: {invalid:,}; missing: {missing:,}.", invalid + missing,
        )
        _quality_check(
            checks, source_label, f"Non-negative values · {numeric_column}",
            "Review" if negative else "Pass",
            f"Negative values: {negative:,}. Verify against source definitions if present.", negative,
        )

    if date_column and date_column in frame.columns:
        parsed_dates = pd.to_datetime(frame[date_column], errors="coerce")
        invalid_dates = int(parsed_dates.isna().sum())
        _quality_check(
            checks, source_label, "Date parsing",
            "Review" if invalid_dates else "Pass",
            f"Missing or unparseable dates: {invalid_dates:,}.", invalid_dates,
        )
        valid_periods = parsed_dates.dropna().dt.to_period("M").drop_duplicates().sort_values()
        if len(valid_periods) > 1:
            expected = pd.period_range(valid_periods.iloc[0], valid_periods.iloc[-1], freq="M")
            gaps = len(set(expected) - set(valid_periods))
            _quality_check(
                checks, source_label, "Monthly coverage continuity",
                "Review" if gaps else "Pass",
                f"Missing calendar months across the dataset's overall coverage: {gaps}. This is a dataset-level check, not a requirement that every commodity has an observation each month.", gaps,
            )
    return checks


@st.fragment
def render_data_quality_center_fragment():
    section(
        "DATA GOVERNANCE / VALIDATION CENTER",
        "Can the underlying data be trusted for analysis?",
        "Review source availability, schema consistency, duplicate observations, missing values, numeric validity and reporting-period coverage across DGCIS, PPAC and World Bank data.",
    )
    st.markdown(
        "<div class='info-panel'><b>How to read this page:</b> checks identify records or cells that deserve review; they do not automatically alter source files. A warning is not necessarily an error—for example, some World Bank series begin later than others, and blank trade values are not assumed to be zero.</div>",
        unsafe_allow_html=True,
    )

    check_rows = []
    inventory_rows = []

    # Audit the actual raw DGCIS inputs before parsing and filtering.
    dg_sources = [
        ("Primary DGCIS source", base_bytes),
        ("Additional imports source", import_bytes),
        ("Additional exports source", export_bytes),
    ]
    for label, payload in dg_sources:
        if payload is None:
            inventory_rows.append({"Source": label, "Status": "Not connected", "Records": 0, "Coverage": "—", "Size (MB)": 0.0})
            continue
        source_checks, source_info = _quality_audit_dgcis_bytes(payload, label)
        check_rows.extend(source_checks)
        inventory_rows.append(source_info)

    # Audit all processed external sources using their own natural observation keys.
    processed_sources = [
        ("PPAC monthly consumption", PPAC_MONTHLY_FILE, ["Date", "Year", "MonthNum", "Product", "Quantity", "Unit"], ["Date", "Product"], "Quantity", "Date"),
        ("PPAC annual consumption", PPAC_ANNUAL_FILE, ["FinancialYear", "Product", "Consumption", "Unit"], ["FinancialYear", "Product"], "Consumption", None),
        ("PPAC LPG marketing", PPAC_LPG_FILE, ["FinancialYear", "Metric", "Value", "Unit"], ["FinancialYear", "Metric"], "Value", None),
        ("PPAC state product sales", PPAC_STATE_PRODUCT_FILE, ["FinancialYear", "State", "Product", "Sales_TMT", "Unit"], ["FinancialYear", "State", "Product"], "Sales_TMT", None),
        ("PPAC state annual sales", PPAC_STATE_ANNUAL_FILE, ["FinancialYear", "State", "Sales_TMT", "Unit"], ["FinancialYear", "State"], "Sales_TMT", None),
        ("World Bank monthly prices", WORLD_BANK_PRICE_FILE, ["Date", "Commodity", "Price", "Unit"], ["Date", "Commodity"], "Price", "Date"),
    ]

    for label, path, required, keys, numeric_col, date_col in processed_sources:
        relative_path = str(path.relative_to(PROJECT_DIR))
        if not path.exists():
            inventory_rows.append({"Source": label, "Status": "Not available", "Records": 0, "Coverage": "—", "Size (MB)": 0.0, "Path": relative_path})
            continue
        try:
            stat = path.stat()
            frame = _quality_read_processed_csv(str(path), stat.st_mtime_ns, stat.st_size)
            source_checks = _quality_audit_processed_frame(
                frame, label, required, keys, numeric_col, date_col
            )
            check_rows.extend(source_checks)
            coverage = "—"
            if date_col and date_col in frame.columns:
                dates = pd.to_datetime(frame[date_col], errors="coerce").dropna()
                if not dates.empty:
                    coverage = f"{dates.min():%Y-%m} to {dates.max():%Y-%m}"
            elif "FinancialYear" in frame.columns and frame["FinancialYear"].notna().any():
                fy = frame["FinancialYear"].dropna().astype(str)
                coverage = f"{fy.min()} to {fy.max()}"
            inventory_rows.append({
                "Source": label, "Status": "Available", "Records": len(frame),
                "Coverage": coverage, "Size (MB)": round(stat.st_size / (1024 ** 2), 2),
                "Path": relative_path,
            })
        except Exception as exc:
            inventory_rows.append({
                "Source": label, "Status": "Read error", "Records": 0,
                "Coverage": "—", "Size (MB)": round(path.stat().st_size / (1024 ** 2), 2),
                "Path": relative_path,
            })
            _quality_check(check_rows, label, "File readability", "Fail", str(exc), 1)

    # Also assess the parsed DGCIS dataset currently used by the dashboard.
    parsed_duplicates = int(data.duplicated().sum())
    parsed_negative = int((pd.to_numeric(data["Value_USD_Mn"], errors="coerce") < 0).sum())
    _quality_check(
        check_rows, "Parsed DGCIS records", "Exact duplicate parsed rows",
        "Review" if parsed_duplicates else "Pass",
        f"Fully duplicated parsed trade observations: {parsed_duplicates:,}.", parsed_duplicates,
    )
    _quality_check(
        check_rows, "Parsed DGCIS records", "Negative parsed trade values",
        "Review" if parsed_negative else "Pass",
        f"Negative parsed USD_Mn observations: {parsed_negative:,}.", parsed_negative,
    )
    missing_required_parsed = int(data[["HS Code", "HS Description", "Country Name", "Date", "Value_USD_Mn"]].isna().sum().sum())
    _quality_check(
        check_rows, "Parsed DGCIS records", "Missing required parsed fields",
        "Review" if missing_required_parsed else "Pass",
        f"Missing cells across HS identifiers, date and value: {missing_required_parsed:,}.", missing_required_parsed,
    )

    checks_df = pd.DataFrame(check_rows)
    inventory_df = pd.DataFrame(inventory_rows)
    pass_count = int((checks_df["Status"] == "Pass").sum()) if not checks_df.empty else 0
    review_count = int((checks_df["Status"] == "Review").sum()) if not checks_df.empty else 0
    fail_count = int((checks_df["Status"] == "Fail").sum()) if not checks_df.empty else 0
    available_count = int(inventory_df["Status"].isin(["Available"]).sum()) if not inventory_df.empty else 0
    not_available_count = int(inventory_df["Status"].isin(["Not available", "Not connected"]).sum()) if not inventory_df.empty else 0

    kpi_cols = st.columns(4, gap="medium")
    with kpi_cols[0]:
        kpi_card("SOURCES AVAILABLE", f"{available_count:,}", "Connected local source files", TEAL)
    with kpi_cols[1]:
        kpi_card("CHECKS PASSED", f"{pass_count:,}", "No issue detected by the check", GREEN)
    with kpi_cols[2]:
        kpi_card("NEEDS REVIEW", f"{review_count:,}", "Warnings requiring interpretation", "#F2B84B")
    with kpi_cols[3]:
        kpi_card("FAILED CHECKS", f"{fail_count:,}", "Schema or file-read failures", RED)

    st.markdown("#### Source inventory")
    st.dataframe(inventory_df, use_container_width=True, hide_index=True)
    if not_available_count:
        st.caption(f"{not_available_count} optional source file(s) are not connected. They are not counted as failed checks.")

    # COMMIT 39: MONTHLY REPORTING COVERAGE CALENDAR
    # Uses the full parsed DGCIS dataset, independent of the applied analysis filters.
    section(
        "REPORTING COVERAGE",
        "Which months are represented in the loaded DGCIS data?",
        "A month-by-month view of parsed trade observations. This helps spot gaps in the loaded time series before interpreting trends.",
    )
    coverage_year = pd.to_numeric(data["Year"], errors="coerce")
    coverage_month = pd.to_numeric(data["MonthNum"], errors="coerce")
    coverage_source = pd.DataFrame({
        "Year": coverage_year,
        "MonthNum": coverage_month,
    }).dropna()
    coverage_source = coverage_source[
        coverage_source["MonthNum"].between(1, 12)
    ].copy()

    if coverage_source.empty:
        st.info("No valid year/month observations are available for the coverage calendar.")
    else:
        coverage_source["Year"] = coverage_source["Year"].astype(int)
        coverage_source["MonthNum"] = coverage_source["MonthNum"].astype(int)
        monthly_coverage = (
            coverage_source.groupby(["Year", "MonthNum"], as_index=False)
            .size()
            .rename(columns={"size": "Loaded observations"})
            .sort_values(["Year", "MonthNum"])
        )
        coverage_years = sorted(monthly_coverage["Year"].unique().tolist())
        coverage_matrix = (
            monthly_coverage.pivot(
                index="Year", columns="MonthNum", values="Loaded observations"
            )
            .reindex(index=coverage_years, columns=list(range(1, 13)))
        )
        latest_coverage = monthly_coverage.iloc[-1]
        latest_coverage_label = pd.Timestamp(
            year=int(latest_coverage["Year"]),
            month=int(latest_coverage["MonthNum"]),
            day=1,
        ).strftime("%b %Y")

        coverage_kpis = st.columns(3, gap="medium")
        with coverage_kpis[0]:
            kpi_card(
                "YEARS REPRESENTED",
                f"{len(coverage_years):,}",
                f"{coverage_years[0]}–{coverage_years[-1]}",
                TEAL,
            )
        with coverage_kpis[1]:
            kpi_card(
                "MONTHS WITH DATA",
                f"{len(monthly_coverage):,}",
                "Distinct year/month periods found",
                GREEN,
            )
        with coverage_kpis[2]:
            kpi_card(
                "LATEST OBSERVED MONTH",
                latest_coverage_label,
                f"{int(latest_coverage['Loaded observations']):,} parsed rows",
                "#E0B15A",
            )

        month_labels = [
            pd.Timestamp(year=2000, month=month, day=1).strftime("%b")
            for month in range(1, 13)
        ]
        coverage_fig = go.Figure(
            data=go.Heatmap(
                z=coverage_matrix.to_numpy(dtype=float),
                x=month_labels,
                y=[str(year) for year in coverage_matrix.index],
                colorscale=[[0, "#E7EDF4"], [0.45, "#86A9D8"], [1, "#315F9B"]],
                colorbar={"title": "Rows", "thickness": 12},
                hovertemplate=(
                    "Year %{y}<br>Month %{x}<br>Loaded observations: %{z:,.0f}"
                    "<extra></extra>"
                ),
                xgap=3,
                ygap=3,
            )
        )
        coverage_fig.update_layout(
            xaxis_title="Reporting month",
            yaxis_title="Reporting year",
            height=max(300, min(560, 34 * len(coverage_years) + 120)),
            margin=dict(l=12, r=12, t=16, b=12),
        )
        render_chart(
            coverage_fig,
            "quality_reporting_coverage_heatmap_commit39",
            max(300, min(560, 34 * len(coverage_years) + 120)),
            legend=False,
        )

        coverage_export = monthly_coverage.copy()
        coverage_export["Month"] = coverage_export["MonthNum"].map(
            lambda month: pd.Timestamp(year=2000, month=int(month), day=1).strftime("%b")
        )
        coverage_export = coverage_export[
            ["Year", "Month", "MonthNum", "Loaded observations"]
        ]
        st.download_button(
            "Download monthly coverage · CSV",
            data=coverage_export.to_csv(index=False).encode("utf-8-sig"),
            file_name="petrotrade_monthly_reporting_coverage.csv",
            mime="text/csv",
            key="download_reporting_coverage_commit39",
        )
        st.caption(
            "The calendar counts parsed non-blank observation rows in the full loaded DGCIS dataset, not only the currently filtered view. "
            "A blank cell means no parsed observation is present for that month; it does not mean zero trade or prove that the source month was complete."
        )

        # COMMIT 40: REPORTING GAP DETECTOR
        # Only flags blank calendar months inside the observed dataset span.
        st.markdown("#### Missing reporting months")
        observed_periods = pd.PeriodIndex(
            [f"{int(row.Year)}-{int(row.MonthNum):02d}" for row in monthly_coverage.itertuples()],
            freq="M",
        ).sort_values()
        expected_periods = pd.period_range(
            start=observed_periods.min(),
            end=observed_periods.max(),
            freq="M",
        )
        missing_periods = expected_periods.difference(observed_periods)

        if len(missing_periods) == 0:
            st.success(
                "No calendar-month gaps were found between the first and last observed DGCIS months. "
                "This does not establish that every commodity or partner market reported in every month."
            )
        else:
            gap_export = pd.DataFrame({
                "Period": [str(period) for period in missing_periods],
                "Year": [int(period.year) for period in missing_periods],
                "Month": [period.to_timestamp().strftime("%b") for period in missing_periods],
                "MonthNum": [int(period.month) for period in missing_periods],
            })
            gap_metric_cols = st.columns([1, 2], gap="medium")
            with gap_metric_cols[0]:
                st.metric("MONTHS WITH NO PARSED ROWS", f"{len(gap_export):,}")
            with gap_metric_cols[1]:
                st.caption(
                    f"Detected within {observed_periods.min()} to {observed_periods.max()}. "
                    "Months before the first observation and after the last observation are not classified as gaps."
                )
            st.dataframe(
                gap_export,
                use_container_width=True,
                hide_index=True,
                height=min(320, max(120, 38 * len(gap_export) + 42)),
            )
            st.download_button(
                "Download reporting gaps · CSV",
                data=gap_export.to_csv(index=False).encode("utf-8-sig"),
                file_name="petrotrade_missing_reporting_months.csv",
                mime="text/csv",
                key="download_reporting_gaps_commit40",
            )
            st.caption(
                "A detected gap means no parsed DGCIS row exists for that calendar month in the loaded dataset. "
                "It is a review cue—not proof of zero trade, source non-publication, or a missing month for every individual commodity or market."
            )

    st.markdown("#### Validation results")
    if checks_df.empty:
        st.info("No validation checks could be run. Connect at least the primary DGCIS source.")
    else:
        status_filter = st.multiselect(
            "Filter checks by status",
            ["Fail", "Review", "Pass"],
            default=["Fail", "Review", "Pass"],
            key="quality_status_filter_commit31",
        )
        visible_checks = checks_df[checks_df["Status"].isin(status_filter)].copy()
        status_order = {"Fail": 0, "Review": 1, "Pass": 2}
        visible_checks["_order"] = visible_checks["Status"].map(status_order)
        visible_checks = visible_checks.sort_values(["_order", "Source", "Check"]).drop(columns="_order")
        st.dataframe(
            visible_checks,
            use_container_width=True,
            hide_index=True,
            height=min(620, max(220, 43 * len(visible_checks) + 42)),
            column_config={
                "Affected records / cells": st.column_config.NumberColumn(format="%d"),
            },
        )

        issue_rows = checks_df[checks_df["Status"].isin(["Review", "Fail"])]
        if issue_rows.empty:
            st.success("All executed checks passed. This is a validation snapshot, not a guarantee that every source value is correct.")
        else:
            st.warning(f"{len(issue_rows):,} check(s) need review. Inspect the details and compare them with the original source documentation before changing data.")

        report_payload = {
            "project": "PetroTrade Intelligence",
            "report_type": "Read-only data quality audit",
            "checks": checks_df.replace({np.nan: None}).to_dict(orient="records"),
            "source_inventory": inventory_df.replace({np.nan: None}).to_dict(orient="records"),
            "summary": {
                "sources_available": available_count,
                "checks_passed": pass_count,
                "checks_for_review": review_count,
                "checks_failed": fail_count,
            },
            "interpretation": "Checks flag potential data issues; they do not modify source records or establish the correctness of official data.",
        }
        export_cols = st.columns(2, gap="medium")
        with export_cols[0]:
            st.download_button(
                "Download validation results · CSV",
                data=checks_df.to_csv(index=False).encode("utf-8-sig"),
                file_name="petrotrade_data_quality_checks.csv",
                mime="text/csv",
                key="download_quality_checks_commit31",
                use_container_width=True,
            )
        with export_cols[1]:
            st.download_button(
                "Download audit report · JSON",
                data=json.dumps(report_payload, indent=2, default=str).encode("utf-8"),
                file_name="petrotrade_data_quality_report.json",
                mime="application/json",
                key="download_quality_json_commit31",
                use_container_width=True,
            )

    with st.expander("Validation rules and limitations", expanded=False):
        st.markdown(
            "- DGCIS is checked in its original wide CSV form as well as in the parsed long-form data used by the dashboard.\n"
            "- Repeated HS-code/country pairs are flagged as potential repeats; they are not automatically treated as duplicate errors.\n"
            "- Blank monthly values remain blank and are not assumed to be zero.\n"
            "- Processed PPAC and World Bank files are checked against their expected columns and natural observation keys.\n"
            "- Negative values are flagged for review, not automatically rejected, because source conventions must be checked.\n"
            "- Overall monthly coverage checks identify gaps across the dataset's date range. Not every commodity is required to have an observation in every month.\n"
            "- An unavailable optional dataset is shown in the inventory but does not count as a failed validation check.\n"
            "- This page is read-only. It does not clean, overwrite or modify any raw or processed source file."
        )


# =============================================================================
# PAGE 1: OVERVIEW
# =============================================================================
if page == "Overview":
    render_overview_fragment()
elif page == "Price Intelligence":
    render_price_intelligence_fragment()
elif page == "Domestic Fundamentals":
    render_domestic_fundamentals_fragment()
elif page == "Anomaly Monitor":
    render_anomaly_monitor_fragment()
elif page == "Commodity breakdown":
    render_commodity_breakdown_fragment()
elif page == "Commodity deep dive":
    render_commodity_deep_dive_fragment()
elif page == "Market opportunity matrix":
    render_market_opportunity_matrix_fragment()
elif page == "Concentration & risk":
    render_concentration_risk_fragment()
elif page == "Imports vs exports":
    render_imports_vs_exports_fragment()
elif page == "Partner markets":
    render_partner_markets_fragment()
elif page == "Executive Reports":
    render_executive_reports_fragment()
elif page == "Data Quality Center":
    render_data_quality_center_fragment()
else:
    render_data_methodology_fragment()

st.divider()
st.markdown(
    "<div class='panel-note'>PetroTrade Intelligence · DGCIS CSV supplied for this project. Commodity groups are derived from HS chapters. The app preserves the distinction between imported, exported, and unverified trade-flow data. Apply global filters to update the workspace; page-level controls refresh their own analysis section. Hover over charts for values; use each chart's modebar to zoom, pan, or download the image.</div>",
    unsafe_allow_html=True,
)
