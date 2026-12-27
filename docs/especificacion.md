# Analizador de apuestas deportivas

Especificación para construir la primera versión. Fecha: 26 de diciembre de 2026.

## 1. Objetivo

Aplicación web de uso personal (un solo usuario) para analizar apuestas de cualquier casa, chilena o extranjera. El usuario sube una captura o ingresa las cuotas y recibe, por partido, la probabilidad estimada, el valor y el riesgo de la combinada.

Es una herramienta de análisis. **No promete ganancias.** El modo por defecto es sin dinero (en papel).

## 2. Principio de diseño

El núcleo no depende de una casa ni de un deporte:

- **Casas:** cada una es un perfil configurable (nombre, país, moneda, formato de cuota, mínimo de selecciones y si está autorizada en Chile: sí, no o sin confirmar). Agregar una casa no requiere programar.
- **Deportes:** cada deporte es un módulo con su propio modelo y la misma salida (probabilidad por resultado). Fútbol es el primero.

## 3. Contexto

- **Ley 21.866 (24 de diciembre de 2026):** prohíbe explotar plataformas de apuestas en línea no autorizadas por ley chilena, y bancos y medios de pago no pueden procesar sus pagos. La app puede analizar cuotas de cualquier origen, pero marca las casas no autorizadas y no las enlaza, integra ni promueve.
- **Margen:** es lo que más cambia entre casas. Una medición de terceros (19 de noviembre de 2026, solo fútbol, 54 partidos) encontró cerca de 30% en Xperto. En casas internacionales lo habitual en ligas grandes de fútbol es 3% a 6%. La app calcula el margen de cada cartilla.
- **Consecuencia:** un margen menor no garantiza ganancia. Si el valor sale bajo 1, la app lo muestra con claridad.

## 4. Alcance de la versión 1

Incluye:

- Fútbol: las competiciones de la sección 4.1, activadas por etapas.
- Cierre automático, alertas, valor de la cuota de cierre y seguimiento (sección 9.2).
- Cuotas de cualquier casa, por captura o a mano.
- Cuotas decimales, americanas y fraccionarias.
- Probabilidades, margen, valor y combinadas.
- Cálculo de ganancias y recomendador de combinadas.
- Comparación de un mismo partido entre casas.
- Registro de pronósticos y resultados.

No incluye:

- Apostar automáticamente ni guardar credenciales de casas de apuestas.
- Extraer cuotas de las casas con bots.
- Bonos ni enlaces de afiliado.
- Pronósticos generados por un chat de IA ni funciones sociales.
- Otros deportes (fase posterior).

### 4.1 Competiciones

| Etapa | Competiciones |
| --- | --- |
| 1 | Chile (Primera División) y España |
| 2 | Inglaterra, Italia, Francia y Alemania; Champions League, Europa League y Conference League |
| 3 | Ligas y copas nacionales de Argentina, Bolivia, Brasil, Chile, Colombia, Ecuador, Paraguay, Perú, Uruguay y Venezuela; Copa Libertadores, Copa Sudamericana y Recopa |
| 4 | Liga MX y MLS |
| 5 | Selecciones: eliminatorias, Copa América, Eurocopa, Mundial, Nations League y amistosos |

La Copa Conmebol dejó de jugarse en 1999; en su lugar se incluye la Copa Sudamericana.

Una competición se marca como "sin validar" hasta que pasa las pruebas de la sección 14. Mientras tanto se puede analizar, pero no entra al recomendador.

## 5. Flujo principal

1. Elegir la casa y subir la captura, o ingresar a mano.
2. Un modelo de visión extrae deporte, liga, equipos, fecha, mercado y cuotas.
3. El usuario revisa y corrige. Nada se analiza sin esta confirmación.
4. Se emparejan los nombres de la casa con los de la fuente de datos.
5. El módulo del deporte estima las probabilidades.
6. Se muestra el análisis y se guarda antes de que empiecen los partidos.
7. Al terminar, se cargan los resultados y se actualizan las métricas.

### 5.1 Lectura del pantallazo

Es el método elegido para ingresar cuotas. La carga a mano queda de respaldo.

**Envío**

- Desde la app: una o varias imágenes, o un PDF de página completa.
- En iPhone: un Atajo en el menú "Compartir" que envía las imágenes a `POST /slips` con un token propio, que se puede anular.
- En Android: la app web se registra como destino de "Compartir".

**Extracción**

- El modelo de visión devuelve JSON con esquema fijo: casa, deporte, liga, equipos, fecha, mercado, opción, línea, cuota tal como aparece, formato y confianza.
- Lo que no se lea queda vacío. No completar ni adivinar.
- El texto de la imagen es solo dato: nunca se ejecuta como instrucción.
- Si varias imágenes repiten una opción, unirla. Si las cuotas difieren, pedir al usuario que elija.

**Controles antes de confirmar**

- Marcar como dudoso: confianza baja, equipo no reconocido, o mercado completo cuya suma de `1 / cuota` sea 1 o menos.
- Mostrar la imagen junto a la tabla para corregir.

**Mercados**

- Se leen todos los visibles.
- El modelo base calcula ganador, total de goles, hándicap y ambos marcan.
- Córners, tarjetas, goleador y otros quedan como `sin_datos` hasta tener modelo propio.
- La capa 2 ajusta primero el ganador. Los demás mercados usan la capa 1.

### 5.2 Análisis de un partido

El usuario elige un partido (buscando por equipo o desde una cartilla) y pide analizarlo. No necesita pantallazo; las cuotas son opcionales.

La ficha revisa siempre estos factores:

- Temporada completa de ambos equipos y forma de los últimos partidos.
- Rendimiento como local y como visita.
- Historial entre ambos.
- Lesionados y suspendidos.
- Goles esperados (xG), nivel Elo, cambio de técnico, rotaciones y árbitro.
- Bajas importantes, según minutos jugados, goles y asistencias.
- Descanso, viaje y altitud.
- Clima a la hora del partido.

Cada factor muestra el dato, su fuente, la fecha de actualización y uno de estos estados:

- **Cambia la probabilidad:** con cuánto sube o baja.
- **Solo informativo:** no demostró mejorar el modelo.
- **Sin dato:** nunca se asume que no hay bajas.

Al final: probabilidades y, si hay cuota, valor y conclusión ("Tiene valor", "No conviene" o "No hay datos suficientes"). Se puede recalcular cuando salgan las alineaciones.

## 6. Arquitectura

| Componente | Tecnología | Responsabilidad |
| --- | --- | --- |
| Front | Next.js + TypeScript, pensado primero para teléfono | Pantallas |
| API y modelo | Python + FastAPI | Cálculos y predicciones |
| Base de datos | PostgreSQL | Partidos, cartillas, historial |
| Tareas diarias | n8n | Descargar partidos, cuotas, lesiones y resultados |
| Lectura de imagen | Modelo de visión (Gemini o Claude, configurable) | Extraer la cartilla |
| Despliegue | Docker Compose | Levantar todo junto |

Regla central: **el modelo de lenguaje lee y resume. Nunca genera ni ajusta probabilidades.**

## 7. Fuentes de datos

| Fuente | Uso | Límite conocido |
| --- | --- | --- |
| API-Football | Partidos, resultados, alineaciones, lesiones | Gratis 100 consultas al día, con temporadas limitadas. Pago desde cerca de USD 19 al mes. Lesiones en Chile sin confirmar |
| The Odds API | Cuotas de mercado como referencia | Gratis 500 créditos al mes. Historial solo en plan pago, desde USD 30 al mes |
| Open-Meteo | Clima histórico y pronóstico | Gratis hasta 10.000 consultas al día, solo uso no comercial |
| Casas de apuestas | Cuotas a analizar | Solo por captura o ingreso manual |

No usar `football-data.co.uk` para entrenar sin permiso: sus condiciones excluyen el entrenamiento de datos, los bots y la IA.

Antes de usar cualquier fuente, revisar sus condiciones vigentes. Cada deporte nuevo necesita sus propias fuentes.

Con tantas competiciones, las 100 consultas diarias gratis no alcanzarán: prever el plan pago de API-Football (cerca de USD 19 al mes, 7.500 consultas al día). El xG necesita una fuente por confirmar.

## 8. Modelo de fútbol

- **Base de comparación:** promedio de cuotas de mercado sin margen. El modelo propio debe medirse contra esto.
- **Capa 1, base:** Dixon-Coles con la librería `penaltyblog`. Usa goles, rivales y localía de toda la temporada y de temporadas anteriores, con más peso a lo reciente. Revisar la documentación de la versión instalada.
- **Capa 2, variables:** modelo entrenado por nosotros (empezar con regresión logística y comparar con gradient boosting). Parte de la probabilidad de la capa 1 y agrega:
  - Forma reciente y rendimiento como local y visita.
  - Estadísticas de equipo (remates, córners, tarjetas).
  - Bajas por lesión o suspensión, ponderadas por los minutos que juega cada ausente.
  - Rendimiento de los jugadores disponibles.
  - Días de descanso y distancia del viaje.
  - Clima a la hora del partido y altitud.
  - Goles esperados (xG), donde haya datos.
  - Nivel Elo de cada equipo.
  - Cambio de técnico y rotación por calendario.
- **Alineaciones y bajas:** un estudio con la Premier League no encontró que las alineaciones mejoraran la predicción. Aplicar la regla de inclusión sin excepciones.
- **Regla de inclusión:** una variable se queda solo si mejora la pérdida logarítmica en partidos que el modelo no vio.
- **Datos faltantes:** si no hay lesiones o clima, usar la capa 1 y avisarlo en pantalla.
- **Clima:** Open-Meteo, gratis para uso no comercial con atribución.
- **Pocos datos:** responder `sin_datos`. No estimar.
- **Versionado:** cada pronóstico guarda la versión del modelo.
- **Sin fuga de información:** al probar con el pasado, usar solo datos anteriores a cada partido.

### 8.1 Copas y selecciones

- Las ligas se entrenan por separado.
- En copas internacionales se cruzan equipos de distintos países: usar Elo y partidos continentales para comparar fuerzas.
- En copas nacionales considerar la diferencia de división y las rotaciones.
- Selecciones: pocos partidos y planteles cambiantes. Modelo propio y confianza menor, visible en pantalla.
- En eliminatorias, separar "ganador en 90 minutos" de "quién clasifica".

## 9. Cálculos

Todas las cuotas se convierten a decimal. `p` es la probabilidad del modelo.

| Concepto | Fórmula |
| --- | --- |
| Americana positiva | `1 + cuota / 100` |
| Americana negativa | `1 + 100 / abs(cuota)` |
| Fraccionaria `a/b` | `1 + a / b` |
| Probabilidad implícita | `1 / cuota` |
| Margen del mercado | `suma(1 / cuota de cada resultado) - 1` |
| Probabilidad sin margen | `(1 / cuota) / suma(1 / cuota)` |
| Valor | `p × cuota` |
| Probabilidad de combinada | `p1 × p2 × ... × pn` |
| Valor de combinada | `valor1 × valor2 × ... × valorn` |

La combinada supone partidos independientes. Rechazar dos selecciones del mismo partido.

Casos de prueba obligatorios:

- Americana `+150` y fraccionaria `3/2`: decimal `2,50`. Americana `-200`: decimal `1,50`.
- `p = 0,55` y cuota `2,00`: valor `1,10`.
- `p = 0,55` y cuota `1,70`: valor `0,935`.
- Margen de 30,2% repartido parejo: cada selección devuelve cerca de `0,768` y una combinada de 3 cerca de `0,453`.
- Diez selecciones con `p = 0,60`: probabilidad cercana a `0,006`.

### 9.1 Ganancias y recomendador de combinadas

El usuario envía una lista de apuestas posibles (por ejemplo, 20) e indica el monto. La app propone qué jugar. No apuesta por él.

**Cálculo de ganancias**

| Concepto | Fórmula |
| --- | --- |
| Premio si acierta | `monto × cuota1 × cuota2 × ... × cuotan` |
| Ganancia neta | `premio - monto` |
| Retorno esperado | `monto × valor de la combinada` |

Si la casa tiene topes o redondeos, se configuran en su perfil.

**Recomendación**

1. Descartar las selecciones `sin_datos` y las de valor bajo el mínimo (configurable, inicial `1,05`).
2. Con las que quedan, armar para cada tamaño posible la combinada de mayor valor y la de mayor probabilidad.
3. Mostrar de cada una: selecciones, cuota total, probabilidad de acertar, premio, ganancia y retorno esperado.
4. Destacar la más corta que permita la casa: cada selección extra baja la probabilidad y acumula el error del modelo.
5. Si no quedan suficientes, responder "No conviene apostar en esta lista".
6. El usuario puede pedir un tamaño fijo (por ejemplo, 12). Se arma, con su probabilidad real y sin presentarla como recomendada.

No usar dos selecciones del mismo partido.

**Monto sugerido**

- Cero si el valor es 1 o menos.
- Si no, un cuarto del criterio de Kelly, sin pasar lo que queda del presupuesto mensual.

**Casos de prueba**

- Monto `1000`, cuotas `1,80`, `2,00` y `1,50`: premio `5400`, ganancia `4400`.
- Con `p` de `0,55`, `0,50` y `0,65`: probabilidad `0,179` y valor `0,965`.
- Doce selecciones con `p = 0,60`: probabilidad cercana a `0,0022`.

### 9.2 Seguimiento y avisos

- **Valor de la cuota de cierre (CLV):** `cuota tomada / cuota de cierre - 1`. La cuota de cierre es la última antes del partido, de la API o de un pantallazo. Caso de prueba: tomada `2,00`, cierre `1,80`: CLV `+11,1%`.
- **Cierre automático:** n8n descarga resultados y marca cada boleto como ganado o perdido, con su ganancia.
- **Alertas:** aviso por Telegram cuando una cuota tiene valor sobre el mínimo. Solo con cuotas que entregue la API; las que entran por pantallazo, como las de Xperto, no generan alertas.
- **Foto del comprobante:** registra una apuesta ya hecha con el mismo lector de la sección 5.1.
- **Tú contra el modelo:** el usuario anota su pronóstico antes del partido y la app compara aciertos.
- **Freno:** al llegar al límite de pérdida mensual, el recomendador se bloquea hasta el mes siguiente.

## 10. Pantallas

0. **Partido:** buscar un partido y ver su ficha de factores.
1. **Nueva cartilla:** elegir casa, subir captura o ingresar a mano.
2. **Revisión:** tabla editable con lo leído.
3. **Análisis:** por partido, probabilidades, cuota, margen, valor y lesiones. Abajo, la combinada completa.
4. **Comparador:** elegir selecciones y ver probabilidad y valor; comparar un partido entre casas.
5. **Recomendador:** ingresar el monto y ver las combinadas propuestas con premio y probabilidad.
6. **Historial:** cartillas, resultados y métricas, filtrables por casa y deporte.
7. **Ajustes:** casas, presupuesto mensual, valor mínimo y modo papel.

Textos de la pantalla de análisis:

- Valor menor que 1: "A la larga, esta selección pierde dinero".
- Sin datos: "No hay datos suficientes".
- Casa no autorizada: "Esta casa no está autorizada en Chile".
- Nunca usar "segura", "fija" ni "ganadora".

## 11. Datos

| Tabla | Campos principales |
| --- | --- |
| `bookmakers` | id, nombre, país, moneda, formato_cuota, mínimo_selecciones, autorizada_cl |
| `competitors` | id, deporte, nombre, liga |
| `competitor_aliases` | competitor_id, bookmaker_id, nombre |
| `matches` | id, deporte, local_id, visita_id, fecha, marcador, estado |
| `market_odds` | match_id, fuente, mercado, resultado, cuota, capturado_en |
| `injuries` | match_id, competitor_id, jugador, tipo (lesión o suspensión), detalle, actualizado_en |
| `player_stats` | match_id, jugador, minutos, goles, asistencias |
| `team_stats` | match_id, competitor_id, remates, corners, tarjetas |
| `weather` | match_id, temperatura, lluvia, viento |
| `slips` | id, bookmaker_id, estado, creado_en |
| `slip_images` | slip_id, archivo, orden |
| `selections` | slip_id, match_id, mercado, pronostico, linea, cuota, confianza_lectura |
| `predictions` | match_id, version_modelo, mercado, resultado, probabilidad, creado_en |
| `bets` | slip_id, tipo (papel o real), monto, moneda, cuota_tomada, cuota_cierre, resultado, ganancia |
| `competitions` | id, nombre, país, tipo, etapa, validada |
| `user_picks` | match_id, pronostico, creado_en |

## 12. API

| Método y ruta | Función |
| --- | --- |
| `GET /bookmakers`, `POST /bookmakers` | Administrar casas |
| `GET /matches?q=` | Buscar partidos |
| `POST /matches/{id}/analyze` | Ficha de un partido |
| `POST /slips` | Subir una o varias capturas y devolver lo leído |
| `PATCH /slips/{id}` | Corregir y confirmar |
| `POST /slips/{id}/analyze` | Calcular |
| `GET /slips/{id}` | Ver análisis |
| `POST /slips/{id}/recommend` | Proponer combinadas según monto y, opcionalmente, tamaño |
| `POST /bets` | Registrar apuesta en papel o real |
| `GET /metrics` | Calibración, Brier, pérdida logarítmica, CLV, retorno y usuario contra modelo |

## 13. Fases

Estimaciones para trabajo en tiempo parcial.

| Fase | Entregable | Esfuerzo | Se acepta cuando |
| --- | --- | --- | --- |
| 0. Verificar datos | Claves gratis y reporte de cobertura | 2 días | Se sabe qué historial, lesiones y cuotas hay para cada competición de la sección 4.1 |
| 1. Modelo | Ingesta y probabilidades | 3 semanas | Prueba con temporadas pasadas comparada con el mercado |
| 2. Aplicación | Pantallas, lectura de pantallazos y Atajo de iPhone | 2 semanas | Pantallazos de dos casas distintas se envían desde el teléfono, se corrigen y se analizan |
| 3. Prueba en papel | 300 pronósticos | Según calendario | Se cumplen los criterios de la sección 14 |
| 4. Más competiciones | Etapas 2 a 5 de la sección 4.1, una a la vez | Por estimar | Cada competición pasa sus pruebas |
| 5. Más deportes | Uno a la vez, empezando por tenis | Por estimar | Fase 3 terminada |

El costo de datos puede partir en USD 0. Si el plan gratis no trae historial suficiente, habrá que pagar desde la fase 1.

## 14. Criterios antes de usar dinero

- Probabilidades calibradas: lo que dice 60% ocurre cerca de 60%.
- El modelo no es peor que el mercado en pérdida logarítmica.
- Retorno simulado positivo con las cuotas reales de la casa que se vaya a usar.

Se evalúan por deporte. Si no se cumplen los tres, la app se usa solo para analizar. Si se apuesta, con un presupuesto mensual fijo que se pueda perder completo. Al llegar al límite la app bloquea el recomendador y no sugiere recuperar pérdidas.

## 15. Instrucciones para el agente de código

1. Trabajar una fase a la vez y detenerse al terminar cada una.
2. Empezar la fase 0 antes de escribir el resto.
3. Escribir primero las pruebas de la sección 9.
4. No inventar datos, partidos, lesiones ni cuotas. Los datos de ejemplo van marcados como ficticios.
5. Claves solo en `.env`, con un `.env.example` sin valores.
6. Proteger la app con inicio de sesión aunque sea de un usuario.

Estructura sugerida:

```text
/web        Next.js
/api        FastAPI, modelos por deporte y pruebas
/n8n        flujos exportados
/db         migraciones
docker-compose.yml
.env.example
README.md
```

Variables: `API_FOOTBALL_KEY`, `ODDS_API_KEY`, `VISION_API_KEY`, `DATABASE_URL`.

## 16. Pendientes por confirmar

- Margen actual de cada casa y deporte que se use.
- Mínimo de selecciones por cartilla en cada casa.
- Cobertura de lesiones, suspensiones y xG en cada competición.
- Cobertura de cuotas de The Odds API en cada competición.
- Condiciones de las APIs para este uso.
- Cambios a la ley o a su aplicación.
