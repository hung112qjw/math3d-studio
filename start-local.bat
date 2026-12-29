@echo off
chcp 65001 >nul
echo ====================================================
echo   Math3D Studio - Khoi dong Localhost Full Stack
echo ====================================================
echo.
start "Math3D Backend (FastAPI :8000)" cmd /k "cd /d D:\math3d-studio\backend && .venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload"
timeout /t 2 /nobreak >nul
start "Math3D Frontend (Vite :5173)" cmd /k "cd /d D:\math3d-studio\frontend && npm.cmd run dev"
timeout /t 2 /nobreak >nul
echo Da mo 2 cua so Backend (:8000) va Frontend (:5173).
echo Hay truy cap: http://localhost:5173
pause
