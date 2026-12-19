@echo off
title Maestro Double-Safety (Smartphone Iriun USB Camera)
cd /d "%~dp0"
start "" "http://127.0.0.1:8000"
python maestro_safety_guard.py --cameras 1 --bridge iiqworks
pause
