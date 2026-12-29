#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
umask 077
mkdir -p respaldos

if [ -z "$(docker compose ps -q db)" ]; then
  echo "La base aun no existe: no hay nada que respaldar"
  exit 0
fi

docker compose exec -T db pg_dump -U datofino datofino | gzip > "respaldos/datofino-$(date +%F-%H%M).sql.gz"
find respaldos -name '*.sql.gz' -mtime +7 -delete
