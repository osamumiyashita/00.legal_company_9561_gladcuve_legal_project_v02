@echo off
chcp 65001 > nul
echo =============================================
echo  GladCube Legal - Starting Server
echo  URL: http://localhost:8561
echo =============================================
echo.

REM Check if output.html exists; if not, run init
if not exist "%~dp0output.html" (
    echo [INFO] First run detected. Running initial import...
    python "%~dp0.config\scripts\pipeline.py" --init
    echo.
)

echo [INFO] Starting Flask server on port 8561...
echo [INFO] Press Ctrl+C to stop.
echo.

REM Open browser after 2-second delay
start "" cmd /c "timeout /t 2 /nobreak > nul && start http://localhost:8561"

REM Start server
python "%~dp0.config\scripts\server.py"
