@echo off
rem KuzeyMarketQA web arayuzu: cift tiklayin (veya bu klasorde "web.cmd" yazin).
rem Pencere acik kaldigi sure boyunca sunucu calisir; kapatmak icin pencereyi kapatin veya Ctrl+C.
cd /d "%~dp0"
set PYTHONUTF8=1
set PYTHONIOENCODING=utf-8
python web.py --db eval\data\ecommerce_dev.db --port 8765 --open %*
if errorlevel 1 pause
