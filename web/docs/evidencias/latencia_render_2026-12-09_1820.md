# Tiempos en Render (2026-12-09 18:18)

API: https://ruta-segura-bogota-api.onrender.com · Web: https://ruta-segura-bogota.onrender.com

## 1. Arranque en frío de la API
No medido en esta corrida (usa --frio con la API sin uso en los últimos 16 min).

## 2. API en producción: 5 usuarios, 50 solicitudes en ~1 minuto
| Solicitud | Cantidad | Errores | Mediana (ms) | p95 (ms) | Máximo (ms) |
|---|---|---|---|---|---|
| GET /api/salud | 10 | 0 | 168 | 191 | 197 |
| POST /api/consultas | 30 | 0 | 323 | 499 | 900 |
| POST /api/direcciones | 10 | 0 | 181 | 194 | 200 |

## 3. Descarga desde el sitio estático (6 en paralelo, comprimido, 3 repeticiones)
| Qué | Archivos | KB transferidos | Mejor (s) | Peor (s) | Errores |
|---|---|---|---|---|---|
| Arranque de la app | 8 | 278 | 0.19 | 0.49 | 0 |
| Celdas, viaje de 0.5-2 km (p95) | 6 | 231 | 0.12 | 0.36 | 0 |
| Celdas, viaje de 2-5 km (p95) | 20 | 679 | 0.40 | 1.15 | 0 |
| Celdas, viaje de 5-10 km (p95) | 42 | 1670 | 0.71 | 2.05 | 0 |
| Celdas, viaje de 10-20 km (p95) | 105 | 3222 | 1.87 | 3.16 | 0 |
Velocidad de descarga observada en tu conexión: ~14 Mbps.

## 4. 20 usuarios simultáneos descargando el arranque
Errores: 0 · tiempo por usuario: mediana 1.3 s, peor 1.4 s (los 20 comparten tu conexión).

## 5. Los mismos datos desde la base (API → Supabase), 3 repeticiones
Espera de 61 s para no superar el límite de 60 solicitudes por minuto por IP…
| Qué | Solicitudes | KB transferidos | Mejor (s) | Peor (s) | Errores |
|---|---|---|---|---|---|
| Arranque de la app | 3 | 209 | 0.24 | 0.35 | 0 |
| Celdas, viaje de 0.5-2 km (p95) | 1 | 237 | 0.35 | 0.63 | 0 |
| Celdas, viaje de 2-5 km (p95) | 1 | 693 | 0.83 | 1.05 | 0 |
| Celdas, viaje de 5-10 km (p95) | 1 | 1703 | 1.59 | 2.05 | 0 |
| Celdas, viaje de 10-20 km (p95) | 1 | 3288 | 2.94 | 3.57 | 0 |
El arranque desde la base solo trae los datos (sectores, hurtos e índice); el código sigue saliendo del sitio estático.

## 6. RNF_01 de punta a punta (≤ 5 s): descarga de celdas + cálculo
| Tramo | Cálculo p95 (s) | Descarga archivos (s) | Total archivos (s) | Descarga base (s) | Total base (s) | A 5 Mbps (s) | A 10 Mbps (s) | A 20 Mbps (s) |
|---|---|---|---|---|---|---|---|---|
| 0.5-2 km | 0.02 | 0.36 | 0.39 | 0.63 | 0.66 | 0.4 | 0.2 | 0.1 |
| 2-5 km | 0.06 | 1.15 | 1.21 | 1.05 | 1.11 | 1.2 | 0.6 | 0.3 |
| 5-10 km | 0.17 | 2.05 | 2.23 | 2.05 | 2.22 | 2.9 | 1.5 | 0.9 |
| 10-20 km | 0.35 | 3.16 | 3.52 | 3.57 | 3.92 | 5.6 | 3.0 | 1.7 |

Cálculo: banco_rutas en Intel(R) Core(TM) i7-5500U CPU @ 2.40GHz. Descarga: tu conexión (peor de 3). Las celdas ya descargadas quedan en memoria durante la sesión: solo la primera consulta de una zona paga la descarga.
