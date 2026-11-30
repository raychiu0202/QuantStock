#!/usr/bin/env bash
# QuantStock 网页启动脚本
# macOS 下可直接双击运行；也可在终端执行 ./start_web.command
set -euo pipefail

cd "$(dirname "$0")"

PORT="${1:-8000}"
URL="http://127.0.0.1:${PORT}/signal"

# 端口被旧服务占用时先关闭，避免一直看到旧页面
if lsof -ti "tcp:${PORT}" -sTCP:LISTEN >/dev/null 2>&1; then
  echo "端口 ${PORT} 已被占用，正在关闭旧服务..."
  lsof -ti "tcp:${PORT}" -sTCP:LISTEN | xargs kill 2>/dev/null || true
  sleep 1
fi

echo ""
echo "  QuantStock 正在启动..."
echo "  网址：${URL}"
echo "  关闭此窗口即可停止服务"
echo ""

# 服务就绪后自动打开浏览器
(
  for _ in $(seq 1 30); do
    if curl -s -o /dev/null "http://127.0.0.1:${PORT}/"; then
      open "${URL}" 2>/dev/null || true
      break
    fi
    sleep 1
  done
) &

exec uv run uvicorn qs.web.app:app --host 127.0.0.1 --port "${PORT}"
