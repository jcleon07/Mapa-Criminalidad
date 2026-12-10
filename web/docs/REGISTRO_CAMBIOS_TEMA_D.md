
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

Resultado de la fase 2 en producción (2026-12-09): `esquema.sql` en Supabase devolvió `rls_activada = true` y permisos `service_role: INSERT` únicamente. La primera verificación dio `almacen = archivo` porque el código aún no estaba en GitHub (el orden de pasos indicado tenía el push después de la verificación; error del asistente). Tras el push y el despliegue, `verificar_despliegue.py` dio la sección de base de datos completa: la API guarda en Supabase, la consulta de prueba se insertó, y la clave publicable recibe 401 (código PostgreSQL 42501, permisos insuficientes) al leer y al escribir.

## Fase 3 — Búsqueda por dirección con Nominatim (2026-12-09)

Política de Nominatim revisada el 2026-12-09 (operations.osmfoundation.org/policies/nominatim): máximo 1 solicitud por segundo, User-Agent que identifique la aplicación, atribución, caché obligatoria, sin autocompletar, poder cambiar de servicio si lo piden y no enviar datos personales.

| Archivo | Cambio | Motivo |
|---|---|---|
| `backend/api/perimetro.py` | Índice en rejilla de los sectores urbanos y prueba punto-en-polígono (regla par-impar, huecos fuera), portados de `frontend/js/dominio/geo.js`; usa `frontend/datos/sectores.json` y se carga la primera vez que se necesita. Devuelve también «barrio · localidad». | HU_05 pide resultados dentro del perímetro urbano; el servidor y la web deben estar de acuerdo sobre qué está dentro. |
| `backend/api/direcciones.py` | `normalizar` (abreviaturas de la nomenclatura de Bogotá → nombres completos, sin `#`/`No.`, agrega «, Bogotá»); `TurnoGlobal` (1 solicitud/s para toda la aplicación, en orden de llegada; si la espera pasa de 6 s responde «ocupado»); `CacheEnMemoria` (15 min, 200 entradas, llave = SHA-256 del texto normalizado); `ClienteNominatim` (recuadro de Bogotá de `config.json`, `bounded=1`, `countrycodes=co`, 5 resultados, User-Agent con contacto); `BuscadorDeDirecciones` (filtra por perímetro, quita repetidos, si no encuentra la placa intenta solo la vía, mensajes claros). | Cumplir la política de Nominatim y los criterios de HU_05 (nomenclatura de Bogotá, perímetro, varias opciones, mensaje si no se encuentra). La caché no guarda el texto como llave y vive solo en memoria (decisión del responsable). |
| `backend/api/manejador.py` | `POST /api/direcciones`: la dirección va en el cuerpo; validación (1–150 caracteres, solo los de una dirección); 503 con mensaje claro si Nominatim falla o hay demasiadas búsquedas; en la consola solo el motivo. | Restricción del proyecto: la dirección no puede ir en la URL ni en los registros. |
| `backend/api/configuracion.py`, `servidor.py` | Variables `NOMINATIM_URL` (por defecto el servidor público) y `NOMINATIM_CONTACTO`. | Política: identificar la aplicación y poder cambiar de servicio. |
| `pruebas/backend/prueba_direcciones.py` | 18 pruebas: normalización (11 variantes), validación, perímetro con puntos reales (Plaza de Bolívar dentro; Soacha y Sumapaz rural fuera) y con hueco, caché con vencimiento y sin texto en las llaves, turno (simulado y con hilos reales), opciones sin repetidos, vía cuando falta la placa, no encontrada, fuera del perímetro, caché, y de punta a punta con un Nominatim falso: parámetros y User-Agent, la dirección no va en la URL ni en la consola, 503 si Nominatim cae, búsquedas simultáneas respetan el turno. | Verificar sin conectarse a Nominatim (el entorno de desarrollo asistido no puede llegar a él). |
| `pruebas/despliegue/probar_direcciones.py` | 12 direcciones reales de lugares públicos escritas de distintas formas, más 2 casos negativos (dirección inexistente y otro municipio). Guarda una tabla en `docs/evidencias/` para el dossier. | Requisito: probar al menos 10 direcciones reales. Solo lugares públicos, porque la política pide no enviar datos personales. Probado aquí contra un Nominatim falso; con Nominatim real lo ejecuta el responsable. |
| `docs/API.md` | Contrato de `POST /api/direcciones` con ejemplos, errores, reglas para la pantalla (sin autocompletar, varias opciones, atribución, aviso de privacidad, ofrecer marcar en el mapa) y ejemplo en JavaScript. Variables nuevas. | Entrega para el tema C (pantalla de búsqueda). |
| `README.md` | Módulos nuevos, script de direcciones y estado de HU_05. | Documentación. |

Resultado local: 51 pruebas del backend y 29 del frontend pasan. Con el servidor real y sin acceso a Nominatim, `POST /api/direcciones` responde 503 con el mensaje para marcar el punto en el mapa, y la consola muestra solo el motivo.

### Fase 3, ronda 1 con direcciones reales y corrección (2026-12-09)

Ronda 1 (`docs/evidencias/direcciones_2026-12-09_ronda1.md`, contra Render y Nominatim real): 8 de 12 direcciones con placa se ubicaron en el lugar y la localidad correctos (Palacio Liévano, Universidad Nacional, Biblioteca Luis Ángel Arango, Uniandes, Unicentro, Virgilio Barco, Planetario) y la Plaza de Bolívar por nombre. Defectos encontrados al revisar resultado por resultado:

| Defecto | Causa | Corrección |
|---|---|---|
| Museo del Oro, Javeriana, Andino y Titán Plaza mostraron tramos de la misma vía en otras localidades (p. ej., Carrera 7 en Usme para la Javeriana), sin aviso. | OpenStreetMap no tiene esas placas y Nominatim devolvió la vía; el buscador aceptaba cualquier resultado dentro del perímetro. | Si el texto trae placa, solo se acepta un resultado con placa en la misma vía (`misma_via`, sin tildes ni mayúsculas, con alias de avenidas con nombre como Boyacá = Avenida Carrera 72). Si no hay, mensaje claro que sugiere buscar por nombre o marcar en el mapa. |
| «Calle 999 # 999-99» mostró lugares sin relación (Museo de Arte Moderno de Bogotá, C. C. Santafé). | El intento de respaldo con solo la vía hizo que Nominatim buscara por «Bogotá». | Se eliminó el respaldo: una sola consulta por búsqueda (además, menos carga para Nominatim). |
| La Universidad Nacional salió 3 veces y el Planetario 2. | La misma placa en varios objetos de OpenStreetMap a pocos metros. | Se unen resultados con el mismo nombre a menos de 250 m. |
| El script marcaba «OK» si había resultados, aunque estuvieran en otra localidad. | El criterio era insuficiente. | `probar_direcciones.py` ahora compara la localidad del primer resultado con la esperada y clasifica en correcto / sin resultado con mensaje / INCORRECTO; se agregaron dos búsquedas por nombre (Museo del Oro, C. C. Andino); cada corrida crea su propio archivo de evidencia. |

Pruebas nuevas en `prueba_direcciones.py` con los casos reales anteriores (23 en total). Resultado local: 56 pruebas del backend y 29 del frontend pasan. Falta la ronda 2 contra Nominatim real.

### Fase 3, ronda 2 con direcciones reales (2026-12-09) — fase cerrada

`docs/evidencias/direcciones_2026-12-09_0326.md`, contra Render y Nominatim real, 16 casos: **9 correctos, 7 sin resultado con mensaje claro, 0 incorrectos**.

- Direcciones con placa (12): 8 ubicadas en el lugar y la localidad correctos; 4 (Museo del Oro, Javeriana, Andino, Titán Plaza) sin resultado porque OpenStreetMap no tiene esas placas, con el mensaje que sugiere buscar por nombre o marcar en el mapa. Ninguna lleva a un punto equivocado.
- Por nombre: Plaza de Bolívar y Museo del Oro correctos; C. C. Andino no encontrado (mensaje claro).
- Negativos: «Calle 999 # 999-99» y «Parque Principal de Soacha» sin resultados, con mensaje.
- La Universidad Nacional aparece con 2 opciones a ~380 m dentro del campus (la misma placa en dos objetos de OpenStreetMap); se dejan ambas para que la persona elija (HU_05: varias opciones si las hay).
- Tiempo por búsqueda con la API despierta: 0,3 a 0,7 s.

Criterios de HU_05: nomenclatura de Bogotá (8 de 12 placas encontradas; las demás no existen en OpenStreetMap), resultados solo dentro del perímetro urbano, varias opciones cuando las hay y mensaje claro cuando no se encuentra.

## Fase 4 — Pruebas de carga y medición de tiempos (2026-12-09)

Decisión del responsable: no se hace la prueba simultánea con el equipo.

| Archivo | Cambio | Motivo |
|---|---|---|
| `pruebas/carga/banco_rutas.mjs` | Banco de RNF_01 en Node con el mismo código del navegador (`dominio/`) y la red real: 100 pares origen–destino al azar por tramo (0,5–2, 2–5, 5–10 y 10–20 km), semilla fija, puntos dentro del perímetro; reproduce `calcular()` de `consulta.js` (corredor, grafo, ajuste, ruta corta y alternativa, reintento). Mide en frío (interpretando las celdas) y en tibio, y guarda las celdas de cada viaje. | Las rutas se calculan en el navegador: lo que hay que medir es el cálculo en un equipo y, aparte, la descarga. |
| `pruebas/carga/carga_servidor.py` | 20 usuarios simultáneos sin pausa durante 60 s contra el mismo código de la API en otro proceso (límite por IP subido, consultas en archivo temporal, Nominatim falso). | Capacidad de nuestro código. Desde un solo equipo no se pueden simular 20 usuarios contra Render sin chocar con el límite de 60/min (RNF_02); una prueba de carga contra Nominatim está prohibida por su política. |
| `backend/api/servidor.py` | Nuevo `ServidorHTTP`: cola de conexiones pendientes de 128 (antes la de Python, 5). | **Hallazgo de la prueba de carga:** con la cola de 5 hubo 1 error y picos de ~3,3 s (conexiones rechazadas que el cliente reintenta 1 o 3 s después). Con 128: 0 errores y peor caso de 135 ms, con la misma capacidad (~660 solicitudes/s). La mediana sube de 8 a 29 ms porque ahora las conexiones esperan en la cola en vez de quedar fuera de la medición. |
| `pruebas/carga/latencia_render.py` | Contra Render: arranque en frío, 50 solicitudes en ~1 min desde 5 usuarios (dentro del límite), descarga del arranque y de las celdas de un viaje real del p95 de cada tramo (6 en paralelo, comprimido, 3 repeticiones), 20 descargas simultáneas del arranque y RNF_01 de punta a punta (descarga + cálculo) con estimación a 5, 10 y 20 Mbps. | Tiempos reales con la red, Supabase y la CPU del plan gratuito. Probado aquí contra servidores locales; lo ejecuta el responsable (el entorno asistido no llega a onrender.com). |
| `backend/sql/medicion.sql` | Percentil 95 de `tiempo_calculo_ms` en Supabase (total, por distancia y por resultado), sin las filas de prueba. | `tiempo_calculo_ms` lo mide el navegador e incluye la descarga de celdas: es RNF_01 de punta a punta en dispositivos reales. |
| `README.md` | Scripts y archivos nuevos. | Documentación. |

Resultados locales (equipo: Intel Core i7-5500U de 2015, 2 núcleos, Node 22):
- Banco de rutas, 400 viajes por toda la ciudad (`docs/evidencias/banco_rutas_2026-12-09_0835.json`): cálculo en frío p50 57 ms, **p95 302 ms**, máximo 404 ms; **100 % en 5 s o menos**; ningún viaje sin camino. Por tramo (p95 en frío): 27 ms (0,5–2 km), 60 ms (2–5), 167 ms (5–10) y 335 ms (10–20 km).
- Peso de las celdas que descarga un viaje (p95, sin comprimir): 0,66 MB (0,5–2 km), 1,9 MB (2–5), 4,7 MB (5–10) y 9,1 MB (10–20 km); comprimidas pesan cerca del 45 %. **La descarga, no el cálculo, es lo que puede superar 5 s en viajes largos con conexiones lentas**; se mide en Render.
- Carga de la API (`docs/evidencias/carga_local_*.md`): ver la fila del hallazgo de la cola.
- 56 pruebas del backend y 29 del frontend pasan.

### Fase 4, resultados en Render (2026-12-09)

Evidencias: `docs/evidencias/latencia_render_2026-12-09_0345.md` y `..._0348.md` (conexión del responsable: ~4–6 Mbps).

- **API en producción** (5 usuarios, 50 solicitudes en ~1 min, 0 errores en las dos corridas): `GET /api/salud` mediana ~270 ms; `POST /api/consultas` mediana ~390 ms, p95 0,9–1,0 s (incluye la inserción en Supabase); `POST /api/direcciones` con la dirección en caché mediana ~275 ms. El registro de consultas no hace esperar a la persona (se envía sin esperar respuesta).
- **Sitio estático**: Render entrega los archivos comprimidos (las celdas pesan ~36 % de su tamaño). El arranque de la aplicación transfiere 278 KB (0,5–1,0 s). 20 descargas simultáneas del arranque: 0 errores.
- **Arranque en frío**: la medición con `--frio` no es válida (se hizo 3 minutos después de otra corrida, con la API despierta). Pendiente.
- **Arranque en frío (válido)**: `docs/evidencias/latencia_render_2026-12-09_0912.md`, tras unas 5 horas sin uso: **primera respuesta en 17,5 s** (código 200). El resto de esa corrida repite los valores anteriores (0 errores; API mediana 289–453 ms; misma descarga), lo que muestra que las mediciones son estables. Consecuencia: la web abre y calcula rutas igual (no espera a la API); la primera búsqueda por dirección tras un periodo sin uso puede tardar ~20 s, dentro de la espera máxima de 90 s del cliente.
- **Supabase (`medicion.sql`)**: 0 consultas reales. Se comprobó en el navegador integrado con la web publicada que la cadena funciona (al calcular una ruta, la aplicación envió `POST /api/consultas` y recibió 201, con `tiempo_calculo_ms` = 294): el 0 se debe a que nadie había usado la web publicada desde la fase 2. Las 1–2 filas que dejó esa verificación son del asistente, no de usuarios. **No hay datos de uso real para RNF_01.**

**Conclusión de RNF_01 (≤ 5 s en el 95 % de los casos)**, de punta a punta (descarga de celdas + cálculo):

| Tramo (línea recta) | Total medido en Render, viaje del p95 | Estimado sobre los 400 viajes del banco, a ~4 Mbps / ~5,6 Mbps: % en 5 s o menos |
|---|---|---|
| 0,5–2 km | 0,4–0,8 s | 100 % / 100 % |
| 2–5 km | 1,2–1,9 s | 100 % / 100 % |
| 5–10 km | 2,3–3,3 s | 100 % / 100 % |
| 10–20 km | 5,7–6,6 s | 56 % / 95 % |
| Todos (100 por tramo) | — | 89 % / 98,8 % |

La estimación por viaje usa el peso de sus celdas, la compresión medida en Render (0,36) y la velocidad medida en la conexión del responsable (peor y mejor de las repeticiones del viaje de 10–20 km); el cálculo es el p95 en frío del banco en un i7-5500U de 2015. Lectura: **se cumple para viajes de hasta 10 km incluso con una conexión de ~4 Mbps**; en viajes de 10–20 km (2 a 4 horas a pie) depende de la conexión: con ~5,6 Mbps llega al límite (95 %) y con ~4 Mbps no (56 %). El cálculo nunca es el cuello de botella (p95 0,3 s); lo es la descarga de las celdas la primera vez que se consulta una zona. Los 20 usuarios simultáneos no compiten por el cálculo (cada uno usa su dispositivo) y el sitio estático los atendió sin errores.


Fase 4 cerrada (2026-12-09).

## Fase 5 — Documentación (2026-12-09)

| Archivo | Contenido | Motivo |
|---|---|---|
| `docs/dossier_1_4.md` y Google Doc «Ruta Segura Bogotá · 1.4 Servidor y base de datos» | Sección 1.4 del dossier: arquitectura (componentes, decisiones y alternativas), despliegue, mapa de API con seguridad y privacidad, modelo entidad-relación, búsqueda por dirección, pruebas y resultados (incluida la conclusión de RNF_01), limitaciones y fuentes. | Entregable del tema D. El dossier del equipo está en Google Docs (decisión del responsable); el Markdown queda como fuente versionada. |
| `docs/diagramas/` | Arquitectura, despliegue, secuencia de registro de una consulta, secuencia de búsqueda por dirección y modelo entidad-relación (la tabla `consulta` real y las seis entidades del Hito 2 como arquitectura objetivo), en Mermaid editable, SVG y PNG. | Diagramas para el dossier (decisión: imágenes y fuente editable). |
| `docs/INSTALACION_Y_DESPLIEGUE.md` | Ejecución local, pruebas, creación del despliegue en Supabase y Render paso a paso, revisión antes de una presentación y problemas conocidos. | Para el tema E. |
| `docs/SERVICIOS_LIMITES_PRECIOS.md` | Render, Supabase, Nominatim, teselas de OpenStreetMap y GitHub: plan, límites, precios y cómo se cumplen las políticas, con fuentes consultadas el 2026-12-09. | Para el tema F. |
| `docs/PARA_TEMA_B_ENDPOINTS_Y_TABLAS.md` | Endpoints, tabla `consulta` columna por columna y entidades de la arquitectura objetivo con su equivalente actual. | Para el tema B. |
| `docs/PARA_TEMA_A_Y_DECLARACION_IA.md` | Resumen por fases y datos para la declaración de uso de IA (herramienta, qué hizo la IA, qué hizo el responsable, correcciones y verificación). | Para el tema A. |
| `README.md` | Lista de documentos. | Documentación. |

Fase 5 cerrada (2026-12-09).

### Ajuste posterior (2026-12-09)

| Cambio | Motivo |
|---|---|
| `INSTALACION_Y_DESPLIEGUE.md`, `SERVICIOS_LIMITES_PRECIOS.md`, `PARA_TEMA_B_ENDPOINTS_Y_TABLAS.md` y `PARA_TEMA_A_Y_DECLARACION_IA.md` se unieron en `docs/ENTREGA_TEMA_D_EQUIPO.md` (una sección por tema), sin cambiar el contenido; referencias actualizadas en `dossier_1_4.md` y `README.md`. | Pedido del responsable: un solo documento para los demás temas. |

### Sección 1.4 resumida y figuras legibles (2026-12-09)

| Cambio | Motivo |
|---|---|
| Google Doc de la sección 1.4 resumido de 10 a 4 páginas (unas 940 palabras): seis secciones, dos figuras y cuatro tablas cortas; el resto queda en `API.md` y `ENTREGA_TEMA_D_EQUIPO.md`. | Pedido del responsable: más corto y sin relleno. |
| Figuras de arquitectura y entidad-relación rehechas con Graphviz (`diagramas/*.dot`): letra de 8,5 a 9,5 pt al ancho de la página (antes ~4 pt). | Las figuras no se leían. |

## Fase 6 — Tablas del Hito 2 en la base y uso desde la web (2026-12-09)

| Archivo | Cambio | Motivo |
|---|---|---|
| `backend/sql/esquema_mapa.sql` | Tablas `fuente_corte`, `barrio`, `nodo_vial`, `segmento_vial` y `estadistica_hurto_barrio` con PostGIS, restricciones, seguridad por filas sin políticas y sin permisos públicos. Funciones `datos_sectores`, `datos_hurtos`, `red_indice` y `red_celdas`, que devuelven el mismo JSON que los archivos del ETL, y funciones de carga por lotes. | Pedido del responsable: que la base sea fiel al Hito 2 y que la web la use. |
| (mismo) | Cambios frente al Hito 2: el mes en la clave de `estadistica_hurto_barrio`; `conteo_hechos` numérico (hay conteos fraccionarios: 6229 de 84 917); sin `indice_riesgo`; `id_osm_way` no único; `id_barrio_vecino` (HU_02d); `codigo_localidad` puede ir vacío (un sector rural). | La aplicación filtra por periodo; R depende de la elección de la persona; los datos reales lo exigen (lo encontró la primera carga). |
| `backend/etl/cargar_supabase.py` | Sube los datos del ETL a Supabase por lotes (RPC con la clave secreta, desde variables de entorno) y verifica que la base devuelva exactamente lo mismo que `frontend/datos/`. Muestra el espacio ocupado. | Cargar y comprobar sin pasos manuales. |
| `backend/etl/construir_datos.py` | Escribe también `datos/red_osm.json` (id de OSM de cada nodo y vía de cada tramo, con su nombre), ignorado por git. | Llenar `id_osm_nodo`, `id_osm_way` y `nombre_calle` del modelo. |
| `backend/api/datos.py`, `manejador.py`, `servidor.py`, `configuracion.py` | `GET /api/datos/sectores`, `/api/datos/hurtos`, `/api/red/indice` y `POST /api/red/celdas` (un lote por consulta, claves en el cuerpo). Caché en memoria con precarga de toda la red al arrancar, gzip, `X-Origen-Datos` y `DATOS_MAPA`. | Que la web lea la base sin gastar el límite de 60/min y sin que cada consulta espere a la base. |
| `frontend/js/servicios/carga.js`, `app.js`, `estado.js`, `interfaz/acerca.js`, `config.json` | La web pide los datos a la API; si no responde en 4 s (o 5 s las celdas), usa los archivos del sitio estático el resto de la sesión. «Acerca de los datos» dice de dónde se cargaron. | Restricción: con el servidor dormido o caído la web sigue calculando rutas. |
| `frontend/js/servicios/registro.js`, `backend/api/validacion.py`, `backend/sql/esquema.sql`, `medicion.sql` | Columna `fuente_datos` (supabase o archivos) en `consulta` y RNF_01 separado por origen. | Medir con honestidad el efecto de leer de la base. |
| `pruebas/backend/prueba_datos_mapa.py`, `pruebas/frontend/carga.test.js`, `pruebas/sql/` | 16 pruebas de backend y 8 de frontend nuevas; imitación mínima de PostGIS para probar el SQL en un PostgreSQL local; imitación local de la API REST de Supabase para la prueba de punta a punta. | No hay acceso a Supabase desde el entorno del asistente. |
| `pruebas/despliegue/verificar_despliegue.py`, `pruebas/carga/latencia_render.py` | Revisan los datos desde la base (iguales a los archivos, origen supabase, sin acceso con la clave publicable) y miden los tiempos de la base frente al sitio estático. | Verificar y medir en producción. |

Resultados en el entorno del asistente (PostgreSQL 16 local con la imitación de PostGIS, no Supabase):

- Carga completa en 19 s; verificación: sectores, hurtos e índice iguales y 215 de 215 celdas iguales.
- Espacio: 134 MB con índices (la imitación guarda la geometría como GeoJSON; en Supabase lo mide la carga).
- `red_celdas` para las 20 celdas más densas: 1,4 s; por eso la API precarga toda la red al arrancar (7,2 s en local).
- Prueba en navegador (Chrome) contra esa base: datos y celdas desde la base, ruta calculada en 220 ms con la red precargada; con la base apagada, la web usó los archivos y calculó la ruta (175 ms).
- 72 pruebas del backend (1 omitida sin PostgreSQL) y 37 del frontend pasan.

No probado todavía: Supabase real con PostGIS, Render y tiempos en producción. Quedan para cuando el responsable cargue la base y despliegue (pasos en `ENTREGA_TEMA_D_EQUIPO.md`, 2.4.1).

### Primera carga en Supabase (2026-12-09)

| Resultado o cambio | Motivo |
|---|---|
| Carga completa en Supabase en 119 s (550 000 filas); `sectores.json` y `hurtos.json` iguales. | Primera prueba contra PostGIS real, ejecutada por el responsable. |
| `red_indice` falló con «canceling statement due to statement timeout» (código 57014). | Supabase limita el tiempo de cada consulta de la API; la función cruzaba tramos con nodos sobre tablas recién cargadas y sin estadísticas. En el PostgreSQL local tardaba 0,5 s, por eso no se vio antes. |
| `red_indice` y `red_celdas` cuentan y filtran los tramos por rango de `id_nodo_origen` (los nodos de una celda son consecutivos), sin cruzar tablas; nueva función `analizar_datos_mapa()` (ANALYZE) que la carga ejecuta antes de verificar; celdas de 8 en 8 en la verificación y en la API. | En local: `red_indice` de 0,53 s a 0,15 s; 20 celdas densas de 1,4 s a 0,9 s; la prueba completa pasa con un límite de 3 s por consulta. |

## Búsqueda por dirección en la web (HU_05) y cifras de producción (2026-12-09)

| Cambio | Motivo |
|---|---|
| Nuevo `frontend/js/servicios/direcciones.js`: revisa el texto con las mismas reglas que el servidor (1 a 150 caracteres, letras, números y `# . , - / ° º`) y hace `POST /api/direcciones` con espera máxima de 90 s. Traduce 400, 429 y 503 (con `Retry-After`) y la falta de conexión a mensajes para la persona. | La pantalla de HU_05 era lo único del contrato de `API.md` sin implementar en la web. |
| Nuevo `frontend/js/interfaz/busqueda.js` y formulario en «Tu trayecto a pie» (`index.html`, `estilos.css`): sin autocompletar; busca al pulsar «Buscar» o Enter; «Buscando…» y, a los 3 s, aviso de que el servidor puede estar despertando; con una opción la fija, con varias muestra una lista; aviso si el resultado es una vía; atribución a OpenStreetMap siempre visible; tras un 429 o 503 el botón espera lo que indica `Retry-After`. | Reglas 1 a 6 de la pantalla en `API.md` y política de uso de Nominatim. |
| El punto elegido se fija con `fijarPunto`, igual que al tocar el mapa (se ajusta a la calle más cercana y se calculan las rutas); el mapa se mueve al punto si no está a la vista (`Mapa.irA`). El rótulo dice «origen» o «destino» según el punto que toca fijar, y «Borrar» limpia la búsqueda. | Que buscar y tocar el mapa den el mismo resultado. |
| «Acerca de los datos»: Nominatim en las fuentes y aviso de privacidad (el texto se envía a Nominatim desde el servidor, que no guarda lo buscado; Nominatim no recibe la IP de la persona). Textos de la guía y de «¿Cómo se usa?» mencionan la búsqueda. | Regla 7 de la pantalla. |
| Nueva prueba `pruebas/frontend/direcciones.test.js` (5 casos): validación, dirección en el cuerpo y nunca en la URL, opciones, sin resultados y errores. Frontend: 42 pruebas; backend: 72 (1 omitida sin PostgreSQL). Todas pasan. | |
| Prueba en Chrome contra la API local con un Nominatim falso (el entorno de desarrollo no llega al real): origen con una opción, destino con dos opciones y ruta calculada, dirección inexistente con invitación a marcar en el mapa, texto con caracteres no válidos rechazado sin llamar al servidor, 0 errores en la consola. No se probó contra Nominatim real desde la web: queda para el responsable en el sitio publicado. | |
| `docs/dossier_1_4.md`: cifras de producción del responsable (18 de 18 revisiones, carga de 550 000 filas en 119 s, registro con mediana de 0,3 s, tiempos de RNF_01 a ~14 Mbps). | Reemplazar las cifras locales por las medidas en producción. |

## Placas que OpenStreetMap no tiene: ubicación por el cruce de calles (2026-12-10)

| Cambio | Motivo |
|---|---|
| Si Nominatim no devuelve la placa pedida, la API busca en Supabase el cruce de la vía con la vía de la placa («Calle 39G Sur # 68G-64» -> cruce de la Calle 39G Sur con la Carrera 68G) y fija el punto en esa esquina, con `tipo` `cruce`. Nuevas funciones `public.clave_via` y `public.buscar_cruce` y un índice sobre el nombre de la calle en `segmento_vial` (`backend/sql/esquema_mapa.sql`); `partes_de_placa`, `con_alias` y `_por_cruce` en `backend/api/direcciones.py`. Si Nominatim no responde, una placa se busca igual por su cruce. | Caso reportado: «Cl. 39g Sur # 68G-64» existe (aparece en Google Maps), pero OpenStreetMap solo tiene la Calle 39G Sur, sin placas; la API la daba por no encontrada. Comprobado contra la API publicada: Nominatim devuelve la vía en cuatro barrios distintos y ninguna placa. |
| La web avisa que el punto es la esquina de la cuadra (`frontend/js/interfaz/busqueda.js`). | El punto puede quedar hasta a una cuadra de la puerta. |
| Pruebas: 6 casos nuevos en `pruebas/backend/prueba_direcciones.py` (análisis de la placa, cruce con nodos repetidos, la placa exacta gana, sin cruce o sin base, fuera del perímetro, Nominatim caído). La función SQL se probó en el PostgreSQL local con tramos de ejemplo y con el rol `anon`, que no puede ejecutarla. | |
| Pendiente del responsable: ejecutar en Supabase el bloque nuevo de `esquema_mapa.sql` y comprobar que `segmento_vial.nombre_calle` tiene datos (se llena desde `datos/red_osm.json` al cargar). No se probó contra la base de producción. | |
