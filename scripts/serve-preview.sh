#!/usr/bin/env bash
# Expose the Quarto preview server for external testing (no Tailscale).
#
# Usage:
#   ./scripts/serve-preview.sh start    # start preview on 0.0.0.0:4200
#   ./scripts/serve-preview.sh stop     # stop preview
#   ./scripts/serve-preview.sh status   # show running state and URLs
#   ./scripts/serve-preview.sh restart  # stop then start

set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
HOST="${HOST:-0.0.0.0}"
PORT="${PORT:-4200}"
PID_FILE="$ROOT/.quarto-preview.pid"
LOG_FILE="$ROOT/.quarto-preview.log"

require_cmd() {
  if ! command -v "$1" >/dev/null 2>&1; then
    echo "error: '$1' not found in PATH" >&2
    exit 1
  fi
}

preview_running() {
  [[ -f "$PID_FILE" ]] && kill -0 "$(cat "$PID_FILE")" 2>/dev/null
}

public_urls() {
  local ip
  ip="$(curl -4 -fsS --max-time 2 ifconfig.me 2>/dev/null || hostname -I | awk '{print $1}')"
  echo "  http://${ip}:${PORT}/"
}

start_preview() {
  require_cmd quarto

  if preview_running; then
    echo "Quarto preview already running (pid $(cat "$PID_FILE"))"
    return
  fi

  echo "Starting Quarto preview on ${HOST}:${PORT} ..."
  cd "$ROOT"
  nohup quarto preview --port "$PORT" --host "$HOST" --no-browser --no-navigate \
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
    # Clean up orphaned preview processes from earlier runs.
    pkill -f "quarto preview.*--port ${PORT}" 2>/dev/null || true
  fi
}

cmd_start() {
  start_preview
  echo ""
  echo "Share these URLs with testers:"
  public_urls
  echo ""
  echo "Logs: $LOG_FILE"
  echo "Stop with: ./scripts/serve-preview.sh stop"
}

cmd_stop() {
  stop_preview
}

cmd_status() {
  if preview_running; then
    echo "Quarto preview: running (pid $(cat "$PID_FILE"), ${HOST}:${PORT})"
    echo ""
    echo "URLs:"
    public_urls
  else
    echo "Quarto preview: stopped"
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
