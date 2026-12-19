@echo off
title Maestro Double-Safety Vision Guardian
cd /d "%~dp0"
echo ====================================================================
echo   MAESTRO DOUBLE-SAFETY VISION GUARDIAN (KUKA LBR iisy 6 R1300)
echo   Web Supervisor Console: http://127.0.0.1:8000
echo ====================================================================
echo.
echo Starting with default camera (0).
echo To add a smartphone camera, run e.g.:
echo   python maestro_safety_guard.py --cameras 0 1
echo   python maestro_safety_guard.py --cameras 0 http://PHONE_IP:8080/video
echo.
start "" "http://127.0.0.1:8000"
python maestro_safety_guard.py --cameras 0 --bridge iiqworks
pause
