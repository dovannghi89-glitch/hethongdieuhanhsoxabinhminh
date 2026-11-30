@echo off
chcp 65001 >nul
cd /d "%~dp0"
set /p DEST=Nhap duong dan tep sao luu moi (.sqlite3): 
if "%DEST%"=="" exit /b 1
.venv\Scripts\python.exe -m app.sqlite_backup backup binhminh.sqlite3 "%DEST%"
pause
