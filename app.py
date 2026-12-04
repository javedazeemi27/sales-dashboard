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

import analysis as A
import combine as C
import strength as S
import ui
import parsers as P
import reports as R

DATA = Path(os.environ.get("DATA_DIR", Path(__file__).parent / "data"))
UPLOADS = DATA / "uploads"
AGENCY_DIR = DATA / "agency_latest"
for d in (UPLOADS, AGENCY_DIR):
    d.mkdir(parents=True, exist_ok=True)

st.set_page_config(page_title="Sales Dashboard", page_icon="📊", layout="wide")
ui.apply()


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
    _, mid, _ = st.columns([1, 1.1, 1])
    with mid:
        ui.login_head()
        with st.form("login", border=True):
            pw = st.text_input("Password", type="password", placeholder="Enter password")
            ok = st.form_submit_button("Login", type="primary", width="stretch")
        if ok:
            if password() and hmac.compare_digest(pw.strip(), password()):
                st.session_state.ok = True
                st.rerun()
            st.error("Wrong password")
        if not password():
            st.warning("No password is set yet. Run Setup again, or set APP_PASSWORD.")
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
    agency = sorted(str(p) for p in AGENCY_DIR.glob("*.pdf"))
    if agency:  # always use the latest Agency reports for the reporting line
        paths = [p for p in paths if not Path(p).name.lower().startswith("agency")] + agency
    data = C.build(paths)
    data["as_on"] = as_on
    return data


def stamp(as_on):
    files = list((UPLOADS / as_on).glob("*.pdf")) + list(AGENCY_DIR.glob("*.pdf"))
    return max((p.stat().st_mtime for p in files), default=0)


# ------------------------------------------------------------------ upload page
UPLOAD_SLOTS = [
    ("agency", "1. Agency Structure reports", "K1, K2, K3 and Hyderabad. Upload when the team changes; the last upload is kept."),
    ("retention", "2. MBS Business Retention reports", "Manager wise (010307) and Consultant wise (010308)."),
    ("product", "3. Product Wise Business reports", "Manager wise and Consultant wise."),
]


def upload_page():
    dates = report_dates()
    ui.header("Upload daily reports", "Drop the PDF reports in the right box, then press Process.",
              f"Latest: {dates[0]}" if dates else "")
    files = {}
    cols = st.columns(3)
    for i, (col, (kind, title, help_)) in enumerate(zip(cols, UPLOAD_SLOTS), 1):
        with col:
            num, name = title.split(". ", 1)
            st.markdown(f'<div class="up-card c{i}"><div class="n">Box {num}</div>'
                        f'<div class="t">{name}</div><div class="h">{help_}</div></div>',
                        unsafe_allow_html=True)
            files[kind] = st.file_uploader(title, type="pdf", accept_multiple_files=True,
                                           key=f"up_{kind}", label_visibility="collapsed")
    st.write("")
    if not st.button("⚙️  Process reports", type="primary"):
        return
    tmp = Path(tempfile.mkdtemp())
    saved, errors = [], []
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
                as_on = df["as_on"].iloc[0] if "as_on" in df else None
                if kind != "agency" and not as_on:
                    errors.append(f"**{f.name}**: report date (As On) not found.")
                    continue
                saved.append((kind, level, path, len(df), as_on))
            except Exception as e:  # noqa: BLE001 - show any parsing problem to the user
                errors.append(f"**{f.name}**: could not read ({e}).")
    for e in errors:
        st.error(e)
    if not saved:
        st.warning("Nothing was saved.")
        return
    if any(k == "agency" for k, *_ in saved):
        for old in AGENCY_DIR.glob("*.pdf"):
            old.unlink()
    days = set()
    for kind, level, path, n, as_on in saved:
        if kind == "agency":
            shutil.copy(path, AGENCY_DIR / path.name)
            st.success(f"{path.name}: Agency report, {n} agents")
            continue
        day = UPLOADS / as_on
        day.mkdir(exist_ok=True)
        prefix = f"{kind}_{level}_"
        for old in day.glob(prefix + "*.pdf"):  # a re-upload replaces that day's report
            old.unlink()
        shutil.copy(path, day / (prefix + path.name))
        days.add(as_on)
        st.success(f"{path.name}: {kind} {level} report for {as_on}, {n} rows")
    st.cache_data.clear()
    if days:
        st.info("Saved for **" + ", ".join(sorted(days, key=A.as_date)) + "**. Open the Dashboard to see it.")
    else:
        st.info("Agency reports saved. They will be used for every report date.")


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


def cases_txt(v):
    return f"{v:,.0f}" if float(v).is_integer() else f"{v:,.2f}"


def money(v):
    return f"{v/1e6:,.1f} M" if abs(v) >= 1e6 else f"{v:,.0f}"


def dashboard_page():
    dates = report_dates()
    if not dates:
        st.info("No reports uploaded yet. Go to **Upload** first.")
        return
    as_on = dates[0]  # always the newest uploaded report; older ones are only used for comparison
    ui.header("Sales Dashboard", "Business, producers and cases by region, branch and manager.",
              f"As on {as_on}")
    top = st.columns(4)
    category = top[0].selectbox("Category", R.CATEGORIES,
                                help="Manager = Manager reports, DSF = Direct Sales Force (Consultant) reports")
    data = load(as_on, stamp(as_on))
    p = data["producers"]
    regions = ["All"] + [r for r in P.REGIONS if r in set(p["region"])]
    region = top[1].selectbox("Region", regions)
    pr = p if region == "All" else p[p["region"] == region]
    branch = top[2].selectbox("Branch", ["All"] + sorted(pr["branch"].dropna().unique()))
    pb = pr if branch == "All" else pr[pr["branch"] == branch]
    mg = data["managers"]
    mg = mg if region == "All" else mg[mg["region"] == region]
    mg = mg if branch == "All" else mg[mg["branch"] == branch]
    mgr_names = sorted(set(pb["manager_name"].dropna()) | set(mg["agent_name"].dropna()))
    manager = top[3].selectbox("Manager / Team", ["All"] + mgr_names)

    fd = apply_filters(data, region, branch, manager)
    fp = fd["producers"]
    if fp.empty and fd["managers"].empty:
        st.warning("No data for this selection.")
        return

    fm = fd["managers"]
    src = fm if category == "Manager" else fp  # business source for this category
    srcc = R.add_cases(src)
    st.caption(f"Category: **{category}**. Figures from the "
               + ("Manager reports (010307 and Product Wise - Manager)." if category == "Manager"
                  else "DSF / Consultant reports (010308 and Product Wise - Consultant)."))
    if category == "Manager":
        kpis = [("Managers", f"{len(fm):,}")]
        prod_mtd = int(fm.producers.sum())
    else:
        kpis = [("DSF Headcount", f"{len(fp):,}")]
        prod_mtd = int((fp.mtd_new_business > 0).sum())
    kpis += [("MTD Business", money(src.mtd_new_business.sum())),
             ("YTD Business", money(src.ytd_new_business.sum())),
             ("YTD Withdrawal", money(src.ytd_withdrawal.sum())),
             ("YTD Inc/(Dec)", money(src.ytd_increase.sum())),
             ("Avg AUM Monthly", money(src.avg_aum_monthly.sum())),
             ("MTD Producers", f"{prod_mtd:,}")]
    if category == "DSF":
        kpis.append(("YTD Producers", f"{int((fp.ytd_new_business > 0).sum()):,}"))
    kpis += [("MTD Cases (MBT + LKP)", cases_txt(srcc.mtd_cases.sum())),
             ("YTD Cases (MBT + LKP)", cases_txt(srcc.ytd_cases.sum()))]
    ui.kpis(kpis)

    tables = R.build_tables(fd, category)
    ui.section("Charts")
    c1, c2 = st.columns(2)
    group = "branch" if region != "All" or branch != "All" else "region"
    g = src.groupby(group)[["ytd_new_business", "ytd_withdrawal"]].sum().reset_index()
    g = g.melt(group, var_name="Measure", value_name="Amount")
    g["Measure"] = g["Measure"].map({"ytd_new_business": "YTD Business", "ytd_withdrawal": "YTD Withdrawal"})
    c1.plotly_chart(px.bar(g, x=group, y="Amount", color="Measure", barmode="group",
                           title=f"YTD business by {group}", labels={group: ""},
                           color_discrete_sequence=[ui.GREEN, ui.MAROON]).update_layout(legend_title_text=""),
                    width="stretch")
    prod = pd.DataFrame({"Product": P.PRODUCTS,
                         "Contribution": [src[f"ytd_{x.lower()}_contribution"].sum() for x in P.PRODUCTS]})
    c2.plotly_chart(px.bar(prod, x="Product", y="Contribution", title="YTD contribution by product",
                           color_discrete_sequence=[ui.GOLD]),
                    width="stretch")

    # downloads
    label = "_".join(x.replace(" ", "") for x in (category, region, branch, manager) if x != "All")
    base = f"Sales_Report_{as_on}_{label}"
    tmp = Path(tempfile.mkdtemp())
    ui.section("Reports")
    d1, d2, _ = st.columns([1, 1, 4])
    xlsx = R.to_excel(tables, as_on, str(tmp / f"{base}.xlsx"),
                      subtitles={n: f"Category: {category}" for n in tables})
    d1.download_button("⬇️ Download Excel", Path(xlsx).read_bytes(), f"{base}.xlsx", width="stretch")
    pdf = R.to_pdf(tables, as_on, str(tmp / f"{base}.pdf"), title=f"Sales Performance Report - {category}")
    d2.download_button("⬇️ Download PDF", Path(pdf).read_bytes(), f"{base}.pdf", width="stretch")

    for tab, (name, df) in zip(st.tabs(list(tables)), tables.items()):
        with tab:
            num = {c: st.column_config.NumberColumn(format="%,.2f" if "Cases" in c else "%,.0f")
                   for c in df.columns if pd.api.types.is_numeric_dtype(df[c])}
            st.dataframe(df, hide_index=True, width="stretch", column_config=num, height=480)



# ------------------------------------------------------------------ analysis
def show_table(df):
    if df is None or len(df) == 0:
        st.info("No rows for this selection.")
        return
    cfg = {}
    for c in df.columns:
        if pd.api.types.is_numeric_dtype(df[c]):
            fmt = ("%.1f%%" if str(c).endswith("%") else "%d" if "Rank" in str(c)
                   else "%,.2f" if "Cases" in str(c) else "%,.0f")
            cfg[c] = st.column_config.NumberColumn(format=fmt)
    st.dataframe(df, hide_index=True, width="stretch", column_config=cfg,
                 height=min(560, 38 + 35 * len(df)))


def analysis_page():
    dates = report_dates()
    if not dates:
        st.info("No reports uploaded yet. Go to **Upload** first.")
        return
    as_on = dates[0]  # always the newest uploaded report; older ones are only used for comparison
    ui.header("Analysis", "Daily and monthly comparison, ranking, inactive producers and new joiners.",
              f"As on {as_on}")
    top = st.columns(3)
    category = top[2].selectbox("Category (daily / monthly)", R.CATEGORIES,
                                help="Manager = Manager reports, DSF = Consultant reports")
    src = "managers" if category == "Manager" else "producers"
    history = {d: load(d, stamp(d)) for d in dates}
    data = history[as_on]
    p = data["producers"]
    regions = ["All"] + [r for r in P.REGIONS if r in set(p["region"])]
    region = top[0].selectbox("Region", regions)
    pr = p if region == "All" else p[p["region"] == region]
    branch = top[1].selectbox("Branch", ["All"] + sorted(pr["branch"].dropna().unique()))

    def filt(df):
        if region != "All":
            df = df[df["region"] == region]
        if branch != "All":
            df = df[df["branch"] == branch]
        return df

    fh = {d: {**v, "producers": filt(v["producers"]), "managers": filt(v["managers"])}
          for d, v in history.items()}
    cur = fh[as_on]
    tables, notes = {}, []
    dl = st.columns([1, 1, 4])  # download buttons, filled once all tables are built
    tabs = st.tabs(["Today vs Previous Day", "Month on Month", "Manager Ranking",
                    "Inactive Producers", "New Joiners"])

    subs = {}

    def banner(text):
        st.info(f"📅 {text}")

    with tabs[0]:
        earlier = [d for d in dates if A.as_date(d) < A.as_date(as_on)]
        if not earlier:
            banner(f"Current report: **{as_on}**. No earlier report uploaded yet, so there is "
                   "nothing to compare with. Upload the previous day's Retention reports.")
        else:
            prev = st.selectbox("Compare with (earlier uploaded report)", earlier, index=0)
            daily, note = A.daily_comparison(cur, fh[prev], src)
            dates_txt = f"{category} - Comparison: {as_on} (current) vs {prev} (previous)"
            banner(f"{category} - Comparison: **{as_on}** (current) vs **{prev}** (previous). {note}")
            fp = daily["Daily - Region"]
            c = st.columns(3)
            c[0].metric(f"Business {prev} → {as_on}", money(fp["Business Today"].iloc[-1]))
            c[1].metric("Producers with business", int(fp["Producers with Business Today"].iloc[-1]))
            c[2].metric(f"MTD {as_on}", money(fp.iloc[-1, 2]))
            for name, df in daily.items():
                st.subheader(f"{name.replace('Daily - ', '')}  ·  {as_on} vs {prev}")
                show_table(df)
                subs[name] = dates_txt
            tables.update(daily)
            notes.append(f"{dates_txt}. {note}")

    with tabs[1]:
        mom, note, used = A.month_on_month(fh, src=src)
        banner(f"{category} - Months compared: **{used}**")
        st.caption(note)
        same = A.same_date_last_month(fh, as_on, src=src)
        if same is not None:
            ref = [c[4:] for c in same.columns if c.startswith("MTD ") and c[4:] != as_on][0]
            txt = f"{category} - MTD {as_on} vs MTD {ref} (same date last month)"
            st.subheader(f"MTD vs same date last month  ·  {as_on} vs {ref}")
            show_table(same)
            tables["MoM - Same Date Last Month"] = same
            subs["MoM - Same Date Last Month"] = txt
        for name, df in mom.items():
            st.subheader(name.replace("MoM - ", "Month on month - "))
            show_table(df)
            subs[name] = f"{category} - Months compared: {used}"
        tables.update(mom)
        notes.append(f"Months compared: {used}. {note}")

    with tabs[2]:
        basis = st.radio("Rank by", ["MTD", "YTD"], horizontal=True)
        rank = A.manager_ranking(cur, basis)
        banner(f"Ranking as on **{as_on}** by {basis} Business (official Manager report figures).")
        show_table(rank)
        tables[f"Manager Ranking ({basis})"] = rank
        subs[f"Manager Ranking ({basis})"] = f"As on {as_on}, ranked by {basis} Business"

    with tabs[3]:
        ina = A.inactive_producers(cur)
        banner(f"Producers with no New Business (Investment) as on **{as_on}** "
               f"(month {A.as_date(as_on).strftime('%b-%Y')}).")
        show_table(ina["Inactive - Summary"])
        status = st.multiselect("Show", ["No business this month", "No business this year"],
                                default=["No business this month", "No business this year"])
        lst = ina["Inactive - List"]
        show_table(lst[lst["Status"].isin(status)])
        tables.update(ina)
        for k in ina:
            subs[k] = f"As on {as_on}"

    with tabs[4]:
        days = st.select_slider("Joined in the last", [30, 60, 90, 180, 365], value=90,
                                format_func=lambda d: f"{d} days")
        start = (A.as_date(as_on) - pd.Timedelta(days=days)).strftime("%d-%b-%Y").upper()
        banner(f"New joiners who joined between **{start}** and **{as_on}** ({days} days).")
        nj = A.new_joiners(cur, days)
        show_table(nj["New Joiners - Summary"])
        show_table(nj["New Joiners - List"])
        tables.update(nj)
        for k in nj:
            subs[k] = f"Joined {start} to {as_on}"
        notes.append(f"New joiners: joined {start} to {as_on}.")

    label = "_".join(x.replace(" ", "") for x in (region, branch) if x != "All") or "All"
    base = f"Sales_Analysis_{as_on}_{category}_{label}"
    tmp = Path(tempfile.mkdtemp())
    note = " ".join([R.NOTE] + notes)
    xlsx = R.to_excel(tables, as_on, str(tmp / f"{base}.xlsx"), subtitles=subs)
    dl[0].download_button("⬇️ Analysis Excel", Path(xlsx).read_bytes(), f"{base}.xlsx",
                          width="stretch")
    pdf = R.to_pdf(tables, as_on, str(tmp / f"{base}.pdf"), title="Sales Analysis",
                   columns={}, group=set(), note=note, subtitles=subs)
    dl[1].download_button("⬇️ Analysis PDF", Path(pdf).read_bytes(), f"{base}.pdf",
                          width="stretch")



# ------------------------------------------------------------------ manager strength
def strength_page():
    dates = report_dates()
    if not dates:
        st.info("No reports uploaded yet. Go to **Upload** first.")
        return
    as_on = dates[0]  # always the newest uploaded report; older ones are only used for comparison
    ui.header("Manager Strength", "Team strength region, branch and manager wise.", f"As on {as_on}")
    top = st.columns(3)
    history = {d: load(d, stamp(d)) for d in dates}
    data = history[as_on]
    hier = data["hierarchy"]
    if hier.empty:
        st.info("Upload the Agency Structure reports first (Upload page, box 1).")
        return
    last_month = A.as_date(as_on).to_period("M") - 1
    prev_dates = [d for d in dates if A.as_date(d).to_period("M") == last_month]
    lm_date = max(prev_dates, key=A.as_date) if prev_dates else None
    df = S.manager_strength(hier, data["managers"],
                            history[lm_date]["managers"] if lm_date else None)
    regions = ["All"] + [r for r in P.REGIONS if r in set(df["Region"])]
    region = top[0].selectbox("Region", regions)
    df = df if region == "All" else df[df["Region"] == region]
    branch = top[1].selectbox("Branch", ["All"] + sorted(df["Branch"].dropna().unique()))
    df = df if branch == "All" else df[df["Branch"] == branch]
    manager = top[2].selectbox("Manager / Team", ["All"] + sorted(df["Manager Name"].dropna().unique()))
    if manager != "All":
        # the manager plus every manager below them in the reporting line
        h = hier.set_index("agent_code")
        below = {c for c in df["manager_code"] if c in h.index and
                 (h.loc[c, ["manager_name"] + C.LINE_COLS] == manager).any()}
        df = df[(df["Manager Name"] == manager) | df["manager_code"].isin(below)]
    sub = (f"Team strength from Agency Structure reports. MTD Producer: Manager report as on {as_on}. "
           + (f"Last Month Producer: Manager report as on {lm_date}." if lm_date
              else "Last Month Producer: upload a report from last month to show it."))
    st.info("📅 " + sub)
    table = S.with_totals(df)
    if table.empty:
        st.warning("No managers for this selection.")
        return
    tot = table.iloc[-1]
    k = st.columns(4)
    k[0].metric("Managers", f"{len(df):,}")
    k[1].metric("Team Strength", f"{int(tot['Total']):,}")
    k[2].metric("MTD Producers", f"{int(tot.get('MTD Producer', 0)):,}")
    if "Last Month Producer" in table:
        k[3].metric("Last Month Producers", f"{int(tot['Last Month Producer']):,}")
    st.caption("IO = Investment Officer, SIO = Senior Investment Officer, IA = Investment Advisor, "
               "IM = Investment Manager, WM = Wealth Manager, SWM = Senior Wealth Manager, "
               "RM = Relationship Manager.")
    label = "_".join(x.replace(" ", "") for x in (region, branch, manager) if x != "All") or "All"
    base = f"Manager_Strength_{as_on}_{label}"
    tmp = Path(tempfile.mkdtemp())
    tables = {"Manager Strength": table}
    dl = st.columns([1, 1, 4])
    xlsx = R.to_excel(tables, as_on, str(tmp / f"{base}.xlsx"), subtitles={"Manager Strength": sub})
    dl[0].download_button("⬇️ Download Excel", Path(xlsx).read_bytes(), f"{base}.xlsx", width="stretch")
    pdf = R.to_pdf(tables, as_on, str(tmp / f"{base}.pdf"), title="Region / Branch Wise Manager Strength",
                   columns={}, group=set(), note=sub, subtitles={"Manager Strength": sub})
    dl[1].download_button("⬇️ Download PDF", Path(pdf).read_bytes(), f"{base}.pdf", width="stretch")
    show_table(table)


# ------------------------------------------------------------------ layout
PAGES = {"📊  Dashboard": dashboard_page, "📈  Analysis": analysis_page,
         "👥  Manager Strength": strength_page, "⬆️  Upload Reports": upload_page}
with st.sidebar:
    ui.brand()
    page = st.radio("Go to", list(PAGES), label_visibility="collapsed")
    st.divider()
    _dates = report_dates()
    st.caption(f"Latest report: **{_dates[0]}**" if _dates else "No reports uploaded yet")
    st.caption(f"Days uploaded: **{len(_dates)}**")
    st.caption("Regions: Karachi 1, 2, 3 and Hyderabad")
    if st.button("🔒  Log out", width="stretch"):
        st.session_state.clear()
        st.rerun()

PAGES[page]()
