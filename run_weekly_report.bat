@echo off
REM Weekly Sales Report — one-click refresh (Windows)
REM Usage:  run_weekly_report.bat  [optional: path to a fresh weekly CSV extract]
cd /d "%~dp0"

set INPUT=%1
if "%INPUT%"=="" set INPUT=data\superstore_raw.csv

echo Refreshing weekly report from: %INPUT%
python pipeline.py --input "%INPUT%"
echo Done. Open Weekly_Report_Dashboard.html and Weekly_Sales_Report.xlsx

REM -------------------------------------------------------------------------
REM SCHEDULE IT with Windows Task Scheduler (run every Monday 07:00):
REM
REM   schtasks /create /tn "WeeklySalesReport" /tr "%~dp0run_weekly_report.bat" ^
REM            /sc weekly /d MON /st 07:00
REM
REM That single scheduled task replaces the manual weekly copy-paste routine.
REM -------------------------------------------------------------------------
