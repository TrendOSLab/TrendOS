#!/usr/bin/env bash
# 启动一个带远程调试端口 9222 的独立 Chrome（独立 profile，不影响你日常的 Chrome）。
# 在里面登录：X 小号 / 小红书 / 抖音创作者中心 / 视频号助手 / YouTube Studio。
# X-Pulse 会通过 CDP 复用这些登录态：抓 X（cdp 后端）、抓小红书、一键备发。
cd "$(dirname "$0")"
PROFILE="$(pwd)/data/chrome-profile"
mkdir -p "$PROFILE"
if [[ "$OSTYPE" == darwin* ]]; then
  CHROME="/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
else
  CHROME="$(command -v google-chrome || command -v chromium || command -v chromium-browser)"
fi
exec "$CHROME" --remote-debugging-port=9333 --user-data-dir="$PROFILE" \
  --no-first-run --no-default-browser-check "https://x.com/home"
