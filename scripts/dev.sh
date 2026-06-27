#!/usr/bin/env bash
set -euo pipefail

trap 'kill 0' EXIT

(
  cd backend
  ../.venv/bin/python manage.py runserver marketintel.localhost:${BACKEND_PORT:-8171}
) &

(
  cd frontend
  npm run dev -- --host marketintel-ui.localhost --port ${FRONTEND_PORT:-5179}
) &

wait
