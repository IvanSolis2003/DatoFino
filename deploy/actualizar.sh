#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"

git -C .. pull --ff-only origin main
./respaldar.sh
docker compose pull
docker compose up -d --wait
docker compose ps --format "{{.Service}}  {{.Status}}"
