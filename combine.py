"""Join the three reports on Agent Code and build the reporting line from the Agency report."""
import re

import pandas as pd
import parsers as P

# Hierarchy levels, lowest to highest, used to label the reporting line.
LEVELS = {
    "Unit Head": "Business Unit Head", "Business Unit Head": "Business Unit Head",
    "Group Head": "Group Head", "Zonal Head": "Zonal Head",
    "Regional Head": "Regional Head", "Senior Regional Head": "Regional Head",
    "Area Sales Director": "Area Sales Director", "Head of Sales South": "Head of Sales",
}
LINE_COLS = ["Business Unit Head", "Group Head", "Zonal Head", "Regional Head"]


def load_folder(paths):
    """Parse every uploaded PDF and group them by kind."""
    out = {"agency": [], ("retention", "manager"): [], ("retention", "consultant"): [],
           ("product", "manager"): [], ("product", "consultant"): []}
    for p in paths:
        kind, level, df = P.parse_any(p)
        out["agency" if kind == "agency" else (kind, level)].append(df)
    return {k: (pd.concat(v, ignore_index=True) if v else pd.DataFrame()) for k, v in out.items()}


def reporting_line(agency):
    """For every agent: direct manager plus BUH / Group / Zonal / Regional head above them."""
    info = agency.set_index("agent_code")
    parent = info["manager_code"].to_dict()
    rows = []
    for code in info.index:
        line, seen, c = {}, set(), code
        while c in parent and parent[c] not in seen and parent[c] != c:
            c = parent[c]
            seen.add(c)
            if c in info.index:
                lvl = LEVELS.get(info.at[c, "designation"])
                if lvl and lvl not in line:
                    line[lvl] = info.at[c, "agent_name"]
        rows.append({"agent_code": code, **{k: line.get(k, "") for k in LINE_COLS}})
    return pd.DataFrame(rows, columns=["agent_code"] + LINE_COLS)


def build(paths):
    d = load_folder(paths)
    ag = d["agency"]
    if ag.empty:  # no Agency report yet: no reporting line, but business still shows
        ag = pd.DataFrame(columns=["agent_code", "agent_name", "designation", "manager_code",
                                   "manager_name", "joining_date", "last_desig_date",
                                   "branch_code", "branch", "region_code", "region"])
    ag = ag.drop_duplicates("agent_code")
    line = reporting_line(ag)
    hier = ag.merge(line, on="agent_code", how="left")
    hier_cols = ["agent_code", "region", "branch_code", "branch", "designation",
                 "manager_code", "manager_name", "joining_date"] + LINE_COLS

    def attach(ret, prod):
        ret = ret[ret["region"].isin(P.REGIONS)] if len(ret) else ret
        prod = prod[prod["region"].isin(P.REGIONS)] if len(prod) else prod
        base = ret.rename(columns={"region": "report_region", "branch": "report_branch"})
        if len(prod):
            pcols = ["agent_code"] + P.PRODUCT_COLS
            base = (base.merge(prod[pcols], on="agent_code", how="outer") if len(base)
                    else prod[pcols].assign(agent_name=None, designation=None,
                                            report_region=None, report_branch=None, as_on=None))
            # fill identity fields for agents that only appear in the product report
            ident = prod.set_index("agent_code")[["agent_name", "designation", "region", "branch"]]
            for col, src in [("agent_name", "agent_name"), ("designation", "designation"),
                             ("report_region", "region"), ("report_branch", "branch")]:
                base[col] = base[col].fillna(base["agent_code"].map(ident[src]))
        for c in P.RET_COLS_MGR + P.PRODUCT_COLS:  # a report type may be missing for a day
            if c not in base:
                base[c] = 0.0
        for c in ("agent_code", "agent_name", "designation", "report_region", "report_branch"):
            if c not in base:
                base[c] = pd.Series(dtype=object)
        base = base.merge(hier[hier_cols].rename(columns={"designation": "agency_designation"}),
                          on="agent_code", how="left")
        base["region"] = base["region"].fillna(base["report_region"])
        base["branch"] = base["branch"].fillna(base["report_branch"].str.replace(r"^[A-Z]+\d*-", "", regex=True))
        base["in_agency_report"] = base["branch_code"].notna()
        num = [c for c in base.columns if c.startswith(("mtd_", "ytd_")) or c in ("avg_aum_monthly", "strength", "producers")]
        base[num] = base[num].fillna(0)
        return base

    producers = attach(d[("retention", "consultant")], d[("product", "consultant")])
    managers = attach(d[("retention", "manager")], d[("product", "manager")])
    # Region and branch totals come from the Manager report, so keep each manager under the
    # region and branch the Manager report prints them in (it matches the report's own totals).
    canon = {P.norm_branch(b, strip_code=False): b for b in ag["branch"].dropna().unique()}
    canon.update({P.norm_branch(b): b for b in ag["branch"].dropna().unique() if P.norm_branch(b) not in canon})

    def official_branch(name):
        if not isinstance(name, str) or not name:
            return None
        return (canon.get(P.norm_branch(name, strip_code=False)) or canon.get(P.norm_branch(name))
                or name.strip().title())

    if len(managers):
        rb = managers["report_branch"].map(official_branch)
        managers["branch"] = rb.fillna(managers["branch"])
        managers["region"] = managers["report_region"].fillna(managers["region"])
    as_on = next((df["as_on"].dropna().iloc[0] for k, df in d.items()
                  if k != "agency" and len(df) and "as_on" in df), None)
    return {"as_on": as_on, "hierarchy": hier, "producers": producers, "managers": managers}
