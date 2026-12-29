#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"

if grep -qE '^VERSION=.+' .env; then
  exit 0
fi

git -C .. fetch -q origin main
nuevo=$(git -C .. rev-parse origin/main)
if [ "$(cat .desplegado 2>/dev/null)" = "$nuevo" ]; then
  exit 0
fi

imagenes=$(git -C .. log --first-parent -1 --format=%H "$nuevo" -- api web db .github/workflows/imagenes.yml)
for parte in api web; do
  docker manifest inspect "ghcr.io/ivansolis2003/datofino-$parte:$imagenes" >/dev/null 2>&1 || exit 0
done

echo "$(date -u +'%F %R') UTC actualizando a ${nuevo:0:7} con las imágenes de ${imagenes:0:7}"
VERSION=$imagenes ./actualizar.sh
echo "$nuevo" > .desplegado
