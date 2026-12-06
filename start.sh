#!/usr/bin/env bash
set -e
cd "$(dirname "$0")"

PORT="${XPULSE_PORT:-8787}"

if [ ! -d ".venv" ]; then
  echo "[TrendOS] 正在创建 Python 虚拟环境 (.venv)..."
  python3 -m venv .venv
fi

if ! .venv/bin/python -c "import fastapi, uvicorn, httpx, bs4" 2>/dev/null; then
  echo "[TrendOS] 首次运行，正在安装依赖 (requirements.txt)..."
  .venv/bin/pip install -q --upgrade pip
  .venv/bin/pip install -q -r requirements.txt
fi

echo "[TrendOS] 正在启动本地服务 → http://127.0.0.1:${PORT}"
(
  for _ in $(seq 1 30); do
    if curl -s -o /dev/null "http://127.0.0.1:${PORT}/api/meta"; then
      if command -v open >/dev/null 2>&1; then
        open "http://127.0.0.1:${PORT}"
      elif command -v xdg-open >/dev/null 2>&1; then
        xdg-open "http://127.0.0.1:${PORT}"
      fi
      break
    fi
    sleep 0.5
  done
) &

exec .venv/bin/uvicorn xpulse.server:app --host 0.0.0.0 --port "${PORT}"
