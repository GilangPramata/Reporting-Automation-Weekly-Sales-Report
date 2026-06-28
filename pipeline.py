#!/usr/bin/env python3
"""
Reporting Automation Pipeline — Portfolio 4
-------------------------------------------
ONE COMMAND refreshes the entire weekly report:

    python pipeline.py                       # uses latest week in the data
    python pipeline.py --asof 2018-12-30     # report "as of" a chosen week
    python pipeline.py --input data/new.csv  # point at a fresh weekly extract

It performs: IMPORT -> TRANSFORM (clean) -> AGGREGATE (KPIs, pivots, inventory)
-> EXPORT (JSON for dashboard, formatted Excel report, refreshed HTML dashboard).

Replaces the manual copy-paste-into-Excel weekly routine.
"""
import argparse, json, sys, time, datetime as dt
from pathlib import Path
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "data"
TEMPLATE = ROOT / "dashboard_template.html"

NON_NULL_KEY = "Order Date"

# ----------------------------------------------------------------------
# 1. IMPORT
# ----------------------------------------------------------------------
def load_raw(path: Path) -> pd.DataFrame:
    df = pd.read_csv(path)
    return df

# ----------------------------------------------------------------------
# 2. TRANSFORM (clean) — same rules as the source-of-truth pipeline
# ----------------------------------------------------------------------
def clean(df: pd.DataFrame) -> pd.DataFrame:
    n0 = len(df)
    df = df.drop_duplicates()
    df = df[df[NON_NULL_KEY].notna()].copy()           # drop junk rows
    df["Order Date"] = pd.to_datetime(df["Order Date"], format="%m/%d/%Y", errors="coerce")
    df = df[df["Order Date"].notna()]
    for c in ["Sales", "Profit", "Discount"]:
        df[c] = pd.to_numeric(df[c], errors="coerce").round(2)
    df["Quantity"] = pd.to_numeric(df["Quantity"], errors="coerce").fillna(0).astype(int)
    for c in ["Category", "Sub-Category", "Region", "Product Name", "Customer Name"]:
        df[c] = df[c].astype(str).str.strip().str.replace(r"\s+", " ", regex=True)
    df["Week"] = df["Order Date"].dt.to_period("W-SUN").apply(lambda p: p.start_time.date())
    df["Month"] = df["Order Date"].dt.to_period("M").astype(str)
    df = df.dropna(subset=["Sales", "Profit"]).reset_index(drop=True)
    return df, n0

# ----------------------------------------------------------------------
# 3. AGGREGATE
# ----------------------------------------------------------------------
def kpi_block(d: pd.DataFrame) -> dict:
    return dict(
        sales=round(float(d["Sales"].sum()), 2),
        profit=round(float(d["Profit"].sum()), 2),
        orders=int(d["Order ID"].nunique()),
        units=int(d["Quantity"].sum()),
    )

def pct_delta(cur, prev):
    if prev in (0, None):
        return None
    return round((cur - prev) / prev * 100, 1)

def build_report(df: pd.DataFrame, asof: dt.date) -> dict:
    weeks = sorted(df["Week"].unique())
    weeks = [w for w in weeks if w <= asof]
    if not weeks:
        raise SystemExit("No data on or before the as-of date.")
    cur_w, prev_w = weeks[-1], (weeks[-2] if len(weeks) > 1 else None)

    cur = df[df["Week"] == cur_w]
    prev = df[df["Week"] == prev_w] if prev_w else cur.iloc[0:0]
    k_cur, k_prev = kpi_block(cur), kpi_block(prev)

    R = {}
    R["meta"] = dict(
        refreshed_at=dt.datetime.now().strftime("%Y-%m-%d %H:%M"),
        asof=str(asof), current_week=str(cur_w),
        prior_week=str(prev_w) if prev_w else None,
        weeks_in_data=len(weeks),
        date_min=str(df["Order Date"].min().date()),
        date_max=str(df["Order Date"].max().date()),
    )
    R["kpi"] = {
        "sales":   {"value": k_cur["sales"],  "delta": pct_delta(k_cur["sales"],  k_prev["sales"])},
        "profit":  {"value": k_cur["profit"], "delta": pct_delta(k_cur["profit"], k_prev["profit"])},
        "orders":  {"value": k_cur["orders"], "delta": pct_delta(k_cur["orders"], k_prev["orders"])},
        "units":   {"value": k_cur["units"],  "delta": pct_delta(k_cur["units"],  k_prev["units"])},
    }
    R["ytd"] = kpi_block(df[df["Order Date"].dt.year == cur_w.year])

    # Weekly trend (last 26 weeks)
    wk = (df[df["Week"].isin(weeks)].groupby("Week")
          .agg(sales=("Sales", "sum"), profit=("Profit", "sum"),
               orders=("Order ID", "nunique"), units=("Quantity", "sum")).reset_index())
    wk = wk.tail(26)
    R["weekly"] = [{"week": str(r.Week), "sales": round(r.sales), "profit": round(r.profit),
                    "orders": int(r.orders), "units": int(r.units)} for r in wk.itertuples()]

    # Pivots — current week breakdowns
    def breakdown(col):
        g = (cur.groupby(col).agg(sales=("Sales", "sum"), profit=("Profit", "sum")).reset_index()
             .sort_values("sales", ascending=False))
        return [{"name": getattr(r, col.replace("-", "_")) if hasattr(r, col.replace("-", "_")) else r[1],
                 "sales": round(r.sales), "profit": round(r.profit)} for r in g.itertuples(index=False, name=None)] \
               if False else \
               [{"name": str(r[0]), "sales": round(r[1]), "profit": round(r[2])} for r in g.itertuples(index=False, name=None)]
    R["by_region"] = breakdown("Region")
    R["by_category"] = breakdown("Category")

    # Inventory (real weekly velocity + SIMULATED stock-on-hand) -> reorder alerts
    R["inventory"] = build_inventory(df, weeks)
    R["alerts"] = sum(1 for x in R["inventory"] if x["status"] != "OK")
    return R

def build_inventory(df: pd.DataFrame, weeks) -> list:
    """Velocity is REAL (units sold/week, last 12 weeks). Stock-on-hand is SIMULATED."""
    recent = df[df["Week"].isin(weeks[-12:])]
    vel = (recent.groupby("Sub-Category")["Quantity"].sum() / max(len(weeks[-12:]), 1)).round(1)
    rng = np.random.default_rng(42)                      # deterministic simulation
    rows = []
    for sub, v in vel.items():
        v = float(v)
        weeks_cover_target = float(rng.uniform(1.0, 6.0))
        stock = int(round(v * weeks_cover_target))
        cover = round(stock / v, 1) if v > 0 else None
        status = "OK"
        if cover is not None:
            if cover < 1.5:  status = "REORDER"
            elif cover < 3:  status = "LOW"
        rows.append(dict(sub_category=sub, weekly_velocity=round(v, 1),
                         stock_on_hand=stock, weeks_cover=cover, status=status))
    rows.sort(key=lambda r: (r["weeks_cover"] if r["weeks_cover"] is not None else 999))
    return rows

# ----------------------------------------------------------------------
# 4. EXPORT
# ----------------------------------------------------------------------
def write_json(R, path):
    json.dump(R, open(path, "w"), indent=1, default=str)

def render_dashboard(R, template, out):
    if not template.exists():
        return False
    html = template.read_text().replace("__DATA__", json.dumps(R, default=str))
    out.write_text(html)
    return True

def write_excel(df, R, path):
    from openpyxl import Workbook
    from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
    from openpyxl.utils import get_column_letter
    INK, LIGHT, WHITE = "12243B", "F4F6FA", "FFFFFF"
    thin = Side(style="thin", color="E2E7EE"); border = Border(thin, thin, thin, thin)
    HF = Font(name="Arial", bold=True, color=WHITE, size=10); TF = Font(name="Arial", size=10)
    wb = Workbook()

    def hdr(ws, row, n):
        for c in range(1, n + 1):
            cell = ws.cell(row, c); cell.font = HF; cell.fill = PatternFill("solid", fgColor=INK)
            cell.alignment = Alignment(horizontal="center"); cell.border = border

    def sheet(name, heads, rows, fmts, widths=None):
        ws = wb.create_sheet(name)
        for j, h in enumerate(heads, 1): ws.cell(1, j, h)
        hdr(ws, 1, len(heads))
        for i, r in enumerate(rows, 2):
            for j, (v, f) in enumerate(zip(r, fmts), 1):
                c = ws.cell(i, j, v); c.font = TF; c.border = border; c.number_format = f
                if j > 1: c.alignment = Alignment(horizontal="right")
            if i % 2 == 0:
                for j in range(1, len(heads) + 1): ws.cell(i, j).fill = PatternFill("solid", fgColor=LIGHT)
        for j, h in enumerate(heads, 1):
            ws.column_dimensions[get_column_letter(j)].width = (widths[j-1] if widths else max(13, len(h)+4))
        ws.freeze_panes = "A2"; return ws

    # Cover / KPI sheet
    ws = wb.active; ws.title = "Weekly Report"
    ws["A1"] = "Weekly Sales Report (auto-generated)"; ws["A1"].font = Font(name="Arial", bold=True, size=14, color=INK)
    ws["A2"] = f"Refreshed {R['meta']['refreshed_at']}  ·  week of {R['meta']['current_week']}  ·  prior week {R['meta']['prior_week']}"
    ws["A2"].font = Font(name="Arial", size=9, color="697587")
    kp = [("Sales", R["kpi"]["sales"], "$#,##0"), ("Profit", R["kpi"]["profit"], "$#,##0"),
          ("Orders", R["kpi"]["orders"], "#,##0"), ("Units", R["kpi"]["units"], "#,##0")]
    ws.cell(4,1,"KPI (current week)").font=HF; ws.cell(4,2,"Value").font=HF; ws.cell(4,3,"WoW %").font=HF
    for c in (1,2,3): ws.cell(4,c).fill=PatternFill("solid",fgColor=INK); ws.cell(4,c).border=border
    for i,(lab,obj,fmt) in enumerate(kp,5):
        ws.cell(i,1,lab).font=Font(name="Arial",bold=True,size=10); ws.cell(i,1).border=border
        v=ws.cell(i,2,obj["value"]); v.font=TF; v.number_format=fmt; v.border=border; v.alignment=Alignment(horizontal="right")
        d=ws.cell(i,3,(obj["delta"]/100 if obj["delta"] is not None else None)); d.font=TF; d.number_format="+0.0%;-0.0%"; d.border=border; d.alignment=Alignment(horizontal="right")
        if i%2==0:
            for c in (1,2,3): ws.cell(i,c).fill=PatternFill("solid",fgColor=LIGHT)
    ws.column_dimensions["A"].width=20; ws.column_dimensions["B"].width=14; ws.column_dimensions["C"].width=10

    sheet("Sales by Week", ["Week","Sales","Profit","Orders","Units"],
          [(w["week"], w["sales"], w["profit"], w["orders"], w["units"]) for w in R["weekly"]],
          ["@","$#,##0","$#,##0","#,##0","#,##0"])
    sheet("Sales by Region", ["Region","Sales","Profit"],
          [(r["name"], r["sales"], r["profit"]) for r in R["by_region"]], ["@","$#,##0","$#,##0"])
    sheet("Sales by Category", ["Category","Sales","Profit"],
          [(r["name"], r["sales"], r["profit"]) for r in R["by_category"]], ["@","$#,##0","$#,##0"])
    sheet("Inventory Reorder", ["Sub-Category","Weekly Velocity","Stock on Hand*","Weeks Cover","Status"],
          [(r["sub_category"], r["weekly_velocity"], r["stock_on_hand"], r["weeks_cover"], r["status"]) for r in R["inventory"]],
          ["@","#,##0.0","#,##0","#,##0.0","@"], widths=[18,15,15,13,12])
    wb["Inventory Reorder"].cell(len(R["inventory"])+3,1,"*Stock on hand is simulated; velocity is from real sales.").font=Font(name="Arial",italic=True,size=8,color="697587")
    wb.save(path)

# ----------------------------------------------------------------------
# MAIN
# ----------------------------------------------------------------------
def main():
    ap = argparse.ArgumentParser(description="Refresh the weekly sales report.")
    ap.add_argument("--input", default=str(DATA / "superstore_raw.csv"))
    ap.add_argument("--asof", default=None, help="YYYY-MM-DD (default: latest week in data)")
    args = ap.parse_args()

    t0 = time.time()
    print("[1/4] Importing  :", args.input)
    raw = load_raw(Path(args.input))
    print(f"        {len(raw):,} rows read")

    print("[2/4] Transforming (clean + feature build)")
    df, n0 = clean(raw)
    print(f"        {len(df):,} clean rows ({n0-len(df):,} removed)")

    asof = (pd.to_datetime(args.asof).date() if args.asof else df["Order Date"].max().date())
    print("[3/4] Aggregating KPIs / pivots / inventory  (as of", asof, ")")
    R = build_report(df, asof)

    print("[4/4] Exporting refreshed outputs")
    write_json(R, DATA / "report_data.json")
    write_excel(df, R, ROOT / "Weekly_Sales_Report.xlsx")
    ok = render_dashboard(R, TEMPLATE, ROOT / "Weekly_Report_Dashboard.html")

    print(f"        report_data.json, Weekly_Sales_Report.xlsx" + (", Weekly_Report_Dashboard.html" if ok else ""))
    print(f"\nDONE in {time.time()-t0:0.1f}s  |  week {R['meta']['current_week']}  "
          f"Sales ${R['kpi']['sales']['value']:,.0f} ({R['kpi']['sales']['delta']:+}% WoW)  "
          f"|  {R['alerts']} inventory alerts")

if __name__ == "__main__":
    main()
