@echo off
chcp 65001 >nul
cd /d "%~dp0"
set APP_ENV=development
set DATABASE_URL=sqlite:///./binhminh.sqlite3
set ALLOWED_HOSTS=localhost,127.0.0.1
if not exist .venv\Scripts\python.exe (echo Chay 00_CAI_DAT_WINDOWS.bat truoc. & pause & exit /b 1)
if not exist binhminh.sqlite3 (
 .venv\Scripts\python.exe -m app.admin || exit /b 1
)
start "" http://127.0.0.1:8000
.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
pause
