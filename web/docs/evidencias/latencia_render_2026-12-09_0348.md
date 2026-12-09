# Tiempos en Render (2026-12-09 03:47)

API: https://ruta-segura-bogota-api.onrender.com · Web: https://ruta-segura-bogota.onrender.com

## 1. Arranque en frío de la API
Primera respuesta: 0.3 s (código 200).

## 2. API en producción: 5 usuarios, 50 solicitudes en ~1 minuto
| Solicitud | Cantidad | Errores | Mediana (ms) | p95 (ms) | Máximo (ms) |
|---|---|---|---|---|---|
| GET /api/salud | 10 | 0 | 261 | 499 | 590 |
| POST /api/consultas | 30 | 0 | 389 | 874 | 1064 |
| POST /api/direcciones | 10 | 0 | 275 | 376 | 386 |

## 3. Descarga desde el sitio estático (6 en paralelo, comprimido, 3 repeticiones)
| Qué | Archivos | KB transferidos | Mejor (s) | Peor (s) | Errores |
|---|---|---|---|---|---|
| Arranque de la app | 8 | 278 | 0.54 | 0.63 | 0 |
| Celdas, viaje de 0.5-2 km (p95) | 6 | 231 | 0.35 | 0.38 | 0 |
| Celdas, viaje de 2-5 km (p95) | 20 | 679 | 1.07 | 1.14 | 0 |
| Celdas, viaje de 5-10 km (p95) | 42 | 1670 | 1.99 | 2.08 | 0 |
| Celdas, viaje de 10-20 km (p95) | 105 | 3222 | 4.63 | 5.30 | 0 |
Velocidad de descarga observada en tu conexión: ~6 Mbps.

## 4. 20 usuarios simultáneos descargando el arranque
Errores: 0 · tiempo por usuario: mediana 3.4 s, peor 4.5 s (los 20 comparten tu conexión).

## 5. RNF_01 de punta a punta (≤ 5 s): descarga de celdas + cálculo
| Tramo | Cálculo p95 (s) | Descarga medida (s) | Total medido (s) | A 5 Mbps (s) | A 10 Mbps (s) | A 20 Mbps (s) |
|---|---|---|---|---|---|---|
| 0.5-2 km | 0.02 | 0.38 | 0.41 | 0.4 | 0.2 | 0.1 |
| 2-5 km | 0.06 | 1.14 | 1.21 | 1.2 | 0.6 | 0.3 |
| 5-10 km | 0.17 | 2.08 | 2.25 | 2.9 | 1.5 | 0.9 |
| 10-20 km | 0.35 | 5.30 | 5.65 | 5.6 | 3.0 | 1.7 |

Cálculo: banco_rutas en Intel(R) Core(TM) i7-5500U CPU @ 2.40GHz. Descarga: tu conexión (peor de 3). Las celdas ya descargadas quedan en memoria durante la sesión: solo la primera consulta de una zona paga la descarga.

**Nota (2026-12-09):** el «arranque en frío» de esta corrida (0,3 s) **no es válido**: se ejecutó unos 3 minutos después de latencia_render_2026-12-09_0345.md, con la API todavía despierta. El arranque en frío queda pendiente de medir tras 16 minutos sin uso.
