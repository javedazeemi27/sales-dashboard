"""Look and feel: a dark style and three light styles in Pak Qatar colours.

Pick the style with UI_STYLE (environment variable or .streamlit/secrets.toml):
mint (default), classic, ivory or dark. Keep the [theme] block in .streamlit/config.toml
in step with it (that colours the built-in inputs).
"""
import os

import plotly.graph_objects as go
import plotly.io as pio
import streamlit as st


def _rgb(h):
    h = h.lstrip("#")
    return ",".join(str(int(h[i:i + 2], 16)) for i in (0, 2, 4))


STYLES = {
    # dark: deep green background
    "dark": dict(dark=True, primary="#0E9F6E", primary_dark="#0B6B4A", accent="#9B1B42", gold="#D4A63A",
                 bg="#0B1411", card="#13201B", border="#1F3A30", text="#E8F1EC", muted="#93A89D",
                 app_bg="radial-gradient(1200px 600px at 100% -10%, #12352A 0%, #0B1411 55%)",
                 sidebar_bg="linear-gradient(180deg, #0F2A21 0%, #0A1512 100%)", side_border="#1F3A30",
                 side_text="#E8F1EC", side_muted="#93A89D", hover="#16302A", drop="#0F1B17",
                 head_bg="linear-gradient(120deg, rgba(14,159,110,.22) 0%, #13201B 55%, rgba(155,27,66,.22) 100%)",
                 head_text="#E8F1EC", head_muted="#93A89D", chip_bg="rgba(212,166,58,.15)", chip_text="#D4A63A",
                 shadow="0 2px 10px rgba(0,0,0,.25)"),
    # 1. Classic White: white cards on light grey, green sidebar
    "classic": dict(dark=False, primary="#0B7A4B", primary_dark="#075C38", accent="#8E1B3E", gold="#B8860B",
                    bg="#F4F6F5", card="#FFFFFF", border="#E1E7E4", text="#1C2B24", muted="#5F6F67",
                    app_bg="#F4F6F5",
                    sidebar_bg="linear-gradient(180deg, #0B5E3B 0%, #08442B 100%)", side_border="rgba(255,255,255,.15)",
                    side_text="#FFFFFF", side_muted="#BFD8CB", hover="rgba(255,255,255,.08)", drop="#F8FAF9",
                    head_bg="#FFFFFF", head_text="#0B3D27", head_muted="#5F6F67",
                    chip_bg="#FFF6DF", chip_text="#8A6408",
                    side_sel="rgba(255,255,255,.16)", side_sel_border="rgba(255,255,255,.35)", shadow="0 1px 3px rgba(16,24,40,.08)"),
    # 2. Fresh Mint: soft mint page, solid green header banner, white sidebar
    "mint": dict(dark=False, primary="#0E9F6E", primary_dark="#0B7A55", accent="#A3254C", gold="#C99A2E",
                 bg="#EEF6F1", card="#FFFFFF", border="#D5E6DC", text="#17302A", muted="#5A7368",
                 app_bg="linear-gradient(180deg, #EAF5EF 0%, #F6FAF8 100%)",
                 sidebar_bg="#FFFFFF", side_border="#D5E6DC",
                 side_text="#17302A", side_muted="#5A7368", hover="#EEF6F1", drop="#F6FAF8",
                 head_bg="linear-gradient(110deg, #0B7A55 0%, #0E9F6E 70%, #3BB98A 100%)",
                 head_text="#FFFFFF", head_muted="#DDF3E8",
                 chip_bg="rgba(255,255,255,.18)", chip_text="#FFFFFF", shadow="0 4px 14px rgba(14,159,110,.10)"),
    # 3. Executive Ivory: warm ivory, maroon accents, gold lines
    "ivory": dict(dark=False, primary="#7A1F3D", primary_dark="#5C1530", accent="#0B6B4A", gold="#B8892B",
                  bg="#FAF7F2", card="#FFFFFF", border="#E9E1D4", text="#2B2221", muted="#7A6C63",
                  app_bg="#FAF7F2",
                  sidebar_bg="#F3EDE3", side_border="#E2D8C8",
                  side_text="#2B2221", side_muted="#7A6C63", hover="#EBE3D5", drop="#FCFAF6",
                  head_bg="linear-gradient(110deg, #FFFFFF 0%, #FFFFFF 60%, #F6EBDD 100%)",
                  head_text="#5C1530", head_muted="#7A6C63",
                  chip_bg="#7A1F3D", chip_text="#FFFFFF", shadow="0 1px 4px rgba(60,40,20,.08)"),
}


def _style_name():
    try:
        name = st.secrets.get("UI_STYLE", "")
    except Exception:
        name = ""
    name = (os.environ.get("UI_STYLE") or name or "mint").strip().lower()
    return name if name in STYLES else "mint"


STYLE = _style_name()
P = dict(STYLES[STYLE])
P.update(pr=f"rgba({_rgb(P['primary'])},", gr=f"rgba({_rgb(P['gold'])},", ar=f"rgba({_rgb(P['accent'])},")

GREEN, GREEN_DARK, MAROON, GOLD = P["primary"], P["primary_dark"], P["accent"], P["gold"]
TEXT, MUTED, CARD, BORDER = P["text"], P["muted"], P["card"], P["border"]
SERIES = [GREEN, GOLD, MAROON, "#4FB3D9", "#B07CC6", "#7FCF9F", "#E07B5F"]

# Plotly charts follow the same theme
pio.templates["pq"] = go.layout.Template(layout=dict(
    paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
    font=dict(color=TEXT, family="Inter, Segoe UI, sans-serif"),
    colorway=SERIES,
    title=dict(font=dict(size=15, color=TEXT), x=0, xanchor="left"),
    xaxis=dict(gridcolor=BORDER, linecolor=BORDER, zerolinecolor=BORDER),
    yaxis=dict(gridcolor=BORDER, linecolor=BORDER, zerolinecolor=BORDER),
    legend=dict(orientation="h", y=1.08, x=1, xanchor="right", title_text=""),
    margin=dict(l=10, r=10, t=60, b=10),
    hoverlabel=dict(bgcolor=CARD, bordercolor=GREEN, font_color=TEXT),
))
pio.templates.default = ("plotly_dark" if P["dark"] else "plotly_white") + "+pq"

def _css(P):
    return f"""
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&display=swap');
html, body, [class*="css"], .stApp {{ font-family: 'Inter', 'Segoe UI', sans-serif; }}
.stApp {{ background: {P['app_bg']}; }}
.block-container {{ padding-top: 1.6rem; padding-bottom: 3rem; max-width: 1500px; }}
header[data-testid="stHeader"] {{ background: transparent; }}

/* sidebar */
section[data-testid="stSidebar"] {{
  background: {P['sidebar_bg']};
  border-right: 1px solid {P['side_border']};
}}
.brand {{ display:flex; align-items:center; gap:.7rem; padding:.3rem 0 1.1rem 0;
  border-bottom:1px solid {P['side_border']}; margin-bottom:1rem; }}
.brand .logo {{ width:42px; height:42px; border-radius:12px; display:flex; align-items:center;
  justify-content:center; font-weight:700; color:white; font-size:1rem;
  background: linear-gradient(135deg, {P['primary']} 0%, {P['primary_dark']} 60%, {P['accent']} 100%);
  box-shadow: 0 4px 14px {P['pr']}.35); }}
.brand .name {{ font-weight:700; font-size:1.05rem; color:{P['side_text']}; line-height:1.15; }}
.brand .sub {{ font-size:.75rem; color:{P['side_muted']}; }}
section[data-testid="stSidebar"] p, section[data-testid="stSidebar"] span {{ color:{P['side_text']}; }}
section[data-testid="stSidebar"] [data-testid="stCaptionContainer"] p {{ color:{P['side_muted']}; }}

/* sidebar navigation (radio styled as menu) */
section[data-testid="stSidebar"] div[data-testid="stRadio"],
section[data-testid="stSidebar"] div[data-testid="stRadioGroup"] {{ width:100%; }}
section[data-testid="stSidebar"] div[role="radiogroup"] {{ gap:.25rem; width:100%; display:flex; flex-direction:column; }}
section[data-testid="stSidebar"] div[role="radiogroup"] label {{
  width:100% !important; display:flex; box-sizing:border-box; padding:.6rem .8rem; border-radius:10px; margin:0;
  border:1px solid transparent; transition: all .15s ease; cursor:pointer;
}}
section[data-testid="stSidebar"] div[role="radiogroup"] label:hover {{ background:{P['hover']}; }}
section[data-testid="stSidebar"] div[role="radiogroup"] label[data-selected="true"],
section[data-testid="stSidebar"] div[role="radiogroup"] label:has(input:checked) {{
  background: {P.get('side_sel') or "linear-gradient(90deg, " + P['pr'] + ".25), " + P['pr'] + ".05))"};
  border:1px solid {P.get('side_sel_border') or P['pr'] + ".45)"};
}}
section[data-testid="stSidebar"] div[role="radiogroup"] label > div > div:not([data-testid="stMarkdownContainer"]) {{ display:none; }}
section[data-testid="stSidebar"] div[role="radiogroup"] label p {{ font-size:.95rem; font-weight:500; }}

section[data-testid="stSidebar"] .stButton > button {{ background:transparent; border:1px solid {P['side_border']}; }}
section[data-testid="stSidebar"] .stButton > button:hover {{ border-color:{P['gold']}; }}
section[data-testid="stSidebar"] .stButton > button:hover p {{ color:{P['gold']}; }}

/* page header */
.page-head {{ display:flex; justify-content:space-between; align-items:flex-end; gap:1rem;
  padding:1.1rem 1.4rem; border-radius:16px; margin-bottom:1.2rem;
  background: {P['head_bg']};
  border:1px solid {P['border']}; }}
.page-head h1 {{ font-size:1.55rem; margin:0; padding:0; color:{P['head_text']}; font-weight:700; }}
.page-head .sub {{ color:{P['head_muted']}; font-size:.9rem; margin-top:.2rem; }}
.page-head .chip {{ background:{P['chip_bg']}; color:{P['chip_text']}; border:1px solid {P['gr']}.55);
  padding:.35rem .75rem; border-radius:999px; font-size:.82rem; font-weight:600; white-space:nowrap; }}

/* KPI cards */
div[data-testid="stMetric"] {{
  background: {P['card']}; border:1px solid {P['border']}; border-radius:14px;
  padding:.9rem 1rem; border-left:4px solid {P['primary']};
  box-shadow: {P['shadow']};
}}
div[data-testid="stMetric"] label p {{ color:{P['muted']}; font-size:.8rem; font-weight:500;
  text-transform:uppercase; letter-spacing:.03em; }}
div[data-testid="stMetricValue"] {{ font-size:1.4rem; font-weight:700; color:{P['text']}; }}

/* section titles */
.section {{ font-size:1.05rem; font-weight:600; color:{P['text']}; margin:1.3rem 0 .6rem 0;
  padding-left:.6rem; border-left:3px solid {P['gold']}; }}

/* containers / charts / tables */
div[data-testid="stPlotlyChart"], div[data-testid="stDataFrame"] {{
  background:{P['card']}; border:1px solid {P['border']}; border-radius:14px; padding:.4rem; }}
div[data-testid="stVerticalBlockBorderWrapper"] {{ border-radius:14px; }}

/* tabs */
.stTabs [role="tablist"] {{ gap:.35rem; border-bottom:1px solid {P['border']}; }}
.stTabs [role="tab"] {{ background:{P['card']}; border:1px solid {P['border']}; border-bottom:none;
  border-radius:10px 10px 0 0; padding:.45rem 1rem; }}
.stTabs [role="tab"][data-selected="true"] {{ background:{P['pr']}.2); border-color:{P['pr']}.5); }}

/* buttons */
.stButton > button, .stDownloadButton > button {{ border-radius:10px; font-weight:600;
  border:1px solid {P['border']}; transition: all .15s ease; }}
.stDownloadButton > button {{ background:{P['card']}; }}
.stDownloadButton > button:hover, .stButton > button:hover {{ border-color:{P['primary']}; color:{P['primary']}; }}
.stButton > button[kind="primary"] {{ background: linear-gradient(90deg, {P['primary']}, {P['primary_dark']}); border:none; color:white; }}

/* upload boxes */
.up-card {{ background:{P['card']}; border:1px solid {P['border']}; border-radius:14px; padding:1rem 1.1rem .4rem;
  border-top:4px solid {P['primary']}; min-height:120px; }}
.up-card.c2 {{ border-top-color:{P['gold']}; }}
.up-card.c3 {{ border-top-color:{P['accent']}; }}
.up-card .n {{ font-size:.75rem; color:{P['muted']}; text-transform:uppercase; letter-spacing:.05em; }}
.up-card .t {{ font-weight:700; font-size:1.05rem; margin:.15rem 0 .3rem 0; }}
.up-card .h {{ color:{P['muted']}; font-size:.85rem; }}
div[data-testid="stFileUploaderDropzone"] {{ background:{P['drop']}; border:1.5px dashed {P['border']}; border-radius:12px; }}

/* login */
.login-wrap {{ text-align:center; margin:6vh 0 1.2rem 0; }}
.login-wrap .logo {{ width:68px; height:68px; margin:0 auto .8rem auto; border-radius:18px;
  display:flex; align-items:center; justify-content:center; font-weight:700; font-size:1.5rem; color:white;
  background: linear-gradient(135deg, {P['primary']} 0%, {P['primary_dark']} 60%, {P['accent']} 100%);
  box-shadow: 0 8px 28px {P['pr']}.35); }}
.login-wrap h1 {{ font-size:1.7rem; margin:0; }}
.login-wrap p {{ color:{P['muted']}; }}

div[data-testid="stAlert"] {{ border-radius:12px; }}
#MainMenu, footer {{ visibility:hidden; }}
</style>
"""


def apply():
    st.markdown(_css(P), unsafe_allow_html=True)


def brand():
    st.markdown('<div class="brand"><div class="logo">PQ</div><div>'
                '<div class="name">Sales Dashboard</div>'
                '<div class="sub">Pak Qatar · South Region</div></div></div>', unsafe_allow_html=True)


def header(title, sub="", chip=""):
    chip_html = f'<div class="chip">📅 {chip}</div>' if chip else ""
    st.markdown(f'<div class="page-head"><div><h1>{title}</h1><div class="sub">{sub}</div></div>'
                f'{chip_html}</div>', unsafe_allow_html=True)


def section(text):
    st.markdown(f'<div class="section">{text}</div>', unsafe_allow_html=True)


def login_head():
    st.markdown('<div class="login-wrap"><div class="logo">PQ</div><h1>Sales Dashboard</h1>'
                '<p>Karachi 1, 2, 3 and Hyderabad</p></div>', unsafe_allow_html=True)


def kpis(items, per_row=5):
    """KPI cards, per_row in each row (label, value)."""
    for i in range(0, len(items), per_row):
        cols = st.columns(per_row)
        for col, (label, value) in zip(cols, items[i:i + per_row]):
            col.metric(label, value)
