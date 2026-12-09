# Tiempos en Render (2026-12-09 03:44)

API: https://ruta-segura-bogota-api.onrender.com · Web: https://ruta-segura-bogota.onrender.com

## 1. Arranque en frío de la API
No medido en esta corrida (usa --frio con la API sin uso en los últimos 16 min).

## 2. API en producción: 5 usuarios, 50 solicitudes en ~1 minuto
| Solicitud | Cantidad | Errores | Mediana (ms) | p95 (ms) | Máximo (ms) |
|---|---|---|---|---|---|
| GET /api/salud | 10 | 0 | 276 | 353 | 370 |
| POST /api/consultas | 30 | 0 | 399 | 1015 | 1061 |
| POST /api/direcciones | 10 | 0 | 277 | 327 | 334 |

## 3. Descarga desde el sitio estático (6 en paralelo, comprimido, 3 repeticiones)
| Qué | Archivos | KB transferidos | Mejor (s) | Peor (s) | Errores |
|---|---|---|---|---|---|
| Arranque de la app | 8 | 278 | 0.65 | 0.96 | 0 |
| Celdas, viaje de 0.5-2 km (p95) | 6 | 231 | 0.37 | 0.76 | 0 |
| Celdas, viaje de 2-5 km (p95) | 20 | 679 | 1.07 | 1.83 | 0 |
| Celdas, viaje de 5-10 km (p95) | 42 | 1670 | 2.24 | 3.13 | 0 |
| Celdas, viaje de 10-20 km (p95) | 105 | 3222 | 4.97 | 6.28 | 0 |
Velocidad de descarga observada en tu conexión: ~5 Mbps.

## 4. 20 usuarios simultáneos descargando el arranque
Errores: 0 · tiempo por usuario: mediana 3.8 s, peor 4.5 s (los 20 comparten tu conexión).

## 5. RNF_01 de punta a punta (≤ 5 s): descarga de celdas + cálculo
| Tramo | Cálculo p95 (s) | Descarga medida (s) | Total medido (s) | A 5 Mbps (s) | A 10 Mbps (s) | A 20 Mbps (s) |
|---|---|---|---|---|---|---|
| 0.5-2 km | 0.02 | 0.76 | 0.78 | 0.4 | 0.2 | 0.1 |
| 2-5 km | 0.06 | 1.83 | 1.90 | 1.2 | 0.6 | 0.3 |
| 5-10 km | 0.17 | 3.13 | 3.31 | 2.9 | 1.5 | 0.9 |
| 10-20 km | 0.35 | 6.28 | 6.63 | 5.6 | 3.0 | 1.7 |

Cálculo: banco_rutas en Intel(R) Core(TM) i7-5500U CPU @ 2.40GHz. Descarga: tu conexión (peor de 3). Las celdas ya descargadas quedan en memoria durante la sesión: solo la primera consulta de una zona paga la descarga.
