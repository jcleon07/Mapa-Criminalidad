# 1.4 Servidor y base de datos

Responsable: Juan Camilo López León (tema D). Desarrollo asistido por IA (Claude); el detalle de cada cambio y su motivo está en `web/docs/REGISTRO_CAMBIOS_TEMA_D.md`.

## 1.4.1 Arquitectura de la solución

Ruta Segura Bogotá calcula las rutas **en el navegador de cada persona**. El servidor no calcula rutas: entrega la página y los datos, guarda un registro anónimo de cada consulta y hace de intermediario para buscar direcciones. Esta decisión, tomada desde el prototipo del Hito 2, tiene dos consecuencias: el tiempo de respuesta no depende de cuántas personas usan la aplicación a la vez, y ningún origen ni destino sale del dispositivo (RNF_02, privacidad).

![Figura 1. Arquitectura de componentes](diagramas/arquitectura.png)

*Figura 1. Arquitectura de componentes. En verde, lo desarrollado por el equipo; en gris, servicios externos; en azul, la base de datos.*

| Componente | Tecnología | Qué hace |
|---|---|---|
| Web (frontend) | HTML, CSS y JavaScript sin marcos; Leaflet para el mapa | Muestra el mapa de calor, calcula las dos rutas (Dijkstra con costo `longitud × (1 + α·riesgo)`), registra cada consulta y busca direcciones a través de la API |
| Sitio estático | Render Static Site (gratuito, CDN) | Publica la carpeta `web/frontend`: página, código y datos JSON (sectores, hurtos y red peatonal). No se duerme |
| API (backend) | Python 3, solo biblioteca estándar; Render Web Service (gratuito) | `GET /api/salud`, `POST /api/consultas`, `POST /api/direcciones`. CORS, límite de 60 solicitudes por minuto por IP, validación. Se duerme tras 15 min sin uso |
| Base de datos | Supabase (PostgreSQL) | Única tabla real: `consulta`. Seguridad por filas activada; el servidor solo puede insertar |
| Buscador de direcciones | Nominatim (OpenStreetMap) | Convierte una dirección en coordenadas. La API respeta su política: 1 solicitud por segundo, caché, aplicación identificada |
| Mapa de fondo | Teselas de OpenStreetMap | Imagen del mapa, con atribución visible |
| Preparación de datos (ETL) | Python, scripts de `web/backend/etl` | Se ejecuta en un computador: descarga Catastro Distrital y OpenStreetMap, procesa la base DIJIN y genera los JSON que publica la web |

**Organización del código.** El repositorio `Mapa-Criminalidad` (rama `main`) tiene una carpeta `web/` dividida en `frontend/` (todo lo que se publica) y `backend/` (`api/`, `etl/` y `sql/`). El frontend y el backend solo se comunican por HTTP; dentro del frontend, `dominio/` calcula sin tocar la página, `interfaz/` solo muestra y `consulta.js` coordina el flujo; en el backend, cada módulo de la API tiene una responsabilidad (configuración, seguridad, validación, almacenamiento, perímetro, direcciones y rutas HTTP).

### Decisiones y alternativas consideradas

| Decisión | Alternativa descartada | Motivo |
|---|---|---|
| Web y API como **dos servicios** de Render (sitio estático + servicio web) | Un solo servicio que entregue la web y la API | El servicio web gratuito se duerme tras 15 minutos y tarda en despertar; con dos servicios la web abre siempre al instante y sigue calculando rutas aunque la API esté dormida o caída |
| Guardar en la base **solo las consultas** | Llevar todo el modelo del Hito 2 a PostgreSQL/PostGIS | Las demás entidades no cambian en uso: son el resultado del ETL y se publican como archivos estáticos, más rápidos y sin costo. Quedan como arquitectura objetivo (1.4.4) |
| API con la **biblioteca estándar de Python** | Un marco web (Flask, FastAPI) y el cliente de Supabase | Sin dependencias que instalar ni mantener; el despliegue es copiar el código. La API REST de Supabase se usa con `urllib` |
| Búsqueda de direcciones **a través del servidor** | Que el navegador consulte a Nominatim directamente | Solo un intermediario garantiza 1 solicitud por segundo para toda la aplicación, permite la caché que exige la política y evita que Nominatim reciba la IP de las personas |
| Un solo repositorio | Un repositorio aparte para la web publicada | Render publica solo `web/frontend`; el código del backend nunca queda expuesto y no hay que sincronizar dos repositorios |

## 1.4.2 Despliegue

![Figura 2. Despliegue](diagramas/despliegue.png)

*Figura 2. Despliegue desde un solo repositorio. Render vuelve a desplegar un servicio solo cuando cambian archivos dentro de su carpeta raíz.*

| Servicio | Configuración en Render |
|---|---|
| Web: `https://ruta-segura-bogota.onrender.com` | Static Site · rama `main` · Root Directory `web/frontend` · Publish Directory `.` |
| API: `https://ruta-segura-bogota-api.onrender.com` | Web Service (Free, Virginia) · rama `main` · Root Directory `web` · Build `echo sin dependencias` · Start `python -m backend.api` |

Variables de entorno de la API: `MODO=api`, `ORIGENES_PERMITIDOS` (la web publicada y localhost), `POSICION_IP_CLIENTE=3`, `SUPABASE_URL`, `SUPABASE_CLAVE_SECRETA` y `NOMINATIM_CONTACTO`. Las claves solo están en Render: nunca en el repositorio (el `.gitignore` excluye los archivos `.env`). La tabla se crea con `web/backend/sql/esquema.sql` en el editor SQL de Supabase. Los pasos completos están en `web/docs/ENTREGA_TEMA_D_EQUIPO.md` (sección 2).

## 1.4.3 Mapa de API

| Método y ruta | Cuándo la usa la web | Respuesta |
|---|---|---|
| `GET /` y archivos de `web/frontend` (sitio estático) | Al abrir: página, código, `config.json`, `datos/sectores.json`, `datos/hurtos.json`, `datos/red/indice.json` | 200 |
| `GET /datos/red/c_{fila}_{columna}.json` (sitio estático) | Al fijar un punto o calcular: solo las celdas de la red que cubren el trayecto; quedan en memoria | 200 |
| `GET /api/salud` | Al abrir la página, para despertar la API | 200 `{"ok": true, "almacen": "supabase"}` |
| `POST /api/consultas` | Después de cada cálculo, sin esperar respuesta (HU_02e) | 201; 400 datos no válidos; 403 origen no permitido; 413 más de 2 KB; 429 más de 60/min (`Retry-After: 60`); 503 no se pudo guardar |
| `POST /api/direcciones` | Cuando la persona busca una dirección (HU_05) | 200 con `resultados`, `mensaje` y `atribucion`; 400; 429; 503 si Nominatim no responde o hay demasiadas búsquedas |

El contrato completo, con ejemplos para la pantalla de búsqueda, está en `web/docs/API.md`.

![Figura 3. Registro anónimo de una consulta](diagramas/secuencia_consulta.png)

*Figura 3. Registro anónimo de una consulta. La persona ve sus rutas antes de que la API responda.*

### Seguridad y privacidad de la API (RNF_02)

- **Datos mínimos.** Una consulta solo puede traer periodo, franja, nivel, distancias, riesgos, tiempo de cálculo y resultado. Los textos solo admiten letras, números, `-` y `_`, así que no cabe una coordenada ni una dirección. No se guarda la IP; la fecha se trunca al minuto.
- **Límite de abuso.** 60 solicitudes por minuto por IP, contadas en memoria durante un minuto. Detrás del proxy de Render la conexión llega desde el proxy: la IP real se lee en `X-Forwarded-For` **contando desde la derecha** (la 3.ª entrada, comprobada en producción contra `CF-Connecting-IP`), porque la primera la puede escribir cualquiera. Una prueba con el encabezado falsificado confirmó que el límite no se puede evadir.
- **CORS.** Solo la web publicada y `localhost` pueden llamar a la API desde un navegador; otro origen recibe 403.
- **Cifrado.** Todo el tráfico es HTTPS; la API envía `Strict-Transport-Security`.
- **Registros.** La consola del servidor muestra solo el método, la ruta y el código: nunca IP, cuerpo ni dirección buscada.

## 1.4.4 Modelo de datos

![Figura 4. Modelo entidad-relación](diagramas/entidad_relacion.png)

*Figura 4. Modelo entidad-relación. `consulta` (borde verde) es la única tabla implementada, en Supabase. Las demás (borde punteado) son la arquitectura objetivo del Hito 2: hoy sus datos son archivos JSON generados por el ETL.*

**Tabla `consulta` (implementada).** Una fila por cada cálculo de rutas o error de consulta: `id`, `fecha` (al minuto), `periodo_desde`, `periodo_hasta`, `franja`, `nivel`, `distancia_corta_m`, `riesgo_corta`, `distancia_alternativa_m`, `riesgo_alternativa`, `tiempo_calculo_ms` y `resultado`. Cada columna tiene una restricción `CHECK` (por ejemplo, el periodo con la forma `AAAA-MM` y las distancias entre 0 y 10 000 000), las mismas reglas que valida la API. No tiene relaciones con las demás tablas porque es anónima: no identifica personas, lugares ni rutas.

**Seguridad de la base.** La seguridad por filas (RLS) está activada y sin políticas, y se revocaron todos los permisos de los roles públicos (`anon`, `authenticated`): con la clave publicable nadie puede leer ni escribir (comprobado en producción: error 42501, permisos insuficientes). La API usa la clave secreta, que se salta la RLS; por eso a ese rol (`service_role`) solo se le dejó `INSERT` (mínimo privilegio). La lectura se hace desde el panel de Supabase.

**Arquitectura objetivo.** `barrio`, `nodo_vial`, `segmento_vial`, `fuente_corte`, `reporte_fuente_barrio` y `estadistica_hurto_barrio` describen la red peatonal y las estadísticas de hurto en PostgreSQL con PostGIS, como se diseñó en el Hito 2 (sin tablas de usuario ni de rutas, por privacidad, Ley 1581 de 2012). Hoy esos datos cambian solo cuando se vuelve a ejecutar el ETL, así que se publican como archivos estáticos. Llevarlos a la base tendría sentido si se actualizaran con frecuencia o si se quisiera calcular rutas en el servidor.

## 1.4.5 Búsqueda por dirección (HU_05)

`POST /api/direcciones` recibe la dirección en el cuerpo (nunca en la URL), la normaliza a la nomenclatura completa de Bogotá («Cra 8 # 10-65» → «Carrera 8 10-65, Bogotá») y la busca en Nominatim limitada al recuadro de la ciudad. Solo devuelve resultados dentro del perímetro urbano (los mismos polígonos de sectores catastrales que usa la web) y, si el texto trae placa, solo resultados con esa placa en la misma vía.

![Figura 5. Búsqueda por dirección](diagramas/secuencia_direccion.png)

*Figura 5. Búsqueda por dirección: caché en memoria y turno global de una solicitud por segundo hacia Nominatim.*

Cumplimiento de la política de uso de Nominatim: como máximo 1 solicitud por segundo para toda la aplicación (turno global; si la espera superaría 6 s se responde «ocupado»), resultados en caché durante 15 minutos (solo en memoria, indexados por el hash SHA-256 del texto), aplicación identificada con un User-Agent que incluye un contacto, atribución a OpenStreetMap en cada respuesta, sin autocompletar (la pantalla busca solo al confirmar) y dirección del servicio configurable por si OpenStreetMap pide cambiarlo. Como la política pide no enviar datos personales, la pantalla debe avisar que el texto buscado se envía a Nominatim; la aplicación no lo guarda y Nominatim recibe la IP del servidor, no la de la persona.

## 1.4.6 Pruebas y resultados

**Pruebas automáticas.** 56 pruebas del backend (API, seguridad, Supabase con un servidor falso, búsqueda de direcciones con un Nominatim falso, scripts de datos) y 29 del frontend (riesgo, rutas y registro). Todas pasan.

**Verificación del despliegue** (`verificar_despliegue.py` contra Render): 15 de 15 revisiones (salud, CORS, verificación previa, otro origen rechazado, la API no sirve archivos, IP real con y sin encabezado falsificado, web publicada sin código del backend, y el error 429 exactamente en la solicitud 61). En la fase de base de datos: la API guarda en Supabase y la clave publicable no puede leer ni escribir. Además se comprobó en un navegador que la web publicada registra cada consulta (respuesta 201).

**Búsqueda con direcciones reales** (16 casos, lugares públicos): la primera ronda reveló que, cuando OpenStreetMap no tiene una placa, se mostraban tramos de la vía en otras localidades (por ejemplo, la Carrera 7 en Usme al buscar la Javeriana). Se corrigió y en la segunda ronda el resultado fue **9 correctos, 7 sin resultado con mensaje claro y 0 incorrectos**. De 12 direcciones con placa, 8 se ubicaron en el lugar exacto; las otras 4 no están en OpenStreetMap con esa placa y la aplicación lo dice y sugiere buscar por nombre o marcar en el mapa. Tiempo por búsqueda: 0,3 a 0,7 s.

**Carga del servidor** (local, 20 usuarios simultáneos sin pausa durante 60 s): reveló que el servidor de la biblioteca estándar dejaba en cola solo 5 conexiones pendientes, lo que causaba conexiones rechazadas y picos de ~3,3 s. Al subir la cola a 128: **0 errores en ~40 000 solicitudes**, unas 660 solicitudes por segundo y peor caso de 135 ms.

**Tiempos en producción** (Render, conexión de ~4–6 Mbps):

| Medición | Resultado |
|---|---|
| Arranque en frío de la API (tras horas sin uso) | 17,5 s la primera respuesta; la web no lo espera |
| `GET /api/salud` | mediana ~260–290 ms |
| `POST /api/consultas` (incluye la inserción en Supabase) | mediana ~390–450 ms, p95 ~0,9–1,2 s |
| `POST /api/direcciones` (en caché) | mediana ~275–305 ms |
| Arranque de la web (278 KB comprimidos) | 0,5–1,1 s |
| 20 descargas simultáneas del arranque | 0 errores |

**RNF_01: rutas en 5 s o menos en el 95 % de los casos con 20 usuarios.** Como el cálculo ocurre en cada dispositivo, 20 usuarios no compiten por él; lo compartido es la entrega de archivos, que el sitio estático atendió sin errores. Se midió por partes:

- **Cálculo** (banco de pruebas con el mismo código del navegador, 400 viajes al azar por toda la ciudad, en un portátil Intel Core i7-5500U de 2015): p95 de **0,3 s**, máximo 0,4 s, **100 % en 5 s o menos**, ningún viaje sin camino.
- **Descarga de las celdas de la red** (medida en Render): es lo que domina el tiempo total la primera vez que se consulta una zona.

| Distancia en línea recta | Total medido (viaje del p95) | % en 5 s o menos, estimado sobre 400 viajes (a ~4 / ~5,6 Mbps) |
|---|---|---|
| 0,5–2 km | 0,4–0,8 s | 100 % / 100 % |
| 2–5 km | 1,2–1,9 s | 100 % / 100 % |
| 5–10 km | 2,3–3,3 s | 100 % / 100 % |
| 10–20 km | 5,7–6,8 s | 56 % / 95 % |

**Conclusión:** RNF_01 se cumple en viajes de hasta 10 km incluso con una conexión lenta (~4 Mbps). En viajes de 10 a 20 km (2 a 4 horas a pie) depende de la conexión: con ~5,6 Mbps llega al límite y con ~4 Mbps no se cumple. El cálculo nunca es el cuello de botella. No hay todavía datos de uso real para medirlo en dispositivos de personas usuarias: la consulta `web/backend/sql/medicion.sql` calcula el percentil 95 de `tiempo_calculo_ms` en Supabase (que incluye la descarga) cuando los haya.

Las evidencias de cada prueba (tablas y datos) están en `web/docs/evidencias/`.

## 1.4.7 Limitaciones y trabajo futuro

- **Planes gratuitos.** La API se duerme tras 15 minutos sin uso (~17,5 s para despertar) y Supabase pausa los proyectos gratuitos tras 7 días sin actividad: antes de una presentación conviene abrir la web y verificar el despliegue. El plan de pago más barato de Render cuesta 7 USD al mes y el de Supabase, 25 USD al mes (`web/docs/ENTREGA_TEMA_D_EQUIPO.md`, sección 3).
- **Viajes largos con conexión lenta.** Para cumplir RNF_01 también en 10–20 km se puede reducir lo que se descarga (un corredor de celdas más angosto o un formato de celdas más compacto).
- **Cobertura de placas en OpenStreetMap.** 4 de 12 placas probadas no existen en OpenStreetMap; cualquiera puede agregarlas allí y la búsqueda mejora sin cambiar el código.
- **Sin datos de uso real** para RNF_01 en dispositivos de personas usuarias.

## Fuentes

- Render. *Deploy for Free* (límites del plan gratuito) y *Pricing*. https://render.com/docs/free · https://render.com/pricing
- Render. *Monorepo Support* (carpeta raíz y despliegues). https://render.com/docs/build-filters
- Supabase. *Understanding API keys* y *Row Level Security*. https://supabase.com/docs/guides/api/api-keys · https://supabase.com/docs/guides/database/postgres/row-level-security
- Supabase. *Pricing*. https://supabase.com/pricing
- OpenStreetMap Foundation. *Nominatim Usage Policy* y *Tile Usage Policy*. https://operations.osmfoundation.org/policies/nominatim/ · https://operations.osmfoundation.org/policies/tiles/
- Consultadas el 9 de diciembre de 2026.
