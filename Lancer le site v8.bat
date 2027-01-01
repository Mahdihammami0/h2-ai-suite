@echo off
title H2 AI Suite VERSION 8
cd /d "%~dp0"
curl.exe -s -m 2 -o nul http://localhost:8580/_stcore/health
if not errorlevel 1 goto deja
echo Le site va s ouvrir dans le navigateur :
echo http://localhost:8580
echo Ne fermez pas cette fenetre tant que vous utilisez le site.
echo.
python -m streamlit run ayoub_v8.py --server.port 8580
if not errorlevel 1 goto fin
echo.
echo Le site ne s est pas lance. Si un module manque, tapez :
echo python -m pip install -U -r requirements.txt
pause
goto fin
:deja
start "" http://localhost:8580
:fin
