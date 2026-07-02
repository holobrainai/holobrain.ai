#!/usr/bin/env bash
# Expose the Quarto preview server on your Tailscale tailnet for testing.
#
# Prerequisites:
#   1. Quarto installed (https://quarto.org/docs/get-started/)
#   2. Tailscale installed and authenticated:
#        curl -fsSL https://tailscale.com/install.sh | sh
#        sudo tailscale up
#   3. Tailscale Serve enabled in your tailnet admin console
#
# Usage:
#   ./scripts/serve-tailnet.sh start    # start preview + tailscale serve
#   ./scripts/serve-tailnet.sh stop     # stop both
#   ./scripts/serve-tailnet.sh status   # show running state and URL
#   ./scripts/serve-tailnet.sh restart  # stop then start

set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
PORT="${PORT:-4200}"
PID_FILE="$ROOT/.quarto-preview.pid"
LOG_FILE="$ROOT/.quarto-preview.log"

require_cmd() {
  if ! command -v "$1" >/dev/null 2>&1; then
    echo "error: '$1' not found in PATH" >&2
    exit 1
  fi
}

check_deps() {
  require_cmd quarto
  require_cmd tailscale
}

tailscale_connected() {
  tailscale status --json 2>/dev/null | python3 -c "
import json, sys
data = json.load(sys.stdin)
sys.exit(0 if data.get('BackendState') == 'Running' else 1)
"
}

preview_running() {
  [[ -f "$PID_FILE" ]] && kill -0 "$(cat "$PID_FILE")" 2>/dev/null
}

tailnet_url() {
  local hostname
  hostname="$(tailscale status --json 2>/dev/null | python3 -c "
import json, sys
data = json.load(sys.stdin)
self = data.get('Self', {})
dns = self.get('DNSName', '')
print(dns.rstrip('.'))
" 2>/dev/null || true)"
  if [[ -n "$hostname" ]]; then
    echo "https://${hostname}/"
  fi
}

start_preview() {
  if preview_running; then
    echo "Quarto preview already running (pid $(cat "$PID_FILE"))"
    return
  fi

  echo "Starting Quarto preview on 127.0.0.1:${PORT} ..."
  cd "$ROOT"
  nohup quarto preview --port "$PORT" --host 127.0.0.1 --no-browser --no-navigate \
    >"$LOG_FILE" 2>&1 &
  echo $! >"$PID_FILE"

  for _ in $(seq 1 30); do
    if curl -fsS "http://127.0.0.1:${PORT}/" >/dev/null 2>&1; then
      echo "Quarto preview ready (pid $(cat "$PID_FILE"))"
      return
    fi
    sleep 1
  done

  echo "error: Quarto preview did not become ready; see $LOG_FILE" >&2
  stop_preview
  exit 1
}

stop_preview() {
  if preview_running; then
    kill "$(cat "$PID_FILE")" 2>/dev/null || true
    rm -f "$PID_FILE"
    echo "Stopped Quarto preview"
  else
    rm -f "$PID_FILE"
  fi
}

start_serve() {
  echo "Enabling Tailscale Serve for port ${PORT} ..."
  tailscale serve --bg "$PORT"
}

stop_serve() {
  if tailscale serve status 2>/dev/null | grep -q "No serve config"; then
    return
  fi
  echo "Disabling Tailscale Serve ..."
  tailscale serve reset
}

cmd_start() {
  check_deps
  if ! tailscale_connected; then
    echo "error: Tailscale is not connected. Run: sudo tailscale up" >&2
    exit 1
  fi

  start_preview
  start_serve

  echo ""
  echo "Site is available on your tailnet:"
  tailscale serve status 2>/dev/null || true
  local url
  url="$(tailnet_url)"
  if [[ -n "$url" ]]; then
    echo ""
    echo "  $url"
  fi
  echo ""
  echo "Logs: $LOG_FILE"
  echo "Stop with: ./scripts/serve-tailnet.sh stop"
}

cmd_stop() {
  stop_preview
  if command -v tailscale >/dev/null 2>&1; then
    stop_serve
  fi
}

cmd_status() {
  if preview_running; then
    echo "Quarto preview: running (pid $(cat "$PID_FILE"), port ${PORT})"
  else
    echo "Quarto preview: stopped"
  fi

  if command -v tailscale >/dev/null 2>&1; then
    if tailscale_connected; then
      echo "Tailscale: connected"
      echo ""
      tailscale serve status 2>/dev/null || echo "Tailscale Serve: not configured"
      local url
      url="$(tailnet_url)"
      if [[ -n "$url" ]]; then
        echo ""
        echo "Tailnet URL: $url"
      fi
    else
      echo "Tailscale: not connected"
    fi
  else
    echo "Tailscale: not installed"
  fi
}

case "${1:-}" in
  start)   cmd_start ;;
  stop)    cmd_stop ;;
  status)  cmd_status ;;
  restart) cmd_stop; cmd_start ;;
  *)
    echo "Usage: $0 {start|stop|status|restart}" >&2
    exit 1
    ;;
esac
