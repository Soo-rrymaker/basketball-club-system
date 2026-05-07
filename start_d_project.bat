@echo off
chcp 936 >nul
title Basketball Club System Launcher

echo ========================================
echo   Basketball Club System - D Drive Startup
echo ========================================
echo.

REM Check if D drive project exists
if not exist "D:\projects\basketball-club-system\" (
    echo Error: D drive project not found!
    echo Please run migration script first
    pause
    exit /b 1
)

echo Project Location: D:\projects\basketball-club-system
echo.

set "PROJECT_ROOT=D:\projects\basketball-club-system"
set "VENV_PYTHON=%PROJECT_ROOT%\.venv\Scripts\python.exe"
set "PYTHON_CMD=python"

if exist "%VENV_PYTHON%" (
    set "PYTHON_CMD=%VENV_PYTHON%"
    echo Using project virtual environment: %VENV_PYTHON%
) else (
    echo Virtual environment not found, falling back to system Python.
)
echo.

REM Start Django backend server
echo [1/2] Starting Django backend server (port: 8001)...
start "Django Server" cmd /k "chcp 936 >nul && title Django Server && cd /d "%PROJECT_ROOT%" && "%PYTHON_CMD%" manage.py runserver 0.0.0.0:8001"
timeout /t 3 /nobreak >nul

REM Start Vue frontend server
echo [2/2] Starting Vue frontend server (port: 8080)...
start "Vue Frontend" cmd /k "chcp 936 >nul && title Vue Frontend && cd /d "%PROJECT_ROOT%\frontend" && npm run serve"

echo.
echo ========================================
echo   System Startup Complete!
echo.
echo   Access URLs:
echo   Frontend: http://localhost:8080
echo   Backend API: http://localhost:8001
echo   Admin Panel: http://localhost:8001/admin
echo.
echo   Press any key to open browser...
echo ========================================
pause >nul

REM Open browser
start http://localhost:8080
