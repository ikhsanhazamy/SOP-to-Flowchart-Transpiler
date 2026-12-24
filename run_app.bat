@echo off
cd /d "%~dp0"
echo ============================================================
echo   SOP-to-Flowchart Transpiler (NLP Agent)
echo   Membuka Web UI di http://127.0.0.1:8000/
echo   Tekan CTRL + C di jendela ini untuk menghentikan server.
echo ============================================================
echo.
start "" cmd /c "timeout /t 3 /nobreak >nul && start http://127.0.0.1:8000/"
".venv\Scripts\python.exe" -m uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 8000
pause
