@echo off

REM One-click start: AI API + MCP server

if not exist ".venv\Scripts\python.exe" (
  echo [ERROR] .venv not found. Please run setup first.
  pause
  exit /b 1
)

echo Starting TrendRadar services...

REM AI API + Control Home
start "AI API" .venv\Scripts\python.exe ai_analysis_api.py

echo Control Home: http://localhost:3334

echo Starting MCP Server...
start "MCP Server" .venv\Scripts\python.exe -m mcp_server.server --transport http --host 0.0.0.0 --port 3333

echo MCP: http://localhost:3333/mcp

echo Done.
