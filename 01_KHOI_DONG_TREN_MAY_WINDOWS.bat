@echo off
chcp 65001 >nul
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (py -3 -m venv .venv || goto :error)
".venv\Scripts\python.exe" -m pip install -r requirements.txt || goto :error
if not exist "binhminh.sqlite3" (
 echo LAN DAU: Hay thiet lap tai khoan quan tri.
 ".venv\Scripts\python.exe" -m app.admin || goto :error
)
start "" "http://127.0.0.1:8000"
".venv\Scripts\python.exe" -m uvicorn app.main:app --host 127.0.0.1 --port 8000
pause
exit /b 0
:error
echo Loi khoi dong. Kiem tra Python va ket noi Internet de cai goi.
pause
exit /b 1
