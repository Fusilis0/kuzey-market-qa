@echo off
rem KuzeyMarketQA web arayuzu: cift tiklayin (veya bu klasorde "web.cmd" yazin).
rem Pencere acik kaldigi sure boyunca sunucu calisir; kapatmak icin pencereyi kapatin veya Ctrl+C.
rem EVREN_API_KEY tanimliysa gelistirme saglayicisi (EVREN, ucretsiz) kullanilir; degilse ortam
rem degiskeni onceligine gore OpenRouter secilir.
cd /d "%~dp0"
set PYTHONUTF8=1
set PYTHONIOENCODING=utf-8
if defined EVREN_API_KEY if not defined KUZEYQA_PROVIDER set KUZEYQA_PROVIDER=evren
python web.py --db eval\data\ecommerce_dev.db --port 8765 --open %*
if errorlevel 1 pause
