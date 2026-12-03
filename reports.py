"""Combined Sales Performance report: Region / Branch / Manager / Producer views,
exported to Excel and PDF. The same tables feed the dashboard."""
import pandas as pd
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.utils import get_column_letter
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import (SimpleDocTemplate, Table, TableStyle, Paragraph,
                                Spacer, PageBreak)

import parsers as P

# Metric columns shown in every view: (source column, display name)
METRICS = [
    ("mtd_new_business", "MTD Business"),
    ("mtd_withdrawal", "MTD Withdrawal"),
    ("mtd_increase", "MTD Inc/(Dec)"),
    ("ytd_new_business", "YTD Business"),
    ("ytd_withdrawal", "YTD Withdrawal"),
    ("ytd_increase", "YTD Inc/(Dec)"),
    ("avg_aum_monthly", "Avg AUM Monthly"),
    ("ytd_mbt_cases", "YTD MBT Cases"),
    ("ytd_mbt_contribution", "YTD MBT"),
    ("ytd_regular_contribution", "YTD Regular"),
    ("ytd_lkp_contribution", "YTD LKP"),
    ("ytd_amc_contribution", "YTD AMC"),
    ("ytd_vps_contribution", "YTD VPS"),
]
METRIC_SRC = [m for m, _ in METRICS]
RENAME = dict(METRICS)
REGION_ORDER = {r: i for i, r in enumerate(P.REGIONS)}


def _sort_region(df, *more):
    df = df.assign(_r=df["region"].map(REGION_ORDER).fillna(99))
    return df.sort_values(["_r", *more]).drop(columns="_r")


def _with_total(df, label_col, label="Grand Total"):
    tot = {c: df[c].sum() for c in df.columns if pd.api.types.is_numeric_dtype(df[c])}
    tot[label_col] = label
    return pd.concat([df, pd.DataFrame([tot])], ignore_index=True)


def build_tables(data):
    p, m = data["producers"].copy(), data["managers"].copy()
    p["active"] = (p["ytd_new_business"] > 0).astype(int)
    p["active_mtd"] = (p["mtd_new_business"] > 0).astype(int)

    def agg(df, keys):
        g = df.groupby(keys, dropna=False).agg(
            producers=("agent_code", "count"), active_mtd=("active_mtd", "sum"), active=("active", "sum"),
            **{c: (c, "sum") for c in METRIC_SRC}).reset_index()
        return g

    def summary(keys):
        """Producer counts from the Consultant report; business figures from the official
        Manager report (its rows add up to the report's branch and region totals)."""
        cnt = p.groupby(keys, dropna=False).agg(
            producers=("agent_code", "count"), active_mtd=("active_mtd", "sum"),
            active=("active", "sum")).reset_index()
        biz = m.groupby(keys, dropna=False)[METRIC_SRC].sum().reset_index()
        out = cnt.merge(biz, on=keys, how="outer")
        out[["producers", "active_mtd", "active"] + METRIC_SRC] = \
            out[["producers", "active_mtd", "active"] + METRIC_SRC].fillna(0)
        return out

    region = _with_total(_sort_region(summary(["region"])), "region")
    branch = _with_total(_sort_region(summary(["region", "branch"]), "branch"), "region")

    mcols = ["region", "branch", "agent_code", "agent_name", "designation", "manager_name",
             "strength"] + METRIC_SRC
    manager = _sort_region(m[mcols], "branch", "agent_name")

    pcols = ["region", "branch", "agent_code", "agent_name", "designation", "manager_name",
             "Regional Head"] + METRIC_SRC
    producer = _sort_region(p[pcols], "branch", "manager_name", "agent_name")

    tcols = ["agent_name", "branch", "region", "manager_name", "mtd_new_business", "ytd_new_business"]
    top = p.sort_values(["mtd_new_business", "ytd_new_business"], ascending=False).head(10)[tcols]

    nice = {"region": "Region", "branch": "Branch", "agent_code": "Agent Code",
            "agent_name": "Name", "designation": "Designation", "manager_name": "Reports To",
            "strength": "Strength", "producers": "Producers", "active": "Active (YTD)",
            "active_mtd": "Active (MTD)",
            **RENAME}
    return {
        "Region Summary": region.rename(columns=nice),
        "Branch Wise": branch.rename(columns=nice),
        "Manager Wise": manager.rename(columns=nice),
        "Producer Wise": producer.rename(columns=nice),
        "Top 10 Producers": top.rename(columns=nice),
    }


# ------------------------------------------------------------------ Excel
HEAD_FILL = PatternFill("solid", fgColor="1F4E78")
TOTAL_FILL = PatternFill("solid", fgColor="DDEBF7")
THIN = Side(style="thin", color="BFBFBF")


def to_excel(tables, as_on, path, subtitles=None):
    subtitles = {k[:31]: v for k, v in (subtitles or {}).items()}
    tables = {k[:31]: v for k, v in tables.items()}  # Excel sheet names max 31 chars
    with pd.ExcelWriter(path, engine="openpyxl") as xw:
        for name, df in tables.items():
            df.to_excel(xw, sheet_name=name, index=False, startrow=2)
            ws = xw.sheets[name]
            ws["A1"] = f"Pak-Qatar Family Takaful - {name} (As On {as_on})"
            ws["A1"].font = Font(bold=True, size=13, color="1F4E78")
            if subtitles.get(name):
                ws["A2"] = subtitles[name]
                ws["A2"].font = Font(bold=True, italic=True, color="C00000")
            for i, col in enumerate(df.columns, 1):
                c = ws.cell(3, i)
                c.font, c.fill = Font(bold=True, color="FFFFFF"), HEAD_FILL
                c.alignment = Alignment(wrap_text=True, vertical="center", horizontal="center")
                width = max(len(str(col)) * 0.9, df[col].astype(str).str.len().quantile(.95) if len(df) else 8)
                ws.column_dimensions[get_column_letter(i)].width = min(38, max(10, width + 2))
                numeric = pd.api.types.is_numeric_dtype(df[col])
                for r in range(4, len(df) + 4):
                    cell = ws.cell(r, i)
                    cell.border = Border(top=THIN, bottom=THIN, left=THIN, right=THIN)
                    if numeric:
                        cell.number_format = ('0.0"%";(0.0"%");-' if str(col).endswith("%")
                                              else "#,##0;(#,##0);-")
            ws.row_dimensions[3].height = 32
            # bold total row
            first = df.columns[0]
            for r in range(4, len(df) + 4):
                if str(ws.cell(r, 1).value) == "Grand Total":
                    for i in range(1, len(df.columns) + 1):
                        ws.cell(r, i).font = Font(bold=True)
                        ws.cell(r, i).fill = TOTAL_FILL
            ws.freeze_panes = ws.cell(4, 3 if name in ("Manager Wise", "Producer Wise") else 2)
            ws.auto_filter.ref = f"A3:{get_column_letter(len(df.columns))}{len(df) + 3}"
    return path


# ------------------------------------------------------------------ PDF
def _fmt(v):
    if isinstance(v, (int, float)):
        if pd.isna(v):
            return ""
        if abs(v) < 0.5:
            return "-"
        return f"({abs(v):,.0f})" if v < 0 else f"{v:,.0f}"
    return "" if v is None else str(v)


def _pct(v):
    return "" if v is None or pd.isna(v) else f"{v:,.1f}%"


NOTE = ("Business = New Business (Investment) from the MBS Business Retention reports. "
        "Region, branch and manager figures are from the official Manager report (010307); "
        "producer figures from the Consultant report (010308). Reporting line from Agency Structure reports.")


# The PDF page is narrower than Excel, so each view shows the key columns.
PDF_COLUMNS = {
    "Region Summary": ["Region", "Producers", "Active (MTD)", "Active (YTD)", "MTD Business", "MTD Withdrawal",
                       "YTD Business", "YTD Withdrawal", "YTD Inc/(Dec)", "Avg AUM Monthly",
                       "YTD MBT Cases", "YTD Regular", "YTD VPS"],
    "Branch Wise": ["Region", "Branch", "Producers", "Active (MTD)", "Active (YTD)", "MTD Business",
                    "YTD Business", "YTD Withdrawal", "YTD Inc/(Dec)", "Avg AUM Monthly",
                    "YTD MBT Cases"],
    "Manager Wise": ["Branch", "Name", "Designation", "Reports To", "Strength", "MTD Business",
                     "YTD Business", "YTD Withdrawal", "YTD Inc/(Dec)", "Avg AUM Monthly"],
    "Producer Wise": ["Branch", "Name", "Designation", "Reports To", "MTD Business",
                      "YTD Business", "YTD Withdrawal", "YTD Inc/(Dec)", "Avg AUM Monthly",
                      "YTD MBT Cases"],
    "Top 10 Producers": ["Name", "Branch", "Region", "Reports To", "MTD Business",
                         "YTD Business"],
}
GROUP_BY_REGION = {"Manager Wise", "Producer Wise"}


def to_pdf(tables, as_on, path, title="Sales Performance Report", columns=None, group=None,
           note=None, subtitles=None):
    subtitles = subtitles or {}
    columns = PDF_COLUMNS if columns is None else columns
    group = GROUP_BY_REGION if group is None else group
    styles = getSampleStyleSheet()
    cell = styles["BodyText"].clone("cell", fontSize=6.5, leading=8)
    doc = SimpleDocTemplate(path, pagesize=landscape(A4), leftMargin=10 * mm, rightMargin=10 * mm,
                            topMargin=12 * mm, bottomMargin=12 * mm,
                            title=f"{title} {as_on}")
    width = landscape(A4)[0] - 20 * mm
    story = [Paragraph(f"Pak-Qatar Family Takaful - {title}", styles["Title"]),
             Paragraph(f"Regions: Karachi 1, Karachi 2, Karachi 3, Hyderabad &nbsp;&nbsp;|&nbsp;&nbsp; As On {as_on}",
                       styles["Normal"]), Spacer(1, 6)]

    def table(df, cols):
        df = df[cols]
        head = [Paragraph(f"<b>{c}</b>", cell) for c in cols]
        pct = [str(c).endswith("%") for c in cols]
        body = [[Paragraph(_fmt(v), cell) if isinstance(v, str)
                 else (_pct(v) if pct[i] else _fmt(v)) for i, v in enumerate(row)]
                for row in df.itertuples(index=False)]
        text_cols = [i for i, c in enumerate(cols) if not pd.api.types.is_numeric_dtype(df[c])]
        weights = [2.4 if i in text_cols else 1.2 for i in range(len(cols))]
        cw = [width * w / sum(weights) for w in weights]
        t = Table([head] + body, colWidths=cw, repeatRows=1)
        st = [("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1F4E78")),
              ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
              ("FONTSIZE", (0, 0), (-1, -1), 6.5),
              ("ALIGN", (0, 1), (-1, -1), "RIGHT"),
              ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
              ("TOPPADDING", (0, 1), (-1, -1), 1.5), ("BOTTOMPADDING", (0, 1), (-1, -1), 1.5),
              ("GRID", (0, 0), (-1, -1), 0.25, colors.HexColor("#BFBFBF")),
              ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F3F7FB")])]
        for i in text_cols:
            st.append(("ALIGN", (i, 1), (i, -1), "LEFT"))
        for r, row in enumerate(df.itertuples(index=False), 1):
            if str(row[0]) == "Grand Total":
                st += [("BACKGROUND", (0, r), (-1, r), colors.HexColor("#DDEBF7")),
                       ("FONTNAME", (0, r), (-1, r), "Helvetica-Bold")]
        t.setStyle(TableStyle(st))
        return t

    for i, (name, df) in enumerate(tables.items()):
        if i:
            story.append(PageBreak())
        story.append(Paragraph(name, styles["Heading2"]))
        if subtitles.get(name):
            story.append(Paragraph(f'<font color="#C00000"><b>{subtitles[name]}</b></font>', styles["Normal"]))
            story.append(Spacer(1, 4))
        cols = [c for c in columns.get(name, list(df.columns)[:12]) if c in df.columns]
        if df.empty:
            story.append(Paragraph("No rows.", styles["Normal"]))
            continue
        if name in group:
            for region, g in df.groupby("Region", sort=False):
                story.append(Paragraph(f"{region} ({len(g)})", styles["Heading4"]))
                g = _with_total(g, "Branch", "Grand Total")
                story.append(table(g, cols))
                story.append(Spacer(1, 6))
        else:
            story.append(table(df, cols))
    story.append(Spacer(1, 8))
    story.append(Paragraph(note or NOTE, styles["Italic"]))

    def footer(canvas, doc_):
        canvas.setFont("Helvetica", 7)
        canvas.drawRightString(landscape(A4)[0] - 10 * mm, 6 * mm, f"Page {doc_.page}")
        canvas.drawString(10 * mm, 6 * mm, f"As On {as_on}")
    doc.build(story, onFirstPage=footer, onLaterPages=footer)
    return path
