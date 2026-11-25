@echo off
start "TRILLZZ Autopilot" /min powershell.exe -NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File "%~dp0run-autopilot.ps1"
