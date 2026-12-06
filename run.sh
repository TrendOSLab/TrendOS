#!/usr/bin/env bash
# 启动 TrendOS：本机 http://127.0.0.1:8787 ，手机同 Wi-Fi 打开侧边栏手机图标扫码即用
set -e
cd "$(dirname "$0")"
if [ ! -d .venv ]; then
  python3 -m venv .venv
  .venv/bin/pip install -r requirements.txt
fi
exec .venv/bin/uvicorn xpulse.server:app --host 0.0.0.0 --port "${PORT:-8787}" --reload --reload-dir xpulse
