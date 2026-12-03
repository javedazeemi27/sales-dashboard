"""Manager Strength MIS: how many people of each designation report directly to each manager.
Built from the Agency Structure reports (Mgr Code of every agent)."""
import pandas as pd

import parsers as P

TEAM_DESIG = [("Investment Officer", "IO"), ("Senior Investment Officer", "SIO"),
              ("Investment Advisor", "IA"), ("Investment Manager", "IM"),
              ("Wealth Manager", "WM"), ("Senior Wealth Manager", "SWM"),
              ("Relationship Manager", "RM")]
TEAM_COLS = [a for _, a in TEAM_DESIG]
MGR_ABBR = {"Unit Head": "UH", "Business Unit Head": "BUH", "Group Head": "GH",
            "Zonal Head": "ZH", "Regional Head": "RH", "Senior Regional Head": "SRH",
            "Area Sales Director": "ASD", "Head of Sales South": "HOS"}
LEVEL_ORDER = {"HOS": 0, "ASD": 1, "SRH": 2, "RH": 3, "ZH": 4, "GH": 5, "BUH": 6, "UH": 7}
REGION_ORDER = {r: i for i, r in enumerate(P.REGIONS)}


def manager_strength(hier, mgr_now=None, mgr_last_month=None):
    """One row per manager with direct reportees counted by designation.
    mgr_now / mgr_last_month: Manager report frames, used for the Producer columns."""
    abbr = dict(TEAM_DESIG)
    team = hier[hier["designation"].isin(abbr)].copy()
    team["d"] = team["designation"].map(abbr)
    counts = team.pivot_table(index="manager_code", columns="d", values="agent_code",
                              aggfunc="count", fill_value=0)
    counts = counts.reindex(columns=TEAM_COLS, fill_value=0).astype(int)
    counts["Total"] = counts.sum(axis=1)
    info = hier.set_index("agent_code")
    rows = []
    for code, c in counts.iterrows():
        if code in info.index:
            me = info.loc[code]
            region, branch, name, desig = me["region"], me["branch"], me["agent_name"], me["designation"]
        else:  # manager outside the uploaded Agency reports: take details from the team
            t = team[team["manager_code"] == code]
            region, branch = t["region"].mode().iat[0], t["branch"].mode().iat[0]
            name, desig = t["manager_name"].iat[0], ""
        rows.append({"manager_code": code, "Region": region, "Branch": branch,
                     "Manager Name": name, "Designation": MGR_ABBR.get(desig, desig), **c.to_dict()})
    df = pd.DataFrame(rows)
    if df.empty:
        return df
    for label, frame in (("MTD Producer", mgr_now), ("Last Month Producer", mgr_last_month)):
        if frame is not None and len(frame):
            prod = frame.drop_duplicates("agent_code").set_index("agent_code")["producers"]
            df[label] = df["manager_code"].map(prod).fillna(0).astype(int)
    df["_r"] = df["Region"].map(REGION_ORDER).fillna(99)
    df["_l"] = df["Designation"].map(LEVEL_ORDER).fillna(9)
    return df.sort_values(["_r", "Branch", "_l", "Manager Name"]).drop(columns=["_r", "_l"])


def with_totals(df):
    """Insert Branch Total, Region Total and Grand Total rows (as in the MIS layout)."""
    if df.empty:
        return df
    num = [c for c in df.columns if pd.api.types.is_numeric_dtype(df[c])]
    out = []
    for region, rg in df.groupby("Region", sort=False):
        for branch, bg in rg.groupby("Branch", sort=False):
            out.append(bg)
            out.append(pd.DataFrame([{"Region": region, "Branch": "Branch Total",
                                      **bg[num].sum().to_dict()}]))
        out.append(pd.DataFrame([{"Region": region, "Branch": "Region Total",
                                  **rg[num].sum().to_dict()}]))
    out.append(pd.DataFrame([{"Region": "Grand Total", **df[num].sum().to_dict()}]))
    res = pd.concat(out, ignore_index=True).drop(columns=["manager_code"], errors="ignore")
    for c in ("Region", "Branch", "Manager Name", "Designation"):
        res[c] = res[c].fillna("")
    res.loc[res["Branch"] == "Branch Total", "Region"] = ""
    return res
