@echo off

REM Start AI Analysis API Server
REM URL: http://localhost:3334

echo Starting AI Analysis API Server...
echo URL: http://localhost:3334
echo.
echo API Endpoints:
echo   POST /api/analyze - Run AI analysis
echo   GET  /api/health  - Health check
echo.
echo Press Ctrl+C to stop
echo.

.venv\Scripts\python.exe ai_analysis_api.py
