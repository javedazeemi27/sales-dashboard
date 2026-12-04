"""Look and feel: dark theme in Pak Qatar style colours.

All colours live here, so changing the brand colours is a one-place edit
(plus the [theme] block in .streamlit/config.toml).
"""
import plotly.graph_objects as go
import plotly.io as pio
import streamlit as st

GREEN = "#0E9F6E"       # primary
GREEN_DARK = "#0B6B4A"
MAROON = "#9B1B42"      # accent
GOLD = "#D4A63A"        # highlight
BG = "#0B1411"
CARD = "#13201B"
BORDER = "#1F3A30"
TEXT = "#E8F1EC"
MUTED = "#93A89D"
SERIES = [GREEN, GOLD, MAROON, "#4FB3D9", "#B07CC6", "#7FCF9F", "#E07B5F"]

# Plotly charts follow the same theme
pio.templates["pq_dark"] = go.layout.Template(layout=dict(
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
pio.templates.default = "plotly_dark+pq_dark"

CSS = f"""
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&display=swap');
html, body, [class*="css"], .stApp {{ font-family: 'Inter', 'Segoe UI', sans-serif; }}
.stApp {{ background: radial-gradient(1200px 600px at 100% -10%, #12352A 0%, {BG} 55%); }}
.block-container {{ padding-top: 1.6rem; padding-bottom: 3rem; max-width: 1500px; }}
header[data-testid="stHeader"] {{ background: transparent; }}

/* sidebar */
section[data-testid="stSidebar"] {{
  background: linear-gradient(180deg, #0F2A21 0%, #0A1512 100%);
  border-right: 1px solid {BORDER};
}}
.brand {{ display:flex; align-items:center; gap:.7rem; padding:.3rem 0 1.1rem 0;
  border-bottom:1px solid {BORDER}; margin-bottom:1rem; }}
.brand .logo {{ width:42px; height:42px; border-radius:12px; display:flex; align-items:center;
  justify-content:center; font-weight:700; color:white; font-size:1rem;
  background: linear-gradient(135deg, {GREEN} 0%, {GREEN_DARK} 60%, {MAROON} 100%);
  box-shadow: 0 4px 14px rgba(14,159,110,.35); }}
.brand .name {{ font-weight:700; font-size:1.05rem; color:{TEXT}; line-height:1.15; }}
.brand .sub {{ font-size:.75rem; color:{MUTED}; }}

/* sidebar navigation (radio styled as menu) */
section[data-testid="stSidebar"] div[data-testid="stRadio"],
section[data-testid="stSidebar"] div[data-testid="stRadioGroup"] {{ width:100%; }}
section[data-testid="stSidebar"] div[role="radiogroup"] {{ gap:.25rem; width:100%; display:flex; flex-direction:column; }}
section[data-testid="stSidebar"] div[role="radiogroup"] label {{
  width:100% !important; display:flex; box-sizing:border-box; padding:.6rem .8rem; border-radius:10px; margin:0;
  border:1px solid transparent; transition: all .15s ease; cursor:pointer;
}}
section[data-testid="stSidebar"] div[role="radiogroup"] label:hover {{ background:#16302A; }}
section[data-testid="stSidebar"] div[role="radiogroup"] label[data-selected="true"],
section[data-testid="stSidebar"] div[role="radiogroup"] label:has(input:checked) {{
  background: linear-gradient(90deg, rgba(14,159,110,.25), rgba(14,159,110,.05));
  border:1px solid rgba(14,159,110,.45);
}}
section[data-testid="stSidebar"] div[role="radiogroup"] label > div > div:not([data-testid="stMarkdownContainer"]) {{ display:none; }}
section[data-testid="stSidebar"] div[role="radiogroup"] label p {{ font-size:.95rem; font-weight:500; }}

/* page header */
.page-head {{ display:flex; justify-content:space-between; align-items:flex-end; gap:1rem;
  padding:1.1rem 1.4rem; border-radius:16px; margin-bottom:1.2rem;
  background: linear-gradient(120deg, rgba(14,159,110,.22) 0%, rgba(19,32,27,.9) 55%, rgba(155,27,66,.22) 100%);
  border:1px solid {BORDER}; }}
.page-head h1 {{ font-size:1.55rem; margin:0; padding:0; color:{TEXT}; font-weight:700; }}
.page-head .sub {{ color:{MUTED}; font-size:.9rem; margin-top:.2rem; }}
.page-head .chip {{ background:rgba(212,166,58,.15); color:{GOLD}; border:1px solid rgba(212,166,58,.4);
  padding:.35rem .75rem; border-radius:999px; font-size:.82rem; font-weight:600; white-space:nowrap; }}

/* KPI cards */
div[data-testid="stMetric"] {{
  background: {CARD}; border:1px solid {BORDER}; border-radius:14px;
  padding:.9rem 1rem; border-left:4px solid {GREEN};
  box-shadow: 0 2px 10px rgba(0,0,0,.25);
}}
div[data-testid="stMetric"] label p {{ color:{MUTED}; font-size:.8rem; font-weight:500;
  text-transform:uppercase; letter-spacing:.03em; }}
div[data-testid="stMetricValue"] {{ font-size:1.4rem; font-weight:700; color:{TEXT}; }}

/* section titles */
.section {{ font-size:1.05rem; font-weight:600; color:{TEXT}; margin:1.3rem 0 .6rem 0;
  padding-left:.6rem; border-left:3px solid {GOLD}; }}

/* containers / charts / tables */
div[data-testid="stPlotlyChart"], div[data-testid="stDataFrame"] {{
  background:{CARD}; border:1px solid {BORDER}; border-radius:14px; padding:.4rem; }}
div[data-testid="stVerticalBlockBorderWrapper"] {{ border-radius:14px; }}

/* tabs */
.stTabs [role="tablist"] {{ gap:.35rem; border-bottom:1px solid {BORDER}; }}
.stTabs [role="tab"] {{ background:{CARD}; border:1px solid {BORDER}; border-bottom:none;
  border-radius:10px 10px 0 0; padding:.45rem 1rem; }}
.stTabs [role="tab"][data-selected="true"] {{ background:rgba(14,159,110,.2); border-color:rgba(14,159,110,.5); }}

/* buttons */
.stButton > button, .stDownloadButton > button {{ border-radius:10px; font-weight:600;
  border:1px solid {BORDER}; transition: all .15s ease; }}
.stDownloadButton > button {{ background:{CARD}; }}
.stDownloadButton > button:hover, .stButton > button:hover {{ border-color:{GREEN}; color:{GREEN}; }}
.stButton > button[kind="primary"] {{ background: linear-gradient(90deg, {GREEN}, {GREEN_DARK}); border:none; color:white; }}

/* upload boxes */
.up-card {{ background:{CARD}; border:1px solid {BORDER}; border-radius:14px; padding:1rem 1.1rem .4rem;
  border-top:4px solid {GREEN}; min-height:120px; }}
.up-card.c2 {{ border-top-color:{GOLD}; }}
.up-card.c3 {{ border-top-color:{MAROON}; }}
.up-card .n {{ font-size:.75rem; color:{MUTED}; text-transform:uppercase; letter-spacing:.05em; }}
.up-card .t {{ font-weight:700; font-size:1.05rem; margin:.15rem 0 .3rem 0; }}
.up-card .h {{ color:{MUTED}; font-size:.85rem; }}
div[data-testid="stFileUploaderDropzone"] {{ background:#0F1B17; border:1.5px dashed {BORDER}; border-radius:12px; }}

/* login */
.login-wrap {{ text-align:center; margin:6vh 0 1.2rem 0; }}
.login-wrap .logo {{ width:68px; height:68px; margin:0 auto .8rem auto; border-radius:18px;
  display:flex; align-items:center; justify-content:center; font-weight:700; font-size:1.5rem; color:white;
  background: linear-gradient(135deg, {GREEN} 0%, {GREEN_DARK} 60%, {MAROON} 100%);
  box-shadow: 0 8px 28px rgba(14,159,110,.35); }}
.login-wrap h1 {{ font-size:1.7rem; margin:0; }}
.login-wrap p {{ color:{MUTED}; }}

div[data-testid="stAlert"] {{ border-radius:12px; }}
#MainMenu, footer {{ visibility:hidden; }}
</style>
"""


def apply():
    st.markdown(CSS, unsafe_allow_html=True)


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
