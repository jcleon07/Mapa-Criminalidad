# Tema D · Servidor y base de datos: información para el equipo

Responsable: Juan Camilo López León. Un solo documento con lo que los demás temas necesitan del servidor y la base de datos. El texto para el dossier está en `dossier_1_4.md`; el contrato completo de la API, en `API.md`; el registro detallado de cambios, en `REGISTRO_CAMBIOS_TEMA_D.md`.

| Sección | Para |
|---|---|
| 1. Endpoints y tablas | Tema B |
| 2. Instalación y despliegue | Tema E |
| 3. Servicios externos, límites y precios | Tema F |
| 4. Cambios por fase y declaración de uso de IA | Tema A |

El tema C (pantalla de búsqueda por dirección) usa el contrato de `POST /api/direcciones` en `API.md`.

## 1. Endpoints y tablas (tema B)

Puntos de contacto entre la web y el backend, y del modelo de datos. El contrato completo, con ejemplos de cada respuesta, está en `API.md`; el esquema exacto de la base, en `../backend/sql/esquema.sql`. Diagramas en `diagramas/` (Mermaid editable, SVG y PNG).

### Endpoints

Base de la API publicada: `https://ruta-segura-bogota-api.onrender.com`. La web publicada: `https://ruta-segura-bogota.onrender.com`.

| Método y ruta | Servido por | Para qué | Cuerpo | Respuestas |
|---|---|---|---|---|
| `GET /` y archivos estáticos | Sitio estático | Página, código, `config.json`, `datos/sectores.json`, `datos/hurtos.json`, `datos/red/indice.json` | — | 200 |
| `GET /datos/red/c_{fila}_{columna}.json` | Sitio estático | Celdas de la red peatonal del trayecto (se piden solo las necesarias) | — | 200 |
| `GET /api/salud` | API | Saber si la API está viva; la web lo llama al abrir para despertarla | — | 200 `{"ok": true, "servicio": "ruta-segura-api", "almacen": "supabase"}` |
| `POST /api/consultas` | API | Registro anónimo de cada consulta (HU_02e) | JSON con los campos de la tabla `consulta` (sin `id` ni `fecha`), máx. 2 KB | 201 · 400 · 403 · 413 · 429 · 503 |
| `POST /api/direcciones` | API | Búsqueda por dirección (HU_05) | `{"direccion": "Cra 8 # 10-65"}` | 200 `{consulta, resultados, mensaje, atribucion}` · 400 · 403 · 429 · 503 |
| `OPTIONS /api/*` | API | Verificación previa de CORS | — | 204 (origen permitido) · 403 |

Reglas comunes a `/api`: límite de 60 solicitudes por minuto por IP (`429` con `Retry-After: 60`), CORS solo para la web publicada y `localhost`, errores como `{"error": "mensaje"}`, y nunca se guardan ni se escriben en los registros la IP, coordenadas ni direcciones.

### Tabla implementada: `consulta` (Supabase, PostgreSQL)

| Columna | Tipo | Restricción | Significado |
|---|---|---|---|
| `id` | bigint, identidad | PK | Número de la fila |
| `fecha` | timestamptz | NOT NULL, por defecto la hora truncada al minuto | Cuándo se hizo la consulta (UTC) |
| `periodo_desde` | text | `AAAA-MM` | Primer mes del periodo elegido |
| `periodo_hasta` | text | `AAAA-MM` | Último mes del periodo elegido |
| `franja` | text | letras, números, `-`, `_`; máx. 20 | `dia` o `noche` |
| `nivel` | text | igual; máx. 20 | Nivel de aversión al riesgo de la ruta alternativa |
| `distancia_corta_m` | integer | 0 a 10 000 000 | Metros de la ruta más corta |
| `riesgo_corta` | integer | 0 a 10 000 000 | Exposición R(P) de la ruta más corta |
| `distancia_alternativa_m` | integer | 0 a 10 000 000 | Metros de la ruta de menor exposición |
| `riesgo_alternativa` | integer | 0 a 10 000 000 | Exposición R(P) de la ruta de menor exposición |
| `tiempo_calculo_ms` | integer | 0 a 10 000 000 | Tiempo de cálculo en el navegador, incluida la descarga de celdas (RNF_01) |
| `resultado` | text | NOT NULL; máx. 40 | `ok`, `sin_alternativa`, `alternativa_excede_tope` o `error_*` |

Índice por `fecha`. Seguridad por filas activada y sin políticas; los roles públicos (`anon`, `authenticated`) no tienen permisos; el servidor (`service_role`) solo puede insertar. No tiene claves foráneas: es anónima y no identifica personas, lugares ni rutas.

### Arquitectura objetivo (Hito 2, no implementada en la base)

Hoy estos datos se generan con el ETL y se publican como archivos JSON en `web/frontend/datos/`.

| Entidad | Clave | Relaciones | Equivale hoy a |
|---|---|---|---|
| `barrio` | `id_barrio` | contiene `segmento_vial`; tiene `estadistica_hurto_barrio`; aparece en `reporte_fuente_barrio` | `datos/sectores.json` |
| `nodo_vial` | `id_nodo` | origen y destino de `segmento_vial` | nodos de `datos/red/c_*.json` |
| `segmento_vial` | `id_segmento` | FK a `barrio` y a dos `nodo_vial` | tramos de `datos/red/c_*.json` |
| `fuente_corte` | `id_fuente` | reporta en `reporte_fuente_barrio` | encabezado de `datos/hurtos.json` |
| `reporte_fuente_barrio` | (`id_fuente`, `id_barrio`) | FK a `fuente_corte` y `barrio` | `web/datos/reporte_carga.json` |
| `estadistica_hurto_barrio` | (`id_barrio`, `franja_horaria`) | FK a `barrio` | totales de `datos/hurtos.json` |

Diagrama completo: `diagramas/entidad_relacion.png` (fuente: `diagramas/entidad_relacion.mmd`).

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
python -m unittest discover -s pruebas/backend -p "prueba_*.py"   # backend: 56 pruebas
npm test                                                          # frontend: 29 pruebas (Node 21+)
```

Con Node 20 o anterior: `node --test pruebas/frontend/registro.test.js pruebas/frontend/riesgo.test.js pruebas/frontend/rutas.test.js`.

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
| Base de datos | Supabase, gratuito, región East US (North Virginia) | tabla `consulta` |

Los dos servicios de Render salen del mismo repositorio y rama. Render solo vuelve a desplegar un servicio cuando un `git push` cambia archivos dentro de su carpeta raíz.

### 2.4 Crear el despliegue desde cero

#### 2.4.1 Supabase

1. supabase.com → registrarse con GitHub → organización con plan Free → New project (nombre `ruta-segura-bogota`, región East US (North Virginia), contraseña de la base en un gestor de contraseñas).
2. SQL Editor → New query → pegar `web/backend/sql/esquema.sql` → Run. Debe mostrar `rls_activada = true` y permisos `service_role:INSERT`.
3. Project Settings → Data API: copiar la Project URL. Project Settings → API Keys: crear o revelar una clave secreta (`sb_secret_...`). Guardarla en un gestor de contraseñas; nunca en el repositorio ni en un chat.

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

En los Logs, al arrancar, no debe aparecer «AVISO: sin SUPABASE_URL…».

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
2. **La API se duerme tras 15 minutos sin uso** y tarda ~17,5 s en despertar (medido). Abrir la web unos minutos antes: al cargar, despierta la API.
3. Ejecutar `python pruebas/despliegue/verificar_despliegue.py` y revisar que todo salga correcto.

### 2.6 Problemas conocidos y su solución

| Síntoma | Causa | Solución |
|---|---|---|
| El mapa de fondo dice «Access blocked» | La página no envía el `Referer` a OpenStreetMap | Ya corregido: el servidor solo envía `Referrer-Policy` en la API. No agregar una política restrictiva a la página |
| `/api/salud` dice `"almacen": "archivo"` en Render | Faltan las variables de Supabase o el código nuevo no está en GitHub | Revisar Environment y hacer `git push` antes de verificar |
| La web publicada no registra consultas (403 en la API) | El origen de la web no está en `ORIGENES_PERMITIDOS` | Agregar la dirección exacta de la web, sin barra final |
| La primera búsqueda tarda ~20 s | La API estaba dormida | Normal en el plan gratuito |
| `npm test` no encuentra pruebas | Node anterior a 21 | Usar el comando con los tres archivos (sección 2.2) |

## 3. Servicios externos, límites y precios (tema F)

Datos consultados en las páginas oficiales el 9 de diciembre de 2026. Los precios están en dólares estadounidenses y pueden cambiar.

### Resumen

| Servicio | Para qué lo usamos | Plan | Costo actual |
|---|---|---|---|
| Render Static Site | Publicar la web (`web/frontend`) | Gratuito | 0 USD |
| Render Web Service | La API (`web/backend/api`) | Free | 0 USD |
| Supabase | Base de datos (tabla `consulta`) | Free | 0 USD |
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

Uso estimado: cada fila de `consulta`, con su índice, ocupa unos cientos de bytes, así que 500 MB alcanzan para más de un millón de consultas. El límite que sí importa en la práctica es la **pausa tras 7 días sin actividad**: antes de una presentación hay que revisar que el proyecto esté activo (sección 2.5 de este documento).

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

### Para la declaración de uso de IA

| Aspecto | Detalle |
|---|---|
| Herramienta | Claude (Anthropic), en la aplicación de Claude con acceso a la carpeta del proyecto |
| Para qué se usó | Leer el código y los documentos del proyecto; proponer el plan por fases; escribir el código del servidor, la base de datos, la búsqueda por dirección, las pruebas y los scripts de medición; ejecutar las pruebas en local; revisar la documentación vigente de Render, Supabase y OpenStreetMap; redactar la documentación y los diagramas |
| Qué hizo el responsable | Aprobó el plan y cada fase antes de seguir; tomó las decisiones (dos servicios en Render, caché solo en memoria, un solo repositorio, rama `main`, reorganización en frontend y backend, no hacer la prueba simultánea con el equipo); creó las cuentas de Render y Supabase; puso las claves en las variables de entorno (nunca se compartieron en el chat); desplegó; hizo todos los commits y push; ejecutó contra producción las verificaciones y mediciones que el asistente no podía hacer (su entorno no se conectaba a Render ni a Nominatim) y revisó sus resultados |
| Correcciones a la IA | El encabezado `Referrer-Policy` que bloqueó el mapa (detectado por el responsable al probar); el orden de pasos que dejó el push después de la verificación de la fase 2; el criterio de la primera prueba de direcciones, que contaba como correcto cualquier resultado; una medición de arranque en frío no válida, repetida después |
| Verificación | 56 pruebas del backend y 29 del frontend; verificación del despliegue; pruebas con direcciones reales y mediciones en producción. Las evidencias están en `evidencias/` |
