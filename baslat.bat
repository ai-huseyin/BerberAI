@echo off
chcp 65001 >nul
echo ============================================================
echo   Barber Platform - Tek Tikla Baslatma
echo   Backend (8000) + Admin Panel (3003) + Flutter Web (8080)
echo ============================================================
echo.

start "Barber Backend (8000)" cmd /k "cd /d ""%~dp0backend"" && .\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload"
timeout /t 2 /nobreak >nul

start "Barber Admin Panel (3003)" cmd /k "cd /d ""%~dp0admin"" && npm run dev -- -p 3003"
timeout /t 2 /nobreak >nul

start "Barber Flutter Web (8080)" cmd /k "cd /d ""%~dp0mobile"" && flutter run -d chrome --web-port=8080"

echo Tum servisler ayri pencerelerde baslatildi.
echo - Backend API: http://127.0.0.1:8000/docs
echo - Admin Panel: http://localhost:3003
echo - Flutter Web: http://localhost:8080
echo.
pause
