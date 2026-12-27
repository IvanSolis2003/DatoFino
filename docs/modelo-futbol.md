# Modelo de fútbol: primera medición

Generado el 2026-12-27 con `dixon-coles-1`. El modelo se reentrenó cada semana y cada partido se predijo solo con partidos de semanas anteriores.

Partidos con datos suficientes en que el ajuste dio probabilidades inválidas y quedaron sin pronóstico: 58.
Semanas en que el ajuste no convergió y no hubo pronósticos: 1.

La base de comparación es la frecuencia de cada resultado en los partidos anteriores de la misma liga.
En pérdida logarítmica y Brier, menos es mejor. La diferencia es modelo menos base, con su margen de dos errores estándar.

## Resultado por mercado

| Mercado | Partidos | Pérdida log. modelo | Pérdida log. base | Diferencia | Brier modelo | Brier base | Lectura |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Ganador | 4174 | 1,0382 | 1,0716 | -0,0334 ± 0,0147 | 0,6196 | 0,6478 | mejor que la base |
| Más o menos de 2,5 goles | 4174 | 0,7106 | 0,6817 | 0,0289 ± 0,0110 | 0,5103 | 0,4887 | peor que la base |
| Ambos marcan | 4174 | 0,7107 | 0,6889 | 0,0218 ± 0,0089 | 0,5144 | 0,4957 | peor que la base |

## Ganador por liga

| Liga | Partidos | Pérdida log. modelo | Pérdida log. base | Diferencia | Lectura |
| --- | --- | --- | --- | --- | --- |
| Argentina, Liga Profesional Argentina 2024 | 291 | 1,1255 | 1,0679 | 0,0576 ± 0,0555 | peor que la base |
| Bolivia, Primera División 2024 | 257 | 1,0031 | 1,0505 | -0,0474 ± 0,0473 | mejor que la base |
| Brazil, Serie A 2024 | 308 | 1,0735 | 1,0569 | 0,0166 ± 0,0520 | sin diferencia clara |
| Chile, Primera División 2024 | 172 | 1,0372 | 1,0575 | -0,0203 ± 0,0665 | sin diferencia clara |
| Colombia, Primera A 2024 | 365 | 1,0691 | 1,0653 | 0,0038 ± 0,0501 | sin diferencia clara |
| Ecuador, Liga Pro 2024 | 170 | 1,0761 | 1,0845 | -0,0084 ± 0,0834 | sin diferencia clara |
| England, Premier League 2024 | 308 | 1,0199 | 1,0804 | -0,0605 ± 0,0548 | mejor que la base |
| France, Ligue 1 2024 | 243 | 1,0000 | 1,0486 | -0,0486 ± 0,0726 | sin diferencia clara |
| Germany, Bundesliga 2024 | 222 | 1,0872 | 1,1095 | -0,0223 ± 0,0722 | sin diferencia clara |
| Italy, Serie A 2024 | 307 | 0,9831 | 1,0999 | -0,1168 ± 0,0559 | mejor que la base |
| Mexico, Liga MX 2024 | 274 | 1,0122 | 1,0584 | -0,0461 ± 0,0604 | sin diferencia clara |
| Paraguay, Division Profesional - Clausura 2024 | 70 | 1,1354 | 1,1240 | 0,0114 ± 0,1064 | sin diferencia clara |
| Peru, Primera División 2024 | 243 | 0,9258 | 1,0382 | -0,1124 ± 0,0635 | mejor que la base |
| Spain, La Liga 2024 | 305 | 1,0256 | 1,0818 | -0,0562 ± 0,0582 | sin diferencia clara |
| USA, Major League Soccer 2024 | 415 | 1,0647 | 1,0751 | -0,0105 ± 0,0384 | sin diferencia clara |
| Uruguay, Primera División - Clausura 2024 | 51 | 0,8978 | 1,0757 | -0,1780 ± 0,1438 | mejor que la base |
| Venezuela, Primera División 2024 | 173 | 1,0601 | 1,0867 | -0,0266 ± 0,0499 | sin diferencia clara |

## Calibración

Lo que el modelo dice contra lo que pasó, juntando todas las ligas.

### Ganador

| Tramo desde | Casos | Predicho | Ocurrió |
| --- | --- | --- | --- |
| 0,0 | 622 | 0,066 | 0,127 |
| 0,1 | 1962 | 0,156 | 0,206 |
| 0,2 | 3826 | 0,252 | 0,276 |
| 0,3 | 2551 | 0,344 | 0,323 |
| 0,4 | 1474 | 0,446 | 0,411 |
| 0,5 | 942 | 0,547 | 0,523 |
| 0,6 | 631 | 0,645 | 0,566 |
| 0,7 | 335 | 0,748 | 0,636 |
| 0,8 | 148 | 0,839 | 0,797 |
| 0,9 | 31 | 0,931 | 0,742 |

### Más o menos de 2,5 goles

| Tramo desde | Casos | Predicho | Ocurrió |
| --- | --- | --- | --- |
| 0,0 | 41 | 0,073 | 0,366 |
| 0,1 | 279 | 0,162 | 0,376 |
| 0,2 | 792 | 0,256 | 0,399 |
| 0,3 | 1366 | 0,354 | 0,424 |
| 0,4 | 1696 | 0,451 | 0,499 |
| 0,5 | 1696 | 0,549 | 0,501 |
| 0,6 | 1366 | 0,646 | 0,576 |
| 0,7 | 792 | 0,744 | 0,601 |
| 0,8 | 279 | 0,838 | 0,624 |
| 0,9 | 41 | 0,927 | 0,634 |

### Ambos marcan

| Tramo desde | Casos | Predicho | Ocurrió |
| --- | --- | --- | --- |
| 0,0 | 11 | 0,065 | 0,182 |
| 0,1 | 90 | 0,164 | 0,456 |
| 0,2 | 539 | 0,261 | 0,442 |
| 0,3 | 1352 | 0,355 | 0,439 |
| 0,4 | 2182 | 0,452 | 0,489 |
| 0,5 | 2182 | 0,548 | 0,511 |
| 0,6 | 1352 | 0,645 | 0,561 |
| 0,7 | 539 | 0,739 | 0,558 |
| 0,8 | 90 | 0,836 | 0,544 |
| 0,9 | 11 | 0,935 | 0,818 |

## Límites

- Una sola temporada por liga: faltan temporadas anteriores para el comienzo de cada una.
- No se comparó con las cuotas del mercado, que es lo que exige la especificación para validar una competición.
- Ninguna competición queda validada con esta medición.
- Copas, selecciones y hándicap no se midieron.
