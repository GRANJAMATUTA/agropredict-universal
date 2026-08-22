#!/usr/bin/env bash
set -Eeuo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT_DIR"

PYTHON_BIN="${PYTHON_BIN:-$ROOT_DIR/.venv/bin/python}"
if [[ ! -x "$PYTHON_BIN" ]]; then
  PYTHON_BIN="${PYTHON_BIN_FALLBACK:-python3}"
fi

mkdir -p output/reports
echo "[$(date --iso-8601=seconds)] iniciando atualização AgroPredict Universal"
"$PYTHON_BIN" -m agropredict validate-config
"$PYTHON_BIN" -m agropredict run \
  --config config.json \
  --clients "${CLIENTS_FILE:-data/clientes.json}" \
  --cache "${CACHE_FILE:-data/agropredict_cache.sqlite3}" \
  --output "${OUTPUT_DIR:-output/reports}"
echo "[$(date --iso-8601=seconds)] atualização concluída"
