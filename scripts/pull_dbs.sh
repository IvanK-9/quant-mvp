#!/usr/bin/env bash
set -euo pipefail

VPS_HOST="${VPS_HOST:-ubuntu@129.151.210.180}"
SSH_KEY="${SSH_KEY:-$HOME/.ssh/id_ed25519}"
REMOTE_DATA_DIR="${REMOTE_DATA_DIR:-/opt/quant-mvp/data}"
LOCAL_OUT_DIR="${LOCAL_OUT_DIR:-$HOME/Downloads/quant-mvp-data}"

mkdir -p "$LOCAL_OUT_DIR"

echo "Скачиваю базы и последний JSON аналитики с $VPS_HOST -> $LOCAL_OUT_DIR"
scp -i "$SSH_KEY" \
  "$VPS_HOST:$REMOTE_DATA_DIR/quant_mvp.db" \
  "$VPS_HOST:$REMOTE_DATA_DIR/okx_demo.db" \
  "$LOCAL_OUT_DIR/"

scp -i "$SSH_KEY" "$VPS_HOST:$REMOTE_DATA_DIR/global_ref.db" "$LOCAL_OUT_DIR/" 2>/dev/null || true
scp -i "$SSH_KEY" "$VPS_HOST:$REMOTE_DATA_DIR/analytics_latest.json" "$LOCAL_OUT_DIR/" 2>/dev/null || true
scp -i "$SSH_KEY" "$VPS_HOST:$REMOTE_DATA_DIR/dashboard.html" "$LOCAL_OUT_DIR/" 2>/dev/null || true

ls -lh "$LOCAL_OUT_DIR/"
echo "Готово! Загрузите *.db в Google Colab или откройте $LOCAL_OUT_DIR/dashboard.html в браузере."
