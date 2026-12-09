@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo Reading 1C and rebuilding the page. This takes about a minute...
python refresh.py
echo.
echo Done. Open or reload the page in the main folder. Details are in refresh_log.txt
pause
