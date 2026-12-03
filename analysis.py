"""Extra analyses built on the combined data.

Business = New Business (Investment) from the Retention reports (MTD and YTD columns).
Region / branch / manager totals use the official Manager report; producer rows use the Consultant report.
`history` is a dict {as_on string: combined data} with one entry per uploaded report date.
"""
import pandas as pd

import parsers as P

BIZ_MTD, BIZ_YTD = "mtd_new_business", "ytd_new_business"
REGION_ORDER = {r: i for i, r in enumerate(P.REGIONS)}


def as_date(s):
    return pd.to_datetime(s, format="%d-%b-%Y")


def _order(df, *more):
    df = df.assign(_r=df["Region"].map(REGION_ORDER).fillna(99))
    return df.sort_values(["_r", *more]).drop(columns="_r").reset_index(drop=True)


def _total(df, label_col, skip=()):
    row = {c: df[c].sum() for c in df.columns
           if pd.api.types.is_numeric_dtype(df[c]) and c not in skip}
    row[label_col] = "Grand Total"
    return pd.concat([df, pd.DataFrame([row])], ignore_index=True)


def _growth(new, old):
    return ((new - old) / old.abs() * 100).where(old != 0)


def previous_date(history, as_on):
    dates = sorted((d for d in history if as_date(d) < as_date(as_on)), key=as_date)
    return dates[-1] if dates else None


# ------------------------------------------------------------------ 1. daily comparison
def daily_comparison(cur, prev, src="managers"):
    """Business done between the previous report date and today.
    Same month: today's MTD minus previous MTD. New month: today's MTD is the new business."""
    c_on, p_on = as_date(cur["as_on"]), as_date(prev["as_on"])
    same_month = (c_on.year, c_on.month) == (p_on.year, p_on.month)
    lbl_p, lbl_c = f"MTD {prev['as_on']}", f"MTD {cur['as_on']}"

    def diff(today, before, keys):
        b = before[["agent_code", BIZ_MTD]].rename(columns={BIZ_MTD: "prev"})
        df = today.merge(b, on="agent_code", how="left")
        df["prev"] = df["prev"].fillna(0)
        df["day"] = df[BIZ_MTD] - df["prev"] if same_month else df[BIZ_MTD]
        if not same_month:
            df["prev"] = 0.0
        return df

    p = diff(cur["producers"], prev["producers"], None)
    m = diff(cur["managers"], prev["managers"], None)

    def agg(keys):
        # business from the official Manager report, count of producers from the Consultant report
        g = (m if src == "managers" else p).groupby(keys).agg(prev=("prev", "sum"), mtd=(BIZ_MTD, "sum"),
                                day=("day", "sum")).reset_index()
        w = p.groupby(keys)["day"].apply(lambda s: int((s > 0).sum())).rename("writers").reset_index()
        g = g.merge(w, on=keys, how="outer").fillna({"prev": 0, "mtd": 0, "day": 0, "writers": 0})
        g = g.rename(columns={"region": "Region", "branch": "Branch", "prev": lbl_p,
                              "mtd": lbl_c, "day": "Business Today",
                              "writers": "Producers with Business Today"})
        return g

    region = _total(_order(agg(["region"])), "Region")
    branch = _total(_order(agg(["region", "branch"]), "Branch"), "Region")
    mgr = m[["region", "branch", "agent_name", "designation", "prev", BIZ_MTD, "day"]].rename(
        columns={"region": "Region", "branch": "Branch", "agent_name": "Manager",
                 "designation": "Designation", "prev": lbl_p, BIZ_MTD: lbl_c, "day": "Business Today"})
    mgr = mgr.sort_values("Business Today", ascending=False).reset_index(drop=True)
    prod = p[p["day"] != 0][["region", "branch", "agent_name", "designation", "manager_name",
                             "prev", BIZ_MTD, "day"]].rename(
        columns={"region": "Region", "branch": "Branch", "agent_name": "Producer",
                 "designation": "Designation", "manager_name": "Reports To", "prev": lbl_p,
                 BIZ_MTD: lbl_c, "day": "Business Today"})
    prod = prod.sort_values("Business Today", ascending=False).reset_index(drop=True)
    note = ("" if same_month else
            f"{cur['as_on']} starts a new month, so Business Today is the MTD figure of {cur['as_on']}.")
    return {"Daily - Region": region, "Daily - Branch": branch,
            "Daily - Manager": mgr, "Daily - Producer": prod}, note


# ------------------------------------------------------------------ 2. month on month
def month_on_month(history, region_filter=None, src="managers"):
    """Monthly business = MTD on the last uploaded date of each month."""
    last = {}
    for d in history:
        k = as_date(d).to_period("M")
        if k not in last or as_date(d) > as_date(last[k]):
            last[k] = d
    months = sorted(last)
    frames = []
    for k in months:
        p = history[last[k]][src]
        if region_filter:
            p = region_filter(p)
        g = p.groupby(["region", "branch"])[BIZ_MTD].sum().rename(k.strftime("%b-%Y"))
        frames.append(g)
    if not frames:
        return {}, "", ""
    wide = pd.concat(frames, axis=1).fillna(0).reset_index().rename(
        columns={"region": "Region", "branch": "Branch"})
    mcols = [k.strftime("%b-%Y") for k in months]
    region = wide.groupby("Region")[mcols].sum().reset_index()
    out = {}
    for name, df, keys in (("MoM - Region", region, []), ("MoM - Branch", wide, ["Branch"])):
        df = _order(df, *keys)
        df = _total(df, "Region")
        if len(mcols) >= 2:
            df["Growth vs last month %"] = _growth(df[mcols[-1]], df[mcols[-2]])
        out[name] = df
    partial = [f"{k.strftime('%b-%Y')} (up to {last[k]})" for k in months
               if as_date(last[k]) != as_date(last[k]) + pd.offsets.MonthEnd(0)]
    used = " | ".join(f"{k.strftime('%b-%Y')}: as on {last[k]}" for k in months)
    note = "Each month uses the MTD Business on the last uploaded date of that month."
    if partial:
        note += " Months not complete yet: " + ", ".join(partial) + "."
    if len(mcols) < 2:
        note += " Upload reports from an earlier month to see growth."
    return out, note, used


def same_date_last_month(history, as_on, region_filter=None, src="managers"):
    """MTD today vs MTD on the same (or nearest earlier) day of last month: a fair growth check."""
    today = as_date(as_on)
    target = today - pd.DateOffset(months=1)
    cands = [d for d in history if as_date(d).to_period("M") == target.to_period("M")
             and as_date(d) <= target]
    if not cands:
        return None
    ref = max(cands, key=as_date)
    a, b = history[as_on][src], history[ref][src]
    if region_filter:
        a, b = region_filter(a), region_filter(b)
    ga = a.groupby("region")[BIZ_MTD].sum().rename(f"MTD {as_on}")
    gb = b.groupby("region")[BIZ_MTD].sum().rename(f"MTD {ref}")
    df = pd.concat([gb, ga], axis=1).fillna(0).reset_index().rename(columns={"region": "Region"})
    df = _total(_order(df), "Region")
    df["Growth %"] = _growth(df[f"MTD {as_on}"], df[f"MTD {ref}"])
    return df


# ------------------------------------------------------------------ 3. manager ranking
def manager_ranking(data, basis="MTD"):
    col = BIZ_MTD if basis == "MTD" else BIZ_YTD
    other = BIZ_YTD if basis == "MTD" else BIZ_MTD
    m, p = data["managers"].copy(), data["producers"]
    team_cols = ["manager_name", "Business Unit Head", "Group Head", "Zonal Head", "Regional Head"]

    def active(name):
        team = p[(p[team_cols] == name).any(axis=1)]
        return int((team[BIZ_MTD] > 0).sum()), len(team)

    act = m["agent_name"].map(active)
    m["active_mtd"] = act.map(lambda t: t[0])
    m["team"] = act.map(lambda t: t[1])
    m = m.sort_values([col, other], ascending=False).reset_index(drop=True)
    m["Rank"] = range(1, len(m) + 1)
    m["Rank in Region"] = m.groupby("region").cumcount() + 1
    m["Business per Producer"] = (m[col] / m["team"]).where(m["team"] > 0)
    out = m[["Rank", "Rank in Region", "agent_name", "designation", "branch", "region", "team",
             "active_mtd", BIZ_MTD, BIZ_YTD, "Business per Producer"]].rename(columns={
                 "agent_name": "Manager", "designation": "Designation", "branch": "Branch",
                 "region": "Region", "team": "Team Producers", "active_mtd": "Active (MTD)",
                 BIZ_MTD: "MTD Business", BIZ_YTD: "YTD Business"})
    return out


# ------------------------------------------------------------------ 4. inactive producers
def inactive_producers(data):
    p = data["producers"].copy()
    ina = p[p[BIZ_MTD] <= 0].copy()
    ina["Status"] = ina[BIZ_YTD].map(lambda v: "No business this year" if v <= 0
                                     else "No business this month")
    lst = ina[["region", "branch", "agent_code", "agent_name", "designation", "manager_name",
               "joining_date", BIZ_YTD, "Status"]].rename(columns={
                   "region": "Region", "branch": "Branch", "agent_code": "Agent Code",
                   "agent_name": "Producer", "designation": "Designation",
                   "manager_name": "Reports To", "joining_date": "Joining Date",
                   BIZ_YTD: "YTD Business"})
    lst = _order(lst, "Branch", "Reports To", "Producer")
    s = p.assign(i_m=p[BIZ_MTD] <= 0, i_y=p[BIZ_YTD] <= 0).groupby("region").agg(
        producers=("agent_code", "count"), i_m=("i_m", "sum"), i_y=("i_y", "sum")).reset_index()
    s = s.rename(columns={"region": "Region", "producers": "Producers",
                          "i_m": "No Business This Month", "i_y": "No Business This Year"})
    s = _total(_order(s), "Region")
    s["Inactive This Month %"] = s["No Business This Month"] / s["Producers"] * 100
    return {"Inactive - Summary": s, "Inactive - List": lst}


# ------------------------------------------------------------------ 5. new joiners
def new_joiners(data, days=90):
    p = data["producers"].copy()
    as_on = as_date(data["as_on"])
    p["joined"] = pd.to_datetime(p["joining_date"], format="%d/%m/%Y", errors="coerce")
    nj = p[(p["joined"] > as_on - pd.Timedelta(days=days)) & (p["joined"] <= as_on)].copy()
    nj["Days Since Joining"] = (as_on - nj["joined"]).dt.days
    lst = nj.sort_values("joined", ascending=False)[[
        "region", "branch", "agent_name", "designation", "manager_name", "joining_date",
        "Days Since Joining", BIZ_MTD, BIZ_YTD]].rename(columns={
            "region": "Region", "branch": "Branch", "agent_name": "Producer",
            "designation": "Designation", "manager_name": "Reports To",
            "joining_date": "Joining Date", BIZ_MTD: "MTD Business", BIZ_YTD: "YTD Business"})
    lst = _order(lst, "Branch") if len(lst) else lst
    s = nj.assign(w=nj[BIZ_YTD] > 0).groupby("region").agg(
        joiners=("agent_code", "count"), w=("w", "sum"), mtd=(BIZ_MTD, "sum"),
        ytd=(BIZ_YTD, "sum")).reset_index().rename(columns={
            "region": "Region", "joiners": "New Joiners", "w": "With Business",
            "mtd": "MTD Business", "ytd": "YTD Business"})
    s = _total(_order(s), "Region") if len(s) else s
    return {"New Joiners - Summary": s, "New Joiners - List": lst}
