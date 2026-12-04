"""Parsers for the three Pak-Qatar daily reports.

1. Agency Structure Report (PQ_AM_MIS_005)  -> hierarchy (agent, designation, branch, manager)
2. Daily MBS Business Retention Report      -> Manager (010307) and Consultant (010308)
3. Product Wise Business Report             -> Manager (010330) and Consultant

Every parser returns a pandas DataFrame keyed by agent_code.
"""
import re
import subprocess
import pandas as pd
import pdfplumber

CODE = re.compile(r"\bA\d{7}\b")
NUM = re.compile(r"^\(?-?[\d,]+(?:\.\d+)?\)?$")

# The four South regions the sales team works with.
REGION_CODES = {"RG08": "Karachi Region 1", "RG12": "Karachi Region 2",
                "RG16": "Karachi Region 3", "RG09": "Hyderabad Region"}
REGIONS = list(REGION_CODES.values())


def to_num(s):
    s = s.strip()
    if not s:
        return 0.0
    neg = s.startswith("(") and s.endswith(")")
    v = float(s.strip("()").replace(",", ""))
    return -v if neg else v


def _pdftotext():
    """pdftotext from the PATH, or the copy bundled in tools/poppler (Windows local setup)."""
    import os
    from pathlib import Path
    exe = Path(__file__).parent / "tools" / "poppler" / "Library" / "bin" / "pdftotext.exe"
    return str(exe) if os.name == "nt" and exe.exists() else "pdftotext"


def pdf_text(path):
    out = subprocess.run([_pdftotext(), "-layout", "-enc", "UTF-8", str(path), "-"],
                         capture_output=True, check=True,
                         creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)).stdout
    return out.decode("utf-8", errors="replace")


def norm_branch(name, strip_code=True):
    """'KHI19-Buraq Branch, Karachi' / 'BURAQ BRANCH, KARACHI' -> 'buraq branch karachi'"""
    name = name.strip()
    if strip_code:
        name = re.sub(r"^[A-Z]+\d*-", "", name)
    return re.sub(r"[^a-z0-9]+", " ", name.lower()).strip()


def detect_type(path):
    """Return 'agency', 'retention' or 'product' plus the level (manager/consultant)."""
    head = pdf_text(path)[:3000].lower()
    if "agency structure" in head or "ageny structure" in head or "pq_am_mis_005" in head:
        return "agency", None
    level = "manager" if "- manager" in head else "consultant"
    if "retention" in head:
        return "retention", level
    if "product wise" in head:
        return "product", level
    raise ValueError(f"Could not recognise report type of {path}")


# ---------------------------------------------------------------- Agency
AGENCY_ROW = re.compile(
    r"^\s*\d+\s+(?P<code>A\d{7})\s+(?P<name>.+?)\s{2,}(?P<desig>[A-Za-z .&/-]+?)\s{2,}"
    r".*?(?P<mgr>A\d{7})\s+(?P<mgr_name>.+?)\s{2,}(?P<join>\d\d/\d\d/\d{4})"
    r"(?:\s+(?P<last>\d\d/\d\d/\d{4}))?")


def parse_agency(path):
    text = pdf_text(path)
    m = re.search(r"Region:\s*(RG\d+)", text)
    region_code = m.group(1) if m else None
    region = REGION_CODES.get(region_code, region_code)
    rows, branch_code, branch = [], None, None
    for line in text.splitlines():
        b = re.match(r"^Branch:\s*(\S+)\s+(.+?)\s*$", line)
        if b:
            branch_code, branch = b.group(1), b.group(2).strip()
            continue
        r = AGENCY_ROW.match(line)
        if r:
            rows.append(dict(
                agent_code=r["code"], agent_name=re.sub(r"\s*\(A\)$", "", r["name"]).strip(),
                designation=r["desig"].strip(), manager_code=r["mgr"],
                manager_name=r["mgr_name"].strip().title(), joining_date=r["join"],
                last_desig_date=r["last"], branch_code=branch_code, branch=branch.title(),
                region_code=region_code, region=region))
    return pd.DataFrame(rows)


# ---------------------------------------------------------------- Retention
RET_COLS_MGR = ["mtd_new_business", "mtd_withdrawal", "mtd_increase", "ytd_new_business",
                "ytd_withdrawal", "ytd_increase", "avg_aum_monthly", "strength", "producers"]
RET_COLS_CONS = RET_COLS_MGR[:7]


def _as_on(text):
    m = re.search(r"As On\s*:\s*(\d\d-[A-Z]{3}-\d{4})", text)
    return m.group(1) if m else None


def parse_retention(path, level):
    text = pdf_text(path)
    cols = RET_COLS_MGR if level == "manager" else RET_COLS_CONS
    rows, region, branch = [], None, None
    for line in text.splitlines():
        s = line.strip()
        if not s:
            continue
        if re.match(r"^[A-Za-z ]*Region(\s+\d)?$", s):
            region = s
            continue
        r = re.match(r"^(A\d{7})\s+(.+?)\s{2,}(.+?)\s{2,}(.*)$", s)
        if r:
            nums = re.split(r"\s{2,}", r.group(4).strip())
            if len(nums) != len(cols) or not all(NUM.match(n) for n in nums):
                raise ValueError(f"Unexpected retention row in {path}: {s}")
            row = dict(agent_code=r.group(1), agent_name=r.group(2).strip(),
                       designation=r.group(3).strip(), region=region, branch=branch)
            row.update({c: to_num(n) for c, n in zip(cols, nums)})
            rows.append(row)
            continue
        if line[:1] not in (" ",) and "Total" not in s and s not in ("South",) \
                and not s.startswith(("PAK-QATAR", "Page")):
            branch = s  # branch header lines start at column 0
    df = pd.DataFrame(rows)
    df["as_on"] = _as_on(text)
    return df


# ---------------------------------------------------------------- Product wise
PRODUCTS = ["MBT", "Regular", "LKP", "AMC", "VPS"]


def _product_columns():
    cols = []
    for period in ("mtd", "ytd"):
        for p in PRODUCTS:
            cols += [f"{period}_{p.lower()}_cases", f"{period}_{p.lower()}_contribution"]
        cols.append(f"{period}_vps_govt_contribution")
    return cols


PRODUCT_COLS = _product_columns()


def parse_product(path, level):
    """Columns are positional and cells can be blank, so assign each number to the
    header column whose right edge is closest to the number's right edge."""
    rows, region, branch, as_on = [], None, None, None
    with pdfplumber.open(path) as pdf:
        for page in pdf.pages:
            words = page.extract_words()
            if as_on is None:
                as_on = _as_on(page.extract_text() or "")
            lines = {}
            for w in words:
                lines.setdefault(round(w["top"] / 3), []).append(w)
            header_x = None
            for key in sorted(lines):
                ws = sorted(lines[key], key=lambda w: w["x0"])
                texts = [w["text"] for w in ws]
                if "Cases" in texts and "Contribution" in texts:
                    header_x = [w["x1"] for w in ws if w["text"] in ("Cases", "Contribution")]
                    assert len(header_x) == len(PRODUCT_COLS), len(header_x)
                    continue
                line = " ".join(texts)
                if header_x is None:
                    continue
                if CODE.fullmatch(texts[0]):
                    nums = [w for w in ws if NUM.match(w["text"]) and w["x0"] > 380]
                    label = [w["text"] for w in ws[1:] if w["x0"] < 380]
                    desig_ws = [w for w in ws[1:] if 200 < w["x0"] < 380]
                    name_ws = [w for w in ws[1:] if w["x0"] <= 200]
                    row = dict(agent_code=texts[0], agent_name=" ".join(w["text"] for w in name_ws),
                               designation=" ".join(w["text"] for w in desig_ws),
                               region=region, branch=branch)
                    row.update({c: 0.0 for c in PRODUCT_COLS})
                    for w in nums:
                        i = min(range(len(header_x)), key=lambda i: abs(header_x[i] - w["x1"]))
                        row[PRODUCT_COLS[i]] = to_num(w["text"])
                    rows.append(row)
                elif "Total" in line or ws[0]["x0"] > 150:
                    continue
                elif re.match(r"^[A-Za-z ]*Region(\s+\d)?$", line):
                    region = line
                elif line not in ("South",) and not NUM.match(texts[0]):
                    branch = line
    df = pd.DataFrame(rows)
    df["as_on"] = as_on
    return df


def parse_any(path):
    kind, level = detect_type(path)
    if kind == "agency":
        return kind, level, parse_agency(path)
    if kind == "retention":
        return kind, level, parse_retention(path, level)
    return kind, level, parse_product(path, level)
