@echo off
cd /d D:\rili
if not exist H:\ timeout /t 5 /nobreak >nul
"D:\Python310\python.exe" backup_to_drive.py >> backup.log 2>&1
