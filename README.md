# DatoFino

Aplicación de uso personal para analizar apuestas deportivas. Es una herramienta de análisis: no promete ganancias y por defecto funciona sin dinero.

- [Especificación](docs/especificacion.md)
- [Informe preliminar de la fase 0](docs/fase0-cobertura.md)

## Estado

Fase 0: verificar datos.

## Fase 0: revisar cobertura

1. Crear las claves gratis en [API-Football](https://dashboard.api-football.com/register) y [The Odds API](https://the-odds-api.com/).
2. Copiar `.env.example` como `.env` y completar `API_FOOTBALL_KEY` y `ODDS_API_KEY`.
3. Ejecutar desde la raíz (requiere Docker):

```powershell
docker run --rm --env-file .env -v "${PWD}:/app" -w /app python:3.13-slim python api/fase0/cobertura.py
```

El resultado queda en `docs/fase0-resultados.md`.

El plan gratis de API-Football permite 100 consultas al día y la revisión completa puede necesitar más. Si aparecen filas en `pendiente`, ejecutar de nuevo al día siguiente: las respuestas ya obtenidas quedan en `api/fase0/cache/` y no se vuelven a pedir. Borrar esa carpeta para consultar todo otra vez.

## Pruebas

Desde la raíz (requiere Docker):

```powershell
docker run --rm -v "${PWD}/api:/api" -w /api python:3.13-slim python -B -m unittest discover pruebas
```
