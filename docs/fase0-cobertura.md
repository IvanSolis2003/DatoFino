# Fase 0: informe preliminar de fuentes

Revisado el 26 de diciembre de 2026, solo con páginas públicas y sin claves. La cobertura real por competición se completa al ejecutar `api/fase0/cobertura.py`, que escribe `docs/fase0-resultados.md`.

## Estado

| Criterio de la fase 0 | Estado |
| --- | --- |
| Historial por competición | Pendiente de claves |
| Lesiones y xG por competición | Pendiente de claves |
| Cuotas por competición | Lista pública de The Odds API revisada; falta confirmar casas con clave |

## The Odds API: cuotas por competición

Según su [lista pública de deportes](https://the-odds-api.com/sports-odds-data/sports-apis.html).

| Etapa | Con cuotas | Sin cuotas en la lista |
| --- | --- | --- |
| 1 | Chile Primera División, La Liga | Ninguna |
| 2 | Premier League, Serie A, Ligue 1, Bundesliga, Champions, Europa y Conference League | Ninguna |
| 3 | Argentina y Brasil (ligas), Libertadores, Sudamericana | Ligas de Bolivia, Colombia, Ecuador, Paraguay, Perú, Uruguay y Venezuela; copas nacionales sudamericanas; Recopa |
| 4 | Liga MX, MLS | Ninguna |
| 5 | Eliminatorias de Sudamérica y Europa, Copa América, Eurocopa, Mundial, Nations League | Amistosos |

## Costos y límites

- El plan gratis da 500 créditos al mes. Cada consulta cuesta 1 crédito por mercado y por región; si no hay partidos, no descuenta. [Documentación](https://the-odds-api.com/liveapi/guides/v4/).
- El historial de cuotas existe desde junio de 2020, solo en plan pago (desde USD 30 al mes) y cuesta 10 créditos por mercado y por región.
- Sus [condiciones](https://the-odds-api.com/terms-and-conditions.html) (31 de agosto de 2026) permiten guardar los datos y entrenar modelos; prohíben revenderlos.

## Open-Meteo

- Gratis para uso no comercial: menos de 10.000 consultas al día, 5.000 por hora y 600 por minuto. [Condiciones](https://open-meteo.com/en/terms).
- Exige atribución (licencia CC-BY 4.0): la app debe mostrarla.

## API-Football

Su sitio rechazó la consulta automatizada (error 403), así que **sus condiciones y su página de cobertura no se verificaron en la fuente**. Lo siguiente viene de fuentes de terceros:

- Plan gratis: 100 consultas al día y 10 por minuto, con temporadas limitadas. Plan pago desde USD 19 al mes con 7.500 al día.
- Las condiciones prohíben revender los datos. No se encontró que autoricen de forma expresa el almacenamiento ni el entrenamiento de modelos, y mencionan que el uso en apuestas puede requerir licencias adicionales.

## Riesgos para decidir antes de la fase 1

1. **Condiciones de API-Football.** Leer <https://www.api-football.com/terms> en el navegador y, si no queda claro, preguntar al proveedor si se puede guardar y entrenar con sus datos.
2. **Comparar con el mercado exige historial de cuotas**, que en The Odds API es de pago. Es la prueba de aceptación de la fase 1.
3. **Varias ligas de la etapa 3 no tienen cuotas de API**: para ellas no habrá alertas, y la cuota de cierre y la comparación con el mercado dependerán de capturas.
4. **xG sin fuente confirmada.** El script revisa si API-Football lo entrega en cada competición.
