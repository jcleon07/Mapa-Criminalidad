
## Corrección: mapa base bloqueado por OpenStreetMap en modo local (2026-12-08)

| Cambio | Motivo |
|---|---|
| `backend/api/manejador.py`: el encabezado `Referrer-Policy: no-referrer` se envía solo en las respuestas de `/api`, ya no en la página. | Error introducido en la fase 1: con ese encabezado en `index.html` el navegador dejaba de enviar el `Referer` al pedir las teselas, y tile.openstreetmap.org las bloqueaba («Access blocked … tile usage policy»). Su política exige un Referer válido y prohíbe una Referrer-Policy restrictiva. Solo afectaba el modo local (`python iniciar.py`); el sitio publicado no usa este servidor. Detectado por el responsable al probar la app. |
| `pruebas/backend/prueba_servidor.py`: prueba nueva `test_6_la_pagina_permite_enviar_el_referer_a_openstreetmap`. | Que no vuelva a pasar. |

## Un solo repositorio: se deja de usar `prototipo_ruta_segura` (2026-12-09)

| Decisión | Motivo |
|---|---|
| La web y la API se despliegan en Render desde `Mapa-Criminalidad` (rama `prototype`): sitio estático con Root Directory `web/frontend` y servicio web con Root Directory `web`. El repo `prototipo_ruta_segura` deja de usarse y ya no se copian cambios allí (reemplaza la decisión previa del 2026-12-08). | Decisión del responsable. Tras la reorganización, `web/frontend/` contiene solo lo público: si Render publica únicamente esa carpeta, no se expone código del backend y ya no hace falta un repo espejo que mantener sincronizado. Además, Render solo vuelve a desplegar un servicio cuando cambian archivos dentro de su Root Directory. |
| `CLAUDE.md` y `web/README.md` actualizados. | Quitar la regla de copia al repo espejo. |
| `frontend/datos/hurtos.json` quedó con fecha de carga 2026-12-08: `iniciar.py` volvió a procesar la base porque `config.json` tenía una fecha de modificación más reciente. Los totales no cambian. | Registro de lo ocurrido; no requiere acción. |

## Rama de trabajo: `main` (2026-12-09)

| Decisión | Motivo |
|---|---|
| Se trabaja y se despliega desde la rama `main`, que ya contiene todo lo de `prototype`. Render usa `main` en los dos servicios. `CLAUDE.md` actualizado. | Decisión del responsable para la entrega final. |

## IP del cliente en Render y script de verificación del despliegue (2026-12-09)

| Cambio | Motivo |
|---|---|
| Diagnóstico en Render (`/api/diagnostico-ip`): `X-Forwarded-For` llega con 3 entradas y la que coincide con `CF-Connecting-IP` (la IP que ve Cloudflare) es la 3.ª desde la derecha. Se fija `POSICION_IP_CLIENTE=3` y luego se quita `DIAGNOSTICO_IP`. | Con un encabezado falsificado por el cliente la lista crece por la izquierda, así que contar desde la derecha sigue dando la IP real. |
| Nuevo `pruebas/despliegue/verificar_despliegue.py`: revisa la API (salud, CORS, verificación previa, otro origen, que no sirva archivos), la IP con y sin encabezado falsificado, la web (página, Referer, que no publique código del backend) y, con `--limite`, que el 429 aparezca en la solicitud 61 aunque se cambie el encabezado. | Evidencia repetible del despliegue para la sección de pruebas. El entorno de desarrollo asistido no puede conectarse a onrender.com, así que lo ejecuta el responsable. |
| El script se probó antes contra un proxy local que imita a Cloudflare y Render (agrega cliente, IP de Cloudflare e IP interna): 14 de 15 revisiones correctas; la que falla es la de `config.json`, esperada porque en local la API tiene otra dirección. | Verificar la lógica antes de usarla en producción. |

Resultado del despliegue de la fase 1 (2026-12-09): `verificar_despliegue.py --limite` contra Render dio 15 de 15 revisiones correctas. Luego se fijó `POSICION_IP_CLIENTE=3` y se quitó `DIAGNOSTICO_IP`.

## Fase 2 — Consultas en Supabase (2026-12-09)

| Archivo | Cambio | Motivo |
|---|---|---|
| `backend/sql/esquema.sql` | Tabla `consulta` (id, fecha al minuto, periodo, franja, nivel, distancias, riesgos, tiempo de cálculo, resultado) con restricciones CHECK, índice por fecha y comentarios. RLS activada sin políticas; se revocan todos los permisos a `anon` y `authenticated`; `service_role` solo puede insertar. Termina con una consulta que muestra si RLS está activa y qué permisos quedan. | Única tabla real del sistema (HU_02e). Sin columnas para coordenadas, direcciones ni IP (RNF_02). La documentación de Supabase indica que con RLS activa y sin políticas la clave publicable no accede a nada, y recomienda además revocar los permisos de `anon` y `authenticated`. La clave secreta se salta la RLS, por eso a `service_role` se le deja solo INSERT (mínimo privilegio). |
| `backend/api/almacenamiento.py` | Nuevo `AlmacenSupabase`: `POST /rest/v1/consulta` con `urllib` (sin dependencias), clave secreta en el encabezado `apikey`, `Prefer: return=minimal`, User-Agent propio y espera máxima de 5 s. Nueva excepción `ErrorDeAlmacen` cuyo mensaje solo lleva el código o tipo de error. | Supabase indica enviar las claves nuevas en `apikey`, no en `Authorization`, y rechaza la clave secreta si la petición parece de un navegador. El cuerpo de un error de Supabase no se lee porque podría repetir los datos enviados. |
| `backend/api/configuracion.py`, `servidor.py` | Variables `SUPABASE_URL` y `SUPABASE_CLAVE_SECRETA` (la URL debe ser https). Con las dos se usa Supabase; sin ellas, el archivo local, y en modo api se avisa en la consola. | La clave vive solo en Render. El modo local sigue funcionando sin cuenta de Supabase. |
| `backend/api/manejador.py` | Si no se puede guardar: 503 y en la consola solo «No se pudo guardar una consulta: <motivo>». | Diagnosticar fallos sin escribir datos ni la clave. |
| `backend/api/validacion.py` | `periodo_*` debe ser `AAAA-MM` y los decimales se redondean a entero. | Mismas reglas que las restricciones de la tabla, para que la base nunca rechace algo que el servidor aceptó. |
| `pruebas/backend/prueba_almacen.py` | 10 pruebas con un Supabase falso local: ruta, clave en `apikey` y no en `Authorization`, cuerpo, error sin datos ni clave, Supabase caído, API → Supabase con 201, 503 sin datos en la consola, elección del almacén, URL sin https, validación igual a la tabla. | Verificar sin conectarse a Supabase. |
| `pruebas/backend/prueba_servidor.py` | Se cierran sockets en las pruebas. | Limpiar avisos de recursos. |
| `pruebas/despliegue/verificar_despliegue.py` | Nueva sección «Base de datos»: la API usa Supabase, una consulta de prueba (`resultado = prueba_despliegue`) se guarda, y con `SUPABASE_URL` y `SUPABASE_CLAVE_PUBLICABLE` comprueba que la clave publicable no puede leer ni escribir. El diagnóstico de IP se omite si está apagado. | Evidencia de la fase 2 en producción. Probado en local contra un Supabase falso: todas las revisiones de la base correctas. |
| `docs/API.md`, `README.md` | Variables nuevas, reglas de validación, 503 y esquema. | Documentación. |

Resultado local: 33 pruebas del backend y 29 del frontend pasan. El SQL no se pudo ejecutar en el entorno de desarrollo asistido (no hay PostgreSQL); se comprueba al correrlo en Supabase.
