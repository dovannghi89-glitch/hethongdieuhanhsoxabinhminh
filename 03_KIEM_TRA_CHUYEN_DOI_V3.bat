@echo off
chcp 65001 >nul
cd /d "%~dp0"
set APP_ENV=development
set DATABASE_URL=sqlite:///./binhminh.sqlite3
set ALLOWED_HOSTS=localhost,127.0.0.1
.venv\Scripts\python.exe -m app.migrate_v3
pause
