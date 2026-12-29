#!/usr/bin/env bash
set -uo pipefail
cd "$(dirname "$0")"

salida=$(docker compose exec -T api python -m ingesta.automatico "$1" 2>&1)
estado=$?

if [ -n "$salida" ]; then
  printf '%s UTC %s\n%s\n' "$(date -u +'%F %R')" "$1" "$salida" >> tareas.log
fi
exit "$estado"
