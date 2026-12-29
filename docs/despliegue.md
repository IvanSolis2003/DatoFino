# Despliegue en la instancia de Oracle

DatoFino corre en una instancia ARM que comparte con n8n y el e-commerce. El Caddy de n8n entrega el certificado HTTPS. La base de datos es un PostgreSQL propio, en un volumen aparte.

| | |
|---|---|
| Dirección | `https://datofino.iasmtech.com` |
| Compose | `deploy/docker-compose.compartido.yml` |
| Imágenes | `linux/arm64`, construidas por GitHub Actions y publicadas en GHCR |

La instancia no compila las imágenes.

## 1. Antes de empezar

1. Crear el registro `A` de `datofino.iasmtech.com` hacia la IP pública de la instancia.
2. Después del primer merge en `main`, hacer públicos en GitHub los paquetes `datofino-api` y `datofino-web`.

## 2. Código y variables

```bash
git clone https://github.com/IvanSolis2003/DatoFino.git
cd DatoFino/deploy
cp .env.example .env
chmod 600 .env
nano .env
```

`POSTGRES_PASSWORD` y `APP_SECRET` son nuevos para el servidor. `VERSION` vacío usa `latest`; con el identificador de un commit se vuelve a esa versión.

## 3. Traer los datos del equipo

Restaurar antes de publicar evita que otra persona cree primero la cuenta de administrador.

En el equipo, desde la raíz del proyecto:

```bash
docker compose exec -T db pg_dump -U datofino datofino | gzip > datofino.sql.gz
scp datofino.sql.gz ubuntu@IP:DatoFino/deploy/
```

En la instancia, en `DatoFino/deploy`:

```bash
docker compose pull
docker compose up -d --wait db
gunzip -c datofino.sql.gz | docker compose exec -T db psql -v ON_ERROR_STOP=1 -U datofino datofino
docker compose up -d --wait
rm datofino.sql.gz
```

## 4. Caddy

Respaldar `/opt/n8n/Caddyfile` y agregar:

```
datofino.iasmtech.com {
  encode gzip
  request_body {
    max_size 20MB
  }
  reverse_proxy datofino-web:3000
}
```

```bash
cd /opt/n8n
docker compose exec caddy caddy validate --config /etc/caddy/Caddyfile
docker compose exec caddy caddy reload --config /etc/caddy/Caddyfile
```

## 5. Respaldo diario

```bash
(crontab -l 2>/dev/null; echo "30 3 * * * $HOME/DatoFino/deploy/respaldar.sh") | crontab -
```

Guarda 7 días en `deploy/respaldos/`.

## 6. Tareas automáticas

```bash
(crontab -l 2>/dev/null; cat <<FIN
*/5 * * * * $HOME/DatoFino/deploy/tareas.sh cierre
0 12 * * * $HOME/DatoFino/deploy/tareas.sh resultados
0 13 * * * $HOME/DatoFino/deploy/tareas.sh pronosticos
0 14 * * 2,5 $HOME/DatoFino/deploy/tareas.sh cuotas
FIN
) | crontab -
```

Las horas son UTC: 12:00 y 14:00 son las 09:00 y 11:00 de Chile en verano. Lo que hace cada tarea queda anotado en `deploy/tareas.log`.

`pronosticos` necesita `FOOTBALL_DATA_KEY` en `deploy/.env`.

## Actualizar

El servidor puede actualizarse solo:

```bash
(crontab -l 2>/dev/null; echo "*/10 * * * * flock -n /tmp/datofino-actualizar.lock $HOME/DatoFino/deploy/autoactualizar.sh >> $HOME/DatoFino/deploy/actualizar.log 2>&1") | crontab -
```

Cada 10 minutos revisa `main`. Si hay un cambio y sus imágenes ya están publicadas, respalda la base y actualiza. Lo que hace queda en `deploy/actualizar.log`; si falla, reintenta en la vuelta siguiente. No actualiza si `.env` fija `VERSION`.

A mano, con las imágenes ya publicadas:

```bash
~/DatoFino/deploy/actualizar.sh
```
