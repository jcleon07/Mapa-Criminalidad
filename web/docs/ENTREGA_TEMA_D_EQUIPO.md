# Tema D · Servidor y base de datos: información para el equipo

Responsable: Juan Camilo López León. Un solo documento con lo que los demás temas necesitan del servidor y la base de datos. El texto para el dossier está en `dossier_1_4.md`; el contrato completo de la API, en `API.md`; el registro detallado de cambios, en `REGISTRO_CAMBIOS_TEMA_D.md`.

| Sección | Para |
|---|---|
| 1. Endpoints y tablas | Tema B |
| 2. Instalación y despliegue | Tema E |
| 3. Servicios externos, límites y precios | Tema F |
| 4. Cambios por fase y declaración de uso de IA | Tema A |

La pantalla de búsqueda por dirección (tema C) ya está en la web y sigue el contrato de `POST /api/direcciones` en `API.md`.

## 1. Endpoints y tablas (tema B)

Puntos de contacto entre la web y el backend, y del modelo de datos. El contrato completo, con ejemplos de cada respuesta, está en `API.md`; el esquema exacto de la base, en `../backend/sql/esquema.sql`. Diagramas en `diagramas/` (Mermaid editable, SVG y PNG).

### Endpoints

Base de la API publicada: `https://ruta-segura-bogota-api.onrender.com`. La web publicada: `https://ruta-segura-bogota.onrender.com`.

| Método y ruta | Servido por | Para qué | Cuerpo | Respuestas |
|---|---|---|---|---|
| `GET /` y archivos estáticos | Sitio estático | Página, código y `config.json`; también `datos/*.json`, que la web usa como respaldo | — | 200 |
| `GET /api/salud` | API | Saber si la API está viva; la web lo llama al abrir para despertarla | — | 200 `{"ok": true, "almacen": "supabase", "datos": "supabase"}` |
| `GET /api/datos/sectores` | API (tabla `barrio`) | Sectores catastrales, mismo formato que `datos/sectores.json` | — | 200 · 503 |
| `GET /api/datos/hurtos` | API (tabla `estadistica_hurto_barrio`) | Hurtos por sector, franja y mes, formato de `datos/hurtos.json` | — | 200 · 503 |
| `GET /api/red/indice` | API (`nodo_vial`, `segmento_vial`) | Índice de la red peatonal, formato de `datos/red/indice.json` | — | 200 · 503 |
| `POST /api/red/celdas` | API (`nodo_vial`, `segmento_vial`) | Celdas de la red de un trayecto, en una sola solicitud | `{"claves": ["221_-3704", ...]}`, máx. 250 | 200 · 400 · 413 · 503 |
| `POST /api/consultas` | API (tabla `consulta`) | Registro anónimo de cada consulta (HU_02e) | campos de la tabla `consulta` (sin `id` ni `fecha`), máx. 2 KB | 201 · 400 · 403 · 413 · 429 · 503 |
| `POST /api/direcciones` | API | Búsqueda por dirección (HU_05) | `{"direccion": "Cra 8 # 10-65"}` | 200 `{consulta, resultados, mensaje, atribucion}` · 400 · 403 · 429 · 503 |
| `OPTIONS /api/*` | API | Verificación previa de CORS | — | 204 (origen permitido) · 403 |

Reglas comunes a `/api`: límite de 60 solicitudes por minuto por IP (`429` con `Retry-After: 60`), CORS solo para la web publicada y `localhost`, errores como `{"error": "mensaje"}`, y nunca se guardan ni se escriben en los registros la IP, coordenadas ni direcciones. Si las rutas de datos no responden a tiempo (4 s al abrir, 5 s por lote de celdas), la web usa los archivos del sitio estático por el resto de la sesión.

### Tablas implementadas (Supabase, PostgreSQL + PostGIS)

Seis tablas: `consulta` (`backend/sql/esquema.sql`) y las cinco del mapa (`backend/sql/esquema_mapa.sql`). Todas con seguridad por filas activada y sin políticas, sin permisos para `anon` ni `authenticated`; el servidor (`service_role`) solo inserta en `consulta` y solo lee e inserta en las del mapa (las llena `backend/etl/cargar_supabase.py`).

| Tabla | Clave | Columnas principales | Relaciones | Filas |
|---|---|---|---|---|
| `fuente_corte` | `id_fuente` | `nombre_fuente` (único: catastro, osm, dijin), `descripcion`, `fecha_corte`, `total_registros_cargados`, `detalle` (jsonb con los metadatos del corte) | — | 3 |
| `barrio` | `id_barrio` | `codigo_barrio` (único), `nombre_barrio`, `codigo_localidad`, `localidades_vecinas`, `urbano`, `area_m2`, `radio_halo_m`, `centroide` (Point), `geometria_poligono` (MultiPolygon) | contiene `segmento_vial`; tiene `estadistica_hurto_barrio` | 1230 (1000 urbanos) |
| `nodo_vial` | `id_nodo` | `id_osm_nodo` (único), `geometria_punto` (Point), `celda` | origen y destino de `segmento_vial` | 190 667 |
| `segmento_vial` | `id_segmento` | `id_osm_way`, `nombre_calle`, `longitud_metros`, `tiempo_base_segundos`, `geometria_linea` (LineString) | FK a `barrio` (`id_barrio`, `id_barrio_vecino`) y a dos `nodo_vial` | 273 938 |
| `estadistica_hurto_barrio` | (`id_barrio`, `franja_horaria`, `mes`) | `conteo_hechos` (puede ser fraccionario: un caso de un nombre de barrio compartido se reparte por área) | FK a `barrio` | 84 917 (solo meses con casos) |
| `consulta` | `id` | `fecha`, `periodo_desde`, `periodo_hasta`, `franja`, `nivel`, distancias, riesgos, `tiempo_calculo_ms`, `resultado`, `fuente_datos` | ninguna: es anónima | crece con el uso |

Cambios frente al Hito 2: `estadistica_hurto_barrio` lleva el mes en la clave (la aplicación filtra por periodo); no se guarda `indice_riesgo` (R depende del periodo y la franja que elige la persona y se calcula en el navegador); `id_osm_way` no es único (una vía se parte en varios tramos); `id_barrio_vecino` registra el sector vecino de los tramos sobre un límite (HU_02d). `reporte_fuente_barrio` sigue como arquitectura objetivo: la aplicación no la usa.

La API lee las tablas con cuatro funciones SQL (`datos_sectores`, `datos_hurtos`, `red_indice`, `red_celdas`) que devuelven el mismo JSON que los archivos del ETL; `cargar_supabase.py` comprueba al final que sean idénticos.

Diagrama completo: `diagramas/entidad_relacion.png` (fuente: `diagramas/entidad_relacion.dot`).

## 2. Instalación y despliegue (tema E)

Ruta Segura Bogotá: repositorio `jcleon07/Mapa-Criminalidad`, rama `main`, carpeta `web/`. Este documento explica cómo ejecutarlo en un computador, cómo se publica en Render y Supabase, y qué revisar antes de una presentación.

### 2.1 Ejecutar en un computador

Requisitos: Python 3.8 o superior, Git e internet. Node 21 o superior solo para las pruebas del frontend. No hay paquetes que instalar.

```
git clone https://github.com/jcleon07/Mapa-Criminalidad.git
cd Mapa-Criminalidad/web
python iniciar.py
```

`iniciar.py` descarga lo que falte (sectores catastrales, localidades, calles de OpenStreetMap, Leaflet y fuentes), construye los datos, carga la base de hurtos y abre la aplicación en `http://localhost:8000`. Los datos ya generados vienen en el repositorio (`web/frontend/datos/`), así que la primera ejecución solo descarga lo necesario.

| Comando | Para qué |
|---|---|
| `python iniciar.py --publico` | Abrirla desde un celular en la misma red (`http://IP-del-computador:8000`) |
| `python iniciar.py --actualizar` | Reconstruir los datos tras cambiar `web/frontend/config.json` o `web/datos/equivalencias.csv` |
| `python iniciar.py --zona todo` | Descargar las calles de toda Bogotá urbana |
| `python -m backend.api` | Solo el servidor (la web y la API), sin preparar datos |

La base DIJIN de hurtos (`580 VARIOS DELITOS BOGOT.xlsb`) no está en el repositorio porque no se redistribuye. `iniciar.py` la busca en `web/` y en las dos carpetas superiores; solo hace falta para regenerar `hurtos.json`.

En modo local las consultas se guardan en `web/registros/consultas.jsonl` (ignorado por git). Para probar con Supabase en local, define antes `SUPABASE_URL` y `SUPABASE_CLAVE_SECRETA` en la terminal.

### 2.2 Pruebas

Desde `web/`:

```
python -m unittest discover -s pruebas/backend -p "prueba_*.py"   # backend: 72 pruebas
npm test                                                          # frontend: 42 pruebas (Node 21+)
```

Con Node 20 o anterior: `node --test pruebas/frontend/carga.test.js pruebas/frontend/direcciones.test.js pruebas/frontend/registro.test.js pruebas/frontend/riesgo.test.js pruebas/frontend/rutas.test.js`.

Prueba del SQL sin Supabase (opcional, Linux o macOS con PostgreSQL instalado): `bash pruebas/sql/preparar_local.sh` crea una base local con una imitación mínima de PostGIS y `RUTA_SEGURA_PG=1` activa la prueba que carga todos los datos y verifica. La prueba real es `python backend/etl/cargar_supabase.py --verificar` contra Supabase.

Pruebas contra el despliegue (se ejecutan desde un computador; no van en el flujo normal):

| Script | Qué revisa |
|---|---|
| `python pruebas/despliegue/verificar_despliegue.py --limite` | API, CORS, IP detrás del proxy, web publicada, base de datos y límite de 60/min (deja la IP bloqueada 1 minuto) |
| `python pruebas/despliegue/probar_direcciones.py` | 16 búsquedas reales de direcciones |
| `node pruebas/carga/banco_rutas.mjs` | Tiempo de cálculo de rutas (RNF_01) |
| `python pruebas/carga/carga_servidor.py` | 20 usuarios simultáneos contra la API en local |
| `python pruebas/carga/latencia_render.py [--frio]` | Tiempos reales en Render |

Los resultados quedan en `web/docs/evidencias/`.

### 2.3 Arquitectura del despliegue

| Pieza | Dónde | Dirección |
|---|---|---|
| Web (sitio estático) | Render Static Site, gratuito | https://ruta-segura-bogota.onrender.com |
| API | Render Web Service, gratuito, región Virginia | https://ruta-segura-bogota-api.onrender.com |
| Base de datos | Supabase, gratuito, región East US (North Virginia) | tablas `consulta`, `fuente_corte`, `barrio`, `nodo_vial`, `segmento_vial`, `estadistica_hurto_barrio` |

Los dos servicios de Render salen del mismo repositorio y rama. Render solo vuelve a desplegar un servicio cuando un `git push` cambia archivos dentro de su carpeta raíz.

### 2.4 Crear el despliegue desde cero

#### 2.4.1 Supabase

1. supabase.com → registrarse con GitHub → organización con plan Free → New project (nombre `ruta-segura-bogota`, región East US (North Virginia), contraseña de la base en un gestor de contraseñas).
2. SQL Editor → New query → pegar `web/backend/sql/esquema.sql` → Run. Debe mostrar `rls_activada = true` y permisos `service_role:INSERT`.
3. SQL Editor → New query → pegar `web/backend/sql/esquema_mapa.sql` → Run. Activa PostGIS, crea las cinco tablas del mapa y sus funciones. Debe mostrar `rls_activada = true` en las cinco y solo permisos de `service_role`.
4. Project Settings → Data API: copiar la Project URL. Project Settings → API Keys: crear o revelar una clave secreta (`sb_secret_...`). Guardarla en un gestor de contraseñas; nunca en el repositorio ni en un chat.
5. Cargar los datos desde un computador, en `web/` (PowerShell; la clave solo vive en esa terminal):
   ```
   $env:SUPABASE_URL="https://<proyecto>.supabase.co"; $env:SUPABASE_CLAVE_SECRETA="sb_secret_..."
   python backend/etl/cargar_supabase.py
   ```
   Sube unas 550 000 filas en lotes y al final verifica que la base devuelva lo mismo que `frontend/datos/` (debe decir «igual» en todo y «215 de 215» celdas) y muestra el espacio ocupado. Repetirlo cada vez que se vuelva a correr el ETL. Para llenar también `id_osm_nodo`, `id_osm_way` y `nombre_calle`, ejecutar antes `python backend/etl/construir_datos.py` (genera `web/datos/red_osm.json`; necesita las descargas de `datos/crudos/`).

#### 2.4.2 API en Render (Web Service)

New → Web Service → repositorio `Mapa-Criminalidad`.

| Campo | Valor |
|---|---|
| Name | `ruta-segura-bogota-api` |
| Language | Python 3 |
| Branch | `main` |
| Region | Virginia (US East) |
| Root Directory | `web` |
| Build Command | `echo sin dependencias` |
| Start Command | `python -m backend.api` |
| Instance Type | Free |
| Health Check Path | vacío (si apunta a `/api/salud`, las revisiones cuentan contra el límite de 60/min) |

Variables de entorno (Environment):

| Variable | Valor |
|---|---|
| `MODO` | `api` |
| `ORIGENES_PERMITIDOS` | `https://ruta-segura-bogota.onrender.com,http://localhost:8000,http://127.0.0.1:8000` |
| `POSICION_IP_CLIENTE` | `3` (si se crea en otro proveedor, comprobarlo con `DIAGNOSTICO_IP=1` y `/api/diagnostico-ip`) |
| `SUPABASE_URL` | la Project URL |
| `SUPABASE_CLAVE_SECRETA` | la clave `sb_secret_...` |
| `NOMINATIM_CONTACTO` | correo del responsable (identifica la aplicación ante Nominatim) |

En los Logs, al arrancar, no debe aparecer «AVISO: sin SUPABASE_URL…» y, unos segundos después, debe aparecer «Datos del mapa en memoria: 215 celdas…». Hay que cargar los datos (2.4.1, paso 5) antes de desplegar esta versión de la API; si la base está vacía, la web funciona igual con los archivos, pero no usa la base.

#### 2.4.3 Web en Render (Static Site)

New → Static Site → mismo repositorio.

| Campo | Valor |
|---|---|
| Name | `ruta-segura-bogota` |
| Branch | `main` |
| Root Directory | `web/frontend` |
| Build Command | vacío (si el formulario lo exige: `echo sin compilacion`) |
| Publish Directory | `.` |

Si Render asigna otras direcciones (porque el nombre estaba tomado), actualizar `api_publica` en `web/frontend/config.json` y `ORIGENES_PERMITIDOS` en la API.

#### 2.4.4 Comprobar

```
python pruebas/despliegue/verificar_despliegue.py
```

Debe terminar con todas las revisiones correctas. Para comprobar la seguridad de la base desde afuera, definir antes `SUPABASE_URL` y `SUPABASE_CLAVE_PUBLICABLE` (la clave publicable, nunca la secreta).

### 2.5 Antes de una presentación

1. **Supabase pausa los proyectos gratuitos tras 7 días sin actividad.** Si nadie usó la aplicación en la última semana, entrar al panel de Supabase y reanudar el proyecto si aparece pausado. Mientras esté pausado, la web calcula rutas pero las consultas no se guardan.
2. **La API se duerme tras 15 minutos sin uso** y tarda ~17,5 s en despertar (medido). Abrir la web unos minutos antes: al cargar, despierta la API. La primera visita después de dormir usa los archivos de respaldo (la API no alcanza a responder en 4 s); al recargar la página, los datos ya salen de la base. «Acerca de los datos» dice de dónde se cargaron en esa sesión.
3. Ejecutar `python pruebas/despliegue/verificar_despliegue.py` y revisar que todo salga correcto.

### 2.6 Problemas conocidos y su solución

| Síntoma | Causa | Solución |
|---|---|---|
| El mapa de fondo dice «Access blocked» | La página no envía el `Referer` a OpenStreetMap | Ya corregido: el servidor solo envía `Referrer-Policy` en la API. No agregar una política restrictiva a la página |
| `/api/salud` dice `"almacen": "archivo"` en Render | Faltan las variables de Supabase o el código nuevo no está en GitHub | Revisar Environment y hacer `git push` antes de verificar |
| La web publicada no registra consultas (403 en la API) | El origen de la web no está en `ORIGENES_PERMITIDOS` | Agregar la dirección exacta de la web, sin barra final |
| La primera búsqueda tarda ~20 s | La API estaba dormida | Normal en el plan gratuito |
| `npm test` no encuentra pruebas | Node anterior a 21 | Usar el comando con los cinco archivos (sección 2.2) |
| «Acerca de los datos» dice que se usaron los archivos de respaldo | La API estaba dormida, la base pausada o vacía | Esperar unos segundos y recargar; si sigue, revisar `/api/salud` (`"datos": "supabase"`) y ejecutar `cargar_supabase.py --verificar` |
| La API responde 503 al guardar consultas después de actualizar | Falta la columna `fuente_datos` en la tabla `consulta` | Volver a ejecutar `backend/sql/esquema.sql` en Supabase (la agrega sin borrar datos) |

## 3. Servicios externos, límites y precios (tema F)

Datos consultados en las páginas oficiales el 9 de diciembre de 2026. Los precios están en dólares estadounidenses y pueden cambiar.

### Resumen

| Servicio | Para qué lo usamos | Plan | Costo actual |
|---|---|---|---|
| Render Static Site | Publicar la web (`web/frontend`) | Gratuito | 0 USD |
| Render Web Service | La API (`web/backend/api`) | Free | 0 USD |
| Supabase | Base de datos (consultas y datos del mapa: sectores, red peatonal y hurtos) | Free | 0 USD |
| Nominatim (OpenStreetMap) | Búsqueda por dirección | Servicio público gratuito, con política de uso | 0 USD |
| Teselas de OpenStreetMap | Mapa de fondo | Servicio público gratuito, con política de uso | 0 USD |
| GitHub | Repositorio y origen de los despliegues | Cuenta del equipo | Sin costo para el equipo |

**Costo total de operación hoy: 0 USD.** Si se quisiera quitar las limitaciones de los planes gratuitos, lo mínimo sería el servicio web de pago más barato de Render (7 USD/mes) y el plan Pro de Supabase (desde 25 USD/mes): unos **32 USD/mes**.

### Render

| Concepto | Plan gratuito | Fuente |
|---|---|---|
| Sitio estático | Gratuito («always free to deploy») | render.com/pricing, render.com/docs/static-sites |
| Servicio web Free | 0 USD/mes, 512 MB de RAM | render.com/pricing |
| Se duerme | Tras 15 minutos sin tráfico entrante | render.com/docs/free |
| Despertar | Render indica alrededor de un minuto; medido por el equipo: 17,5 s (2026-12-09) | render.com/docs/free; `web/docs/evidencias/latencia_render_2026-12-09_0912.md` |
| Horas de instancia | 750 horas gratuitas al mes por workspace; los servicios dormidos no consumen horas | render.com/docs/free |
| Ancho de banda (plan Hobby) | 5 GB incluidos al mes | render.com/pricing |
| Minutos de compilación (plan Hobby) | 500 al mes | render.com/pricing |
| Servicio web de pago más barato | 7 USD/mes, 512 MB de RAM, menos de 1 CPU; no se duerme | render.com/pricing |

Uso estimado frente al límite de ancho de banda: abrir la aplicación transfiere ~0,3 MB y un viaje largo (10–20 km) descarga ~3,2 MB de celdas comprimidas la primera vez (medido en Render). Con 5 GB al mes caben del orden de mil sesiones con viajes largos, o muchas más con viajes a pie cortos. Es una estimación, no una medición de uso real.

### Supabase

| Concepto | Free | Pro | Fuente |
|---|---|---|---|
| Precio | 0 USD/mes | Desde 25 USD/mes | supabase.com/pricing |
| Tamaño de la base | 500 MB por proyecto | 8 GB por proyecto, luego 0,125 USD por GB | supabase.com/pricing |
| Transferencia (egress) | 5 GB | 250 GB, luego 0,09 USD por GB | supabase.com/pricing |
| Proyectos | Hasta 2 activos | El primero incluido; adicionales desde 10 USD/mes | supabase.com/pricing |
| Pausa por inactividad | Se pausa tras 7 días sin actividad | No se pausa | supabase.com/pricing |

Uso estimado: las tablas del mapa ocupan unos 135 MB con índices, medido en un PostgreSQL local con una imitación de PostGIS que guarda la geometría como GeoJSON (en Supabase debería ser algo menos; `cargar_supabase.py` muestra el valor real al terminar). Cada fila de `consulta` ocupa unos cientos de bytes, así que el resto de los 500 MB alcanza para cientos de miles de consultas. La API lee la red una vez al arrancar y la guarda en memoria, así que la transferencia desde Supabase es de unos pocos MB por arranque. El límite que sí importa en la práctica es la **pausa tras 7 días sin actividad**: antes de una presentación hay que revisar que el proyecto esté activo (sección 2.5 de este documento).

### Nominatim (búsqueda de direcciones)

Servicio público de la Fundación OpenStreetMap. Condiciones de su política de uso (operations.osmfoundation.org/policies/nominatim) y cómo las cumple la API:

| Condición | Cómo se cumple |
|---|---|
| Máximo absoluto de 1 solicitud por segundo | Turno global en el servidor para toda la aplicación |
| Identificar la aplicación (User-Agent o Referer válido; no el de la biblioteca) | User-Agent `RutaSeguraBogota/1.0` con correo de contacto |
| Mostrar la atribución | Cada respuesta trae el texto de atribución para la pantalla |
| Guardar los resultados en caché | Caché en memoria de 15 minutos |
| Prohibido el autocompletado | La pantalla busca solo al confirmar |
| Poder cambiar de servicio si lo piden | Variable `NOMINATIM_URL` |
| No enviar datos personales | Solo se envía el texto buscado; la pantalla debe avisarlo |

No tiene costo ni acuerdo de nivel de servicio. Quien incumple la política puede ser bloqueado.

### Teselas de OpenStreetMap (mapa de fondo)

Política de uso (operations.osmfoundation.org/policies/tiles): los datos de OpenStreetMap son libres, pero los servidores de teselas se sostienen con donaciones y tienen capacidad limitada; no hay acuerdo de nivel de servicio. Exige atribución visible en el mapa, un `Referer` válido desde páginas web (sin una Referrer-Policy restrictiva) y respetar la caché. La aplicación muestra «© OpenStreetMap contributors» en el mapa y envía el `Referer` (se corrigió un error que lo bloqueaba, ver `REGISTRO_CAMBIOS_TEMA_D.md`).

### Fuentes

- Render. Pricing. https://render.com/pricing
- Render. Deploy for Free. https://render.com/docs/free
- Render. Static Sites. https://render.com/docs/static-sites
- Supabase. Pricing. https://supabase.com/pricing
- OpenStreetMap Foundation. Nominatim Usage Policy. https://operations.osmfoundation.org/policies/nominatim/
- OpenStreetMap Foundation. Tile Usage Policy. https://operations.osmfoundation.org/policies/tiles/

## 4. Cambios por fase y declaración de uso de IA (tema A)

El registro detallado (fecha, cambio y motivo de cada modificación) está en `REGISTRO_CAMBIOS_TEMA_D.md`. Esta sección lo resume por fases y deja los datos para la declaración de uso de IA.

### Cambios por fase

| Fecha | Fase | Qué se hizo |
|---|---|---|
| 2026-12-08 | 1. Servidor para Render | API en modo solo API, CORS, IP del cliente detrás del proxy, `GET /api/salud`, límite de 60/min en toda la API; la web despierta la API y no la espera |
| 2026-12-08 | Reorganización | `prototipo/` → `web/` con `frontend/` y `backend/` (`api/`, `etl/`, `sql/`); `app.js` y el servidor divididos en módulos de una sola responsabilidad; `.gitignore` en la raíz |
| 2026-12-08 | Corrección | El mapa de fondo quedaba bloqueado por OpenStreetMap en modo local (encabezado `Referrer-Policy` en la página) |
| 2026-12-09 | Un solo repositorio | Web y API se despliegan desde `Mapa-Criminalidad`, rama `main`; se deja de usar `prototipo_ruta_segura` |
| 2026-12-09 | 1. Despliegue | Render: sitio estático y servicio web; `POSICION_IP_CLIENTE=3` comprobado en producción; verificación 15 de 15 |
| 2026-12-09 | 2. Supabase | Tabla `consulta` con restricciones y seguridad por filas; el servidor inserta con la API REST |
| 2026-12-09 | 3. Búsqueda por dirección | `POST /api/direcciones` con Nominatim; ronda 1 con direcciones reales encontró resultados en otras localidades; corregido; ronda 2: 0 incorrectos |
| 2026-12-09 | 4. Pruebas y tiempos | Banco de rutas (RNF_01), carga local (encontró y corrigió la cola de conexiones de 5), tiempos en Render, arranque en frío |
| 2026-12-09 | 5. Documentación | Sección 1.4 del dossier, diagramas, contrato de la API y el documento para los demás temas |
| 2026-12-09 | 6. Tablas del Hito 2 en la base | `barrio`, `nodo_vial`, `segmento_vial`, `estadistica_hurto_barrio` y `fuente_corte` en Supabase con PostGIS; script de carga que verifica que la base devuelva lo mismo que los archivos; la API entrega los datos desde la base y la web los usa, con los archivos como respaldo |

### Para la declaración de uso de IA

| Aspecto | Detalle |
|---|---|
| Herramienta | Claude (Anthropic), en la aplicación de Claude con acceso a la carpeta del proyecto |
| Para qué se usó | Leer el código y los documentos del proyecto; proponer el plan por fases; escribir el código del servidor, la base de datos, la búsqueda por dirección, las pruebas y los scripts de medición; ejecutar las pruebas en local; revisar la documentación vigente de Render, Supabase y OpenStreetMap; redactar la documentación y los diagramas |
| Qué hizo el responsable | Aprobó el plan y cada fase antes de seguir; tomó las decisiones (dos servicios en Render, caché solo en memoria, un solo repositorio, rama `main`, reorganización en frontend y backend, no hacer la prueba simultánea con el equipo, llevar las tablas del Hito 2 a la base y que la web las use); creó las cuentas de Render y Supabase; puso las claves en las variables de entorno (nunca se compartieron en el chat); desplegó; hizo todos los commits y push; ejecutó contra producción las verificaciones y mediciones que el asistente no podía hacer (su entorno no se conectaba a Render ni a Nominatim) y revisó sus resultados |
| Correcciones a la IA | El encabezado `Referrer-Policy` que bloqueó el mapa (detectado por el responsable al probar); el orden de pasos que dejó el push después de la verificación de la fase 2; el criterio de la primera prueba de direcciones, que contaba como correcto cualquier resultado; una medición de arranque en frío no válida, repetida después |
| Verificación | 72 pruebas del backend y 42 del frontend; carga completa de las tablas del mapa en un PostgreSQL local con verificación (la de Supabase la ejecuta el responsable); prueba en navegador de la web contra esa base; verificación del despliegue; pruebas con direcciones reales y mediciones en producción. Las evidencias están en `evidencias/` |
