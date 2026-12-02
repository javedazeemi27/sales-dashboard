"""Sales Dashboard web app.

Run:  streamlit run app.py
Password: set APP_PASSWORD as an environment variable or in .streamlit/secrets.toml
"""
import os
import hmac
import shutil
import tempfile
from pathlib import Path

import pandas as pd
import plotly.express as px
import streamlit as st

import combine as C
import parsers as P
import reports as R

DATA = Path(os.environ.get("DATA_DIR", Path(__file__).parent / "data"))
UPLOADS = DATA / "uploads"
AGENCY_DIR = DATA / "agency_latest"
for d in (UPLOADS, AGENCY_DIR):
    d.mkdir(parents=True, exist_ok=True)

st.set_page_config(page_title="Sales Dashboard", page_icon="📊", layout="wide")


# ------------------------------------------------------------------ login
def password():
    try:
        pw = st.secrets["APP_PASSWORD"]
    except Exception:
        pw = os.environ.get("APP_PASSWORD", "")
    return str(pw).strip().strip('"\'“”‘’').strip()


def login():
    if st.session_state.get("ok"):
        return True
    st.title("📊 Sales Dashboard")
    pw = st.text_input("Password", type="password")
    if st.button("Login"):
        if password() and hmac.compare_digest(pw.strip(), password()):
            st.session_state.ok = True
            st.rerun()
        st.error("Wrong password")
    if not password():
        st.warning("No APP_PASSWORD is set on the server yet.")
    return False


if not login():
    st.stop()


# ------------------------------------------------------------------ data
def report_dates():
    dates = [p.name for p in UPLOADS.iterdir() if p.is_dir() and any(p.glob("*.pdf"))]
    return sorted(dates, key=lambda d: pd.to_datetime(d, format="%d-%b-%Y"), reverse=True)


@st.cache_data(show_spinner="Reading reports...")
def load(as_on, stamp):
    paths = sorted(str(p) for p in (UPLOADS / as_on).glob("*.pdf"))
    if not any("agency" in Path(p).name.lower() for p in paths):
        paths += sorted(str(p) for p in AGENCY_DIR.glob("*.pdf"))
    return C.build(paths)


def stamp(as_on):
    return max((p.stat().st_mtime for p in (UPLOADS / as_on).glob("*.pdf")), default=0)


# ------------------------------------------------------------------ upload page
UPLOAD_SLOTS = [
    ("agency", "1. Agency Structure reports", "K1, K2, K3 and Hyderabad. Upload when the team changes; the last upload is kept."),
    ("retention", "2. MBS Business Retention reports", "Manager wise (010307) and Consultant wise (010308)."),
    ("product", "3. Product Wise Business reports", "Manager wise and Consultant wise."),
]


def upload_page():
    st.header("Upload daily reports")
    files = {}
    cols = st.columns(3)
    for col, (kind, title, help_) in zip(cols, UPLOAD_SLOTS):
        with col:
            st.subheader(title)
            st.caption(help_)
            files[kind] = st.file_uploader(title, type="pdf", accept_multiple_files=True,
                                           key=f"up_{kind}", label_visibility="collapsed")
    if not st.button("Process reports", type="primary"):
        return
    tmp = Path(tempfile.mkdtemp())
    saved, errors, as_on = [], [], None
    for kind, fs in files.items():
        for f in fs or []:
            path = tmp / f.name
            path.write_bytes(f.getvalue())
            try:
                found, level = P.detect_type(path)
                if found != kind:
                    errors.append(f"**{f.name}** looks like a {found} report, not {kind}. Please use the right box.")
                    continue
                _, _, df = P.parse_any(path)
                if df.empty:
                    errors.append(f"**{f.name}**: no rows found.")
                    continue
                as_on = as_on or (df["as_on"].iloc[0] if "as_on" in df else None)
                saved.append((kind, level, path, len(df)))
            except Exception as e:  # noqa: BLE001 - show any parsing problem to the user
                errors.append(f"**{f.name}**: could not read ({e}).")
    for e in errors:
        st.error(e)
    if not saved:
        st.warning("Nothing was saved.")
        return
    if as_on is None:
        st.error("Upload at least one Retention or Product report so the report date is known.")
        return
    day = UPLOADS / as_on
    day.mkdir(exist_ok=True)
    if any(k == "agency" for k, *_ in saved):
        for old in AGENCY_DIR.glob("*.pdf"):
            old.unlink()
    for kind, level, path, n in saved:
        name = f"{kind}_{level or ''}_{path.name}".replace("__", "_")
        shutil.copy(path, day / name)
        if kind == "agency":
            shutil.copy(path, AGENCY_DIR / path.name)
        st.success(f"{path.name}: {kind} {level or ''} report, {n} rows")
    st.cache_data.clear()
    st.info(f"Saved for **{as_on}**. Open the Dashboard to see it.")


# ------------------------------------------------------------------ dashboard
def apply_filters(data, region, branch, manager):
    def f(df):
        if region != "All":
            df = df[df["region"] == region]
        if branch != "All":
            df = df[df["branch"] == branch]
        if manager != "All":
            in_team = (df["manager_name"] == manager) | (df["agent_name"] == manager)
            for c in C.LINE_COLS:
                in_team |= df[c] == manager
            df = df[in_team]
        return df
    return {**data, "producers": f(data["producers"]), "managers": f(data["managers"])}


def money(v):
    return f"{v/1e6:,.1f} M" if abs(v) >= 1e6 else f"{v:,.0f}"


def dashboard_page():
    dates = report_dates()
    if not dates:
        st.info("No reports uploaded yet. Go to **Upload** first.")
        return
    top = st.columns([1, 1, 1, 1])
    as_on = top[0].selectbox("Report date", dates)
    data = load(as_on, stamp(as_on))
    p = data["producers"]
    regions = ["All"] + [r for r in P.REGIONS if r in set(p["region"])]
    region = top[1].selectbox("Region", regions)
    pr = p if region == "All" else p[p["region"] == region]
    branch = top[2].selectbox("Branch", ["All"] + sorted(pr["branch"].dropna().unique()))
    pb = pr if branch == "All" else pr[pr["branch"] == branch]
    mgr_names = sorted(set(pb["manager_name"].dropna()) |
                       set(data["managers"].query("region in @pb.region.unique()")["agent_name"]))
    manager = top[3].selectbox("Manager / Team", ["All"] + mgr_names)

    fd = apply_filters(data, region, branch, manager)
    fp = fd["producers"]
    if fp.empty and fd["managers"].empty:
        st.warning("No data for this selection.")
        return

    k = st.columns(6)
    k[0].metric("Producers", f"{len(fp):,}", f"{int((fp.ytd_new_business > 0).sum())} active YTD", delta_color="off")
    k[1].metric("MTD New Business", money(fp.mtd_new_business.sum()))
    k[2].metric("YTD New Business", money(fp.ytd_new_business.sum()))
    k[3].metric("YTD Withdrawal", money(fp.ytd_withdrawal.sum()))
    k[4].metric("YTD Inc/(Dec)", money(fp.ytd_increase.sum()))
    k[5].metric("Avg AUM Monthly", money(fp.avg_aum_monthly.sum()))

    tables = R.build_tables(fd)
    c1, c2 = st.columns(2)
    group = "branch" if region != "All" or branch != "All" else "region"
    g = fp.groupby(group)[["ytd_new_business", "ytd_withdrawal"]].sum().reset_index()
    g = g.melt(group, var_name="Measure", value_name="Amount")
    g["Measure"] = g["Measure"].map({"ytd_new_business": "YTD New Business", "ytd_withdrawal": "YTD Withdrawal"})
    c1.plotly_chart(px.bar(g, x=group, y="Amount", color="Measure", barmode="group",
                           title=f"YTD business by {group}", labels={group: ""}),
                    use_container_width=True)
    prod = pd.DataFrame({"Product": P.PRODUCTS,
                         "Contribution": [fp[f"ytd_{x.lower()}_contribution"].sum() for x in P.PRODUCTS]})
    c2.plotly_chart(px.bar(prod, x="Product", y="Contribution", title="YTD contribution by product"),
                    use_container_width=True)

    # downloads
    label = "_".join(x.replace(" ", "") for x in (region, branch, manager) if x != "All") or "All"
    base = f"Sales_Report_{as_on}_{label}"
    tmp = Path(tempfile.mkdtemp())
    d1, d2, _ = st.columns([1, 1, 4])
    xlsx = R.to_excel(tables, as_on, str(tmp / f"{base}.xlsx"))
    d1.download_button("⬇️ Download Excel", Path(xlsx).read_bytes(), f"{base}.xlsx", use_container_width=True)
    pdf = R.to_pdf(tables, as_on, str(tmp / f"{base}.pdf"))
    d2.download_button("⬇️ Download PDF", Path(pdf).read_bytes(), f"{base}.pdf", use_container_width=True)

    for tab, (name, df) in zip(st.tabs(list(tables)), tables.items()):
        with tab:
            num = {c: st.column_config.NumberColumn(format="%,.0f") for c in df.columns
                   if pd.api.types.is_numeric_dtype(df[c])}
            st.dataframe(df, hide_index=True, use_container_width=True, column_config=num, height=480)


# ------------------------------------------------------------------ layout
with st.sidebar:
    st.title("📊 Sales Dashboard")
    page = st.radio("Go to", ["Dashboard", "Upload"], label_visibility="collapsed")
    st.caption("Regions: Karachi 1, 2, 3 and Hyderabad")
    if st.button("Log out"):
        st.session_state.clear()
        st.rerun()

upload_page() if page == "Upload" else dashboard_page()
