@echo off
cd /d "%~dp0.."
python workers\forward_calendar_fetch.py >> evidence\runtime\forward-calendar.log 2>&1
python workers\data_failover.py >> evidence\runtime\forward-calendar.log 2>&1
python workers\control_room_sync.py >> evidence\runtime\forward-calendar.log 2>&1
