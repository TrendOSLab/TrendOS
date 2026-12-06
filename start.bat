@echo off
chcp 65001 >nul
cd /d "%~dp0"

set PORT=8787
if not "%XPULSE_PORT%"=="" set PORT=%XPULSE_PORT%

if not exist ".venv\Scripts\python.exe" (
  echo [TrendOS] 正在创建 Python 虚拟环境 (.venv)...
  python -m venv .venv
)

.venv\Scripts\python.exe -c "import fastapi, uvicorn, httpx, bs4" >nul 2>&1
if errorlevel 1 (
  echo [TrendOS] 首次运行，正在安装依赖 (requirements.txt)...
  .venv\Scripts\pip.exe install -q -r requirements.txt
)

echo [TrendOS] 正在启动本地服务 → http://127.0.0.1:%PORT%
start "" "http://127.0.0.1:%PORT%"
.venv\Scripts\uvicorn.exe xpulse.server:app --host 0.0.0.0 --port %PORT%
pause
