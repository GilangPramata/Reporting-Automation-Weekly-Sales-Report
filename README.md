# Reporting Automation Weekly Sales Report

Replaces a manual weekly sales-reporting routine (export → copy-paste → refresh pivots →
reformat) with a **single-command pipeline** that imports a fresh extract, transforms it, and
refreshes the Excel report and dashboard together. Built on the Portfolio 1 **Superstore** data.

## What this delivers
| Outcome | Result |
|---|---|
| Refresh time | **~75 min → under 1 second** |
| Estimated saving | **~65 hours / year** |
| Manual copy-paste | **Eliminated** (one source of truth) |
| Inventory reorder check | **Automatic** alerts each refresh |

## One command refreshes everything
```bash
python pipeline.py                    # latest week in the data
python pipeline.py --asof 2018-06-30  # report "as of" any week
python pipeline.py --input new.csv    # a fresh weekly extract
```
Each run regenerates: `data/report_data.json`, `Weekly_Sales_Report.xlsx`, and
`Weekly_Report_Dashboard.html` — KPIs (Sales, Profit, Orders, Units), week-over-week deltas,
regional/category breakdowns, and inventory reorder alerts.

## Schedule it (hands-off weekly report)
- **Linux / macOS (cron):** `0 7 * * 1 /path/to/run_weekly_report.sh`
- **Windows (Task Scheduler):** weekly trigger on `run_weekly_report.bat`
- **Power BI / Excel:** paste `power_query.m` into the Advanced Editor, then enable Scheduled Refresh.

## Contents
| File | Description |
|---|---|
| `pipeline.py` | The automation engine: import → transform → aggregate → export |
| `run_weekly_report.sh` / `.bat` | One-click runners with cron / Task Scheduler instructions |
| `power_query.m` | Power Query (M) transform for the Excel / Power BI path |
| `queries.sql` | PostgreSQL views the dashboard / Power BI refresh against |
| `Weekly_Report_Dashboard.html` | Auto-refresh dashboard (regenerated each run) |
| `Weekly_Sales_Report.xlsx` | Auto-generated Excel report (KPIs + pivot-style sheets + inventory) |
| `Reporting_Automation.ipynb` | Notebook documenting & demonstrating the pipeline (pre-executed) |
| `Executive_Summary.pdf` | Architecture, impact, insights & recommendations |
| `data/superstore_raw.csv` | Source weekly extract (Superstore) |
| `requirements.txt` | Python dependencies |

## KPIs in the report
**Sales · Profit · Orders · Units** (current week + WoW delta), weekly trend (26 weeks),
sales by region & category, and an **Inventory reorder panel**.

> Notes: (1) the dashboard is interactive HTML — a substitute for the proprietary Power BI
> .pbix format; the included Power Query (M) and SQL give the native Power BI refresh path.
> (2) The dataset has no stock field, so **inventory stock-on-hand is simulated** while the
> weekly sales velocity that drives reorder alerts is computed from real sales.

## Tools
Python (pandas, numpy, openpyxl) · SQL (PostgreSQL) · Power Query (M) · Excel · HTML / Chart.js
