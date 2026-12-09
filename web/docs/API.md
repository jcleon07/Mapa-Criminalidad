# API de Ruta Segura Bogotá

Servicio web del backend (`backend/api/`). Solo usa la biblioteca estándar de Python.

| Entorno | Dirección base | Quién la usa |
|---|---|---|
| Publicado (Render) | `https://ruta-segura-bogota-api.onrender.com` (`api_publica` en `frontend/config.json`) | la web publicada (https) |
| Local | `http://localhost:8000` (`python iniciar.py`) | la web servida por el mismo servidor |

Reglas comunes a todas las rutas `/api`:

- **Límite**: 60 solicitudes por minuto por IP (RNF_02). Al superarlo: `429` con `Retry-After: 60`.
- **CORS**: solo los orígenes de la variable `ORIGENES_PERMITIDOS`. Un origen distinto recibe `403`.
- **Privacidad**: el servidor no escribe IP, coordenadas ni direcciones en la base ni en la consola.
- **Formato**: JSON en UTF-8. Los errores siempre son `{"error": "mensaje para la persona"}`.
- **Servicio dormido**: en el plan gratuito de Render el servicio se apaga tras 15 min sin uso y la
  primera solicitud tarda cerca de un minuto. La web llama a `/api/salud` al abrir para despertarlo.

## `GET /api/salud`

Comprueba que el servicio está vivo.

```
200  {"ok": true, "servicio": "ruta-segura-api", "almacen": "archivo"}
```

`almacen` dice dónde se guardan las consultas (`archivo` en local; `supabase` en Render desde la fase 2).

## `POST /api/consultas`

Registro anónimo de una consulta (HU_02e). La web lo envía después de cada cálculo, sin esperar respuesta.

Cuerpo (máximo 2 KB; solo estos campos, todos opcionales menos `resultado`):

| Campo | Tipo | Ejemplo |
|---|---|---|
| `periodo_desde`, `periodo_hasta` | texto (7) | `"2021-01"` |
| `franja` | texto (20) | `"noche"` |
| `nivel` | texto (20) | `"medio"` |
| `distancia_corta_m`, `distancia_alternativa_m` | número ≥ 0 | `1200` |
| `riesgo_corta`, `riesgo_alternativa` | número ≥ 0 | `2340` |
| `tiempo_calculo_ms` | número ≥ 0 | `85` |
| `resultado` | texto (40) | `"ok"`, `"sin_alternativa"`, `"alternativa_excede_tope"`, `"error_fuera_del_perimetro"`, `"error_zona_sin_red"`, `"error_sin_calle_cercana"`, `"error_mismo_punto"`, `"error_sin_camino"` |

Los textos solo admiten letras, números, `-` y `_`: no cabe una coordenada ni una dirección.

| Código | Cuándo |
|---|---|
| `201 {"ok": true}` | se guardó |
| `400` | campo no permitido, tipo equivocado, fuera de rango o JSON inválido |
| `403` | origen no permitido |
| `413` | cuerpo vacío o de más de 2 KB |
| `429` | más de 60 solicitudes por minuto (con `Retry-After: 60`) |
| `503` | no se pudo guardar (la base no responde) |

## `GET /api/diagnostico-ip` (temporal)

Solo existe con `DIAGNOSTICO_IP=1`. Sirve para fijar `POSICION_IP_CLIENTE` en Render sin mostrar ninguna IP:

```
200  {"entradas_x_forwarded_for": 3, "posicion_configurada": 0, "usa_ip_de_la_conexion": true,
      "coincide_con_cf_connecting_ip": false, "posicion_que_coincide": 3}
```

## Variables de entorno

| Variable | Valor en Render | Para qué |
|---|---|---|
| `PORT` | la pone Render | puerto en que escucha |
| `MODO` | `api` | no servir archivos estáticos |
| `ORIGENES_PERMITIDOS` | `https://ruta-segura-bogota.onrender.com,http://localhost:8000,http://127.0.0.1:8000` | CORS |
| `POSICION_IP_CLIENTE` | `3` | IP real del cliente detrás del proxy: 3.ª entrada desde la derecha de `X-Forwarded-For` (cliente, Cloudflare, proxy interno de Render), comprobado con el diagnóstico el 2026-12-09 |
| `DIAGNOSTICO_IP` | no definida (solo `1` mientras se comprueba) | activa `/api/diagnostico-ip` |
