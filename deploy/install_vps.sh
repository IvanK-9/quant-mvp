#!/usr/bin/env bash
set -euo pipefail

APP_DIR="${APP_DIR:-/opt/quant-mvp}"
APP_USER="${APP_USER:-ubuntu}"
PYTHON_BIN="${PYTHON_BIN:-python3}"

if [[ ! -d "$APP_DIR" ]]; then
  echo "Directory not found: $APP_DIR" >&2
  exit 1
fi

cd "$APP_DIR"

"$PYTHON_BIN" - <<'PY'
import sys
if sys.version_info < (3, 11):
    raise SystemExit(f"Python 3.11+ required, got {sys.version.split()[0]}")
PY

if [[ ! -d ".venv" ]]; then
  "$PYTHON_BIN" -m venv .venv
fi

.venv/bin/python -m pip install --upgrade pip
.venv/bin/python -m pip install -r requirements.txt

mkdir -p data
if [[ ! -f ".env" ]]; then
  cp .env.example .env
  chmod 600 .env
  echo "Created .env from .env.example (edit it with secrets before enabling alerts)."
fi

.venv/bin/python -m compileall -q src tests
.venv/bin/python -m unittest discover -q

if command -v systemctl >/dev/null 2>&1; then
  for unit_file in quant-mvp-collect.service quant-mvp-macro.service quant-mvp-wallets.service quant-mvp-digest.service quant-mvp-news.service quant-mvp-failure-alert@.service; do
    sed "s|/opt/quant-mvp|${APP_DIR}|g; s|^User=ubuntu$|User=${APP_USER}|; s|^Group=ubuntu$|Group=${APP_USER}|" \
      "deploy/${unit_file}" | sudo tee "/etc/systemd/system/${unit_file}" >/dev/null
  done
  for timer_file in quant-mvp-collect.timer quant-mvp-macro.timer quant-mvp-wallets.timer quant-mvp-digest.timer quant-mvp-news.timer; do
    sudo cp "deploy/${timer_file}" "/etc/systemd/system/${timer_file}"
  done
  sudo systemctl daemon-reload
  sudo systemctl enable --now quant-mvp-collect.timer quant-mvp-macro.timer quant-mvp-wallets.timer quant-mvp-digest.timer quant-mvp-news.timer
  sudo systemctl status quant-mvp-collect.timer quant-mvp-macro.timer quant-mvp-wallets.timer quant-mvp-digest.timer quant-mvp-news.timer --no-pager || true
else
  echo "systemctl not found; run manually or via cron:"
  echo "  */15 * * * * cd ${APP_DIR} && ${APP_DIR}/.venv/bin/python -m src.main collect --wallets --notify >> ${APP_DIR}/data/collector.log 2>&1"
fi

echo "Install complete."
