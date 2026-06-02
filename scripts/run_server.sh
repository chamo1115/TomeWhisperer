#!/usr/bin/env bash
# Run API with latency logging appended to logs/server-YYYYMMDD.log
set -euo pipefail
cd "$(dirname "$0")/.."

mkdir -p logs
export LOG_LATENCY="${LOG_LATENCY:-1}"
LOG_FILE="logs/server-$(date +%Y%m%d).log"

echo "Logging to ${LOG_FILE} (LOG_LATENCY=${LOG_LATENCY})"
exec uvicorn app.main:app --host 0.0.0.0 --port 8000 2>&1 | tee -a "${LOG_FILE}"
