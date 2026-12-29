# DatoFino

Aplicación de uso personal para analizar apuestas deportivas. Es una herramienta de análisis: no promete ganancias y por defecto funciona sin dinero.

- [Especificación](docs/especificacion.md)
- [Informe preliminar de la fase 0](docs/fase0-cobertura.md)

## Estado

- Fase 0 (verificar datos): hecha. Ver los [resultados y conclusiones](docs/fase0-resultados.md).
- Listo: cálculos, base de datos, API, pantallas web y un primer [modelo de fútbol](docs/modelo-futbol.md) sin validar, conectado a la app para cinco ligas europeas y la de Brasil. La lectura de capturas funciona con Gemini.

## Fase 0: revisar cobertura

1. Crear las claves gratis en [API-Football](https://dashboard.api-football.com/register) y [The Odds API](https://the-odds-api.com/).
2. Copiar `.env.example` como `.env` y completar `API_FOOTBALL_KEY` y `ODDS_API_KEY`.
3. Ejecutar desde la raíz (requiere Docker):

```powershell
docker run --rm --env-file .env -v "${PWD}:/app" -w /app python:3.13-slim python api/fase0/cobertura.py
```

El resultado queda en `docs/fase0-resultados.md`.

El plan gratis de API-Football permite 100 consultas al día y la revisión completa puede necesitar más. Si aparecen filas en `pendiente`, ejecutar de nuevo al día siguiente: las respuestas ya obtenidas quedan en `api/fase0/cache/` y no se vuelven a pedir. Borrar esa carpeta para consultar todo otra vez.

## Levantar la aplicación

1. Copiar `.env.example` como `.env` y completar `POSTGRES_PASSWORD`, `APP_SECRET` (32 caracteres o más) y `ADMIN_EMAIL` (el correo del administrador). Las dos claves deben ser largas y aleatorias.
2. Ejecutar desde la raíz (requiere Docker):

```powershell
docker compose up -d --build
```

La aplicación queda en <http://127.0.0.1:3000>. La API queda en <http://127.0.0.1:8000/docs>: para probarla, iniciar sesión en `POST /login` y pegar el token en el botón **Authorize**. Ambas son accesibles solo desde este equipo.

### Cuentas

- La primera vez, crear la cuenta con el correo de `ADMIN_EMAIL`: queda como administrador. Hacerlo antes de abrir la aplicación a la red, porque quien registre primero ese correo se queda con él.
- Las demás personas se registran y quedan pendientes hasta que el administrador las apruebe en **Ajustes**.
- Cada persona ve solo sus cartillas, apuestas y presupuesto. Las casas y los partidos son comunes, y solo el administrador agrega y edita casas.
- La contraseña se cambia en **Ajustes**; al cambiarla se cierran las demás sesiones.
- No hay recuperación de contraseña. Para que el administrador cree otra, borrarla y volver a registrarse:

```powershell
docker compose exec db psql -U datofino -d datofino -c "UPDATE users SET clave_hash = NULL WHERE rol = 'admin'"
```

Para abrirla desde el teléfono en la misma red, poner `WEB_BIND=0.0.0.0` en `.env` y entrar a `http://IP-DEL-EQUIPO:3000`. La conexión no va cifrada: usarlo solo en una red de confianza.

Tras 5 intentos fallidos con un mismo correo, el ingreso de ese correo se bloquea 15 minutos. Publicada detrás de un proxy, el bloqueo es por correo y dirección de origen. Reiniciar la API (`docker compose restart api`) borra la cuenta de intentos. No se admiten más de 20 solicitudes de registro pendientes.

Para publicarla en internet, ver [el despliegue](docs/despliegue.md).

En el iPhone, abrir la dirección en Safari y usar **Compartir → Agregar a inicio**: queda con su icono y se abre como una app. La primera vez pide ingresar de nuevo.

- La clave de PostgreSQL se fija al crear la base: cambiarla después en `.env` no la actualiza.
- Las cartillas se ingresan a mano o desde capturas, si hay `VISION_API_KEY`.
- Sin `FOOTBALL_DATA_KEY`, o fuera de las ligas del modelo, el análisis responde "No hay datos suficientes".

## Partidos y cuotas del mercado

Con `ODDS_API_KEY` en `.env` y la aplicación levantada, el administrador los trae con el botón **Actualizar cuotas** de la pantalla Partidos, una vez por hora como máximo. También se puede desde la terminal:

```powershell
docker compose exec api python -m ingesta.cuotas
```

Por defecto trae las etapas 1 y 2 (Chile, España, el resto de las ligas grandes y las copas europeas); `python -m ingesta.cuotas 5` trae todas. Cada competición con partidos gasta 2 de los 500 créditos gratis del mes.

La ficha del partido muestra la **referencia del mercado**: el promedio de las casas sin su margen. No es un pronóstico del modelo. Los nombres de los equipos vienen de The Odds API, en inglés o en su idioma original.

En una cartilla, cada selección de ganador o total de goles con partido asignado muestra además la probabilidad, la cuota justa y el valor según el mercado, y la combinada se calcula igual si todas tienen referencia. No cambia la conclusión del modelo ni el recomendador.

La ficha también **compara tus casas**: junta las cuotas de ese partido en tus cartillas confirmadas (la última de cada casa), las ordena de mayor a menor junto a la cuota justa del mercado y calcula el margen de cada casa cuando están todos los resultados. No usa ni nombra las casas de The Odds API.
- Las competiciones parten sin validar y no entran al recomendador.

## Análisis libre

En **Nueva**, sin elegir casa, se analizan selecciones sin cuotas: muestra la probabilidad, la cuota justa y la combinada. Desde ese análisis se puede elegir después una casa, anotar sus cuotas y registrar la apuesta.

## Resultados

En **Historial**, el administrador toca **Buscar resultados**: trae de The Odds API los marcadores de los partidos analizados de los últimos 3 días, marca cada selección como acertada o no y cierra las apuestas pendientes. Cada liga consultada gasta 2 créditos.

Quedan para cierre a mano las copas (la fuente no indica si el marcador incluye alargue), el hándicap, los mercados sin modelo, las líneas que terminan en devolución y los partidos agregados a mano.

**Tus pronósticos**, en la misma pantalla, compara tus aciertos con los que esperaba el mercado. Cuenta una vez cada selección de un análisis confirmado que se guardó antes de empezar el partido y que ya tiene resultado.

## Tareas automáticas

En el servidor, `deploy/tareas.sh` las ejecuta por cron (ver [el despliegue](docs/despliegue.md)). En el equipo no corren solas. El servidor además se actualiza solo cuando se mergea en `main`.

| Tarea | Cuándo | Qué hace | Créditos |
| --- | --- | --- | --- |
| `pronosticos` | Cada día | Trae resultados de football-data.org, ajusta el modelo y guarda el pronóstico de los próximos partidos | Ninguno |
| `resultados` | Cada día | Lo mismo que **Buscar resultados** | 2 por liga con partidos pendientes |
| `cuotas` | Martes y viernes | Guarda las cuotas de las etapas 1 y 2 para tener historial | Hasta 18 cada vez |
| `cierre` | Cada 5 minutos | Antes de cada partido con una apuesta pendiente, guarda las cuotas; al empezar, completa la cuota de cierre | 2 por liga y horario |

La cuota de cierre automática es la cuota justa (promedio del mercado sin margen), así el CLV dice si la cuota tomada fue mejor que el precio final del mercado. No reemplaza una cuota anotada a mano. Queda vacía si alguna selección no tiene referencia del mercado.

La tarea `cuotas` no corre si quedan menos de 50 créditos en el mes. Después de una tarea que trae cuotas, el botón **Actualizar cuotas** se bloquea una hora.

## Lectura de capturas

Con una clave de [Gemini](https://aistudio.google.com/apikey) en `VISION_API_KEY`, la pantalla **Nueva** lee hasta 5 archivos (imágenes PNG, JPEG o WebP, o PDF de hasta 4 MB) y rellena el formulario. Nada se guarda ni se analiza hasta que la persona lo revisa; los archivos no se guardan. Usa `gemini-3.6-flash` y, si está saturado, `gemini-3.8-flash`; `VISION_MODEL` permite poner otro primero. En el plan gratis una lectura puede tardar de medio minuto a dos minutos.

Si un equipo no se reconoce y se elige su partido, al guardar la cartilla de una casa queda recordado cómo lo llama esa casa, y la próxima lectura lo empareja sola. Si quedó mal, basta elegir el partido correcto una vez.

Antes de usarla, leer las [condiciones de Gemini](https://ai.google.dev/gemini-api/terms): en el plan gratis Google puede usar lo enviado para mejorar sus productos y lo pueden revisar personas, pide no enviar datos personales y habla de uso profesional o de negocio.

## Modelo de fútbol

Con una clave gratis de [football-data.org](https://www.football-data.org/client/register) en `FOOTBALL_DATA_KEY`, la tarea `pronosticos` calcula las probabilidades de Inglaterra, España, Italia, Alemania, Francia y Brasil:

```powershell
docker compose exec api python -m ingesta.automatico pronosticos
```

Usa la temporada actual y la anterior, si el plan la entrega. No guarda los resultados que descarga. Un equipo que no se reconoce queda sin pronóstico y se anota en la salida. El plan gratis permite 10 consultas por minuto y sus condiciones exigen mostrar la atribución que va al pie de la app. Ninguna competición está validada: el recomendador no las usa.

Dixon-Coles (`penaltyblog`) sobre los partidos que la fase 0 dejó en `api/fase0/cache/`. Para medirlo, ejecutar desde la raíz (requiere Docker y tarda varios minutos):

```powershell
docker run --rm -v "${PWD}:/app" -w /app python:3.13-slim sh -c "pip install -q -r api/requirements-modelo.txt && python -B -W ignore::DeprecationWarning api/modelos/evaluar.py"
```

El resultado queda en `docs/modelo-futbol.md`. Las pruebas del modelo se ejecutan así:

```powershell
docker run --rm -v "${PWD}:/app" -w /app python:3.13-slim sh -c "pip install -q -r api/requirements-modelo.txt && python -B -W ignore::DeprecationWarning -m unittest discover -s api/pruebas_modelo"
```

## Pruebas

Desde la raíz (requiere Docker):

```powershell
docker run --rm -v "${PWD}/api:/api" -w /api python:3.13-slim python -B -m unittest discover pruebas
```

La API se prueba aparte, con una base temporal que no toca los datos:

```powershell
docker compose -p datofino-pruebas -f docker-compose.yml -f docker-compose.pruebas.yml run --rm --build api python -m unittest discover pruebas_api
docker compose -p datofino-pruebas down -v
```
