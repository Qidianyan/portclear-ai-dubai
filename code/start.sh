#!/bin/sh
set -eu
cd "$(dirname "$0")/backend"
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1
exec python3 -m uvicorn main:app --host 127.0.0.1 --port "${PORT:-8430}" --workers 1 --no-access-log
