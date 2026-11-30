@echo off
chcp 65001 >nul
cd /d "%~dp0"
py -3 -m venv .venv || goto error
.venv\Scripts\python.exe -m pip install -r requirements.txt || goto error
echo Cai dat xong. Chay 01_KHOI_DONG_TREN_MAY_WINDOWS.bat.
pause
exit /b 0
:error
pause
exit /b 1
