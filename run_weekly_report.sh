#!/usr/bin/env bash
# Weekly Sales Report — one-click refresh (macOS / Linux)
# Usage:  ./run_weekly_report.sh  [optional: path to a fresh weekly CSV extract]
set -euo pipefail
cd "$(dirname "$0")"

INPUT="${1:-data/superstore_raw.csv}"
echo "Refreshing weekly report from: $INPUT"
python3 pipeline.py --input "$INPUT"
echo "Done. Open Weekly_Report_Dashboard.html and Weekly_Sales_Report.xlsx"

# ---------------------------------------------------------------------------
# SCHEDULE IT (run every Monday 07:00). Add this line to your crontab
# (run: crontab -e):
#
#   0 7 * * 1  /full/path/to/run_weekly_report.sh >> /full/path/to/refresh.log 2>&1
#
# That single scheduled job replaces the manual weekly copy-paste routine.
# ---------------------------------------------------------------------------
