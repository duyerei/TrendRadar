@echo off
chcp 65001 >nul

REM 快速启动 TrendRadar MCP HTTP 服务器（绕过 uv run）
REM 地址: http://localhost:3333/mcp

echo 正在启动 MCP HTTP 服务器...
echo 访问地址: http://localhost:3333/mcp
echo 按 Ctrl+C 停止服务
echo.

"%~dp0.venv\Scripts\python.exe" -m mcp_server.server --transport http --host 0.0.0.0 --port 3333
