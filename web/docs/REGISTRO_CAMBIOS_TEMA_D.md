# Registro de cambios — Tema D (servidor y base de datos)

Entrega final de Ruta Segura Bogotá. Responsable: Juan Camilo López León.
Desarrollo asistido por IA (Claude Opus 5.5, en la app de Claude con acceso a la carpeta del proyecto).
Cada fase la revisó y aprobó el responsable antes de seguir; los commits y despliegues los hizo él.

## Decisiones previas (2026-12-08)

| Decisión | Motivo |
|---|---|
| Web como **sitio estático en Render** y API como **servicio web en Render** (dos servicios). GitHub Pages se desactiva al terminar. | El servicio web gratuito se duerme tras 15 min sin uso y tarda ~1 min en despertar; el sitio estático no se duerme. Así la web abre siempre y calcula rutas aunque la API esté dormida o caída. |
| El sitio estático se publica desde el repo `prototipo_ruta_segura`; la API desde `Mapa-Criminalidad` (rama `prototype`, carpeta `prototipo/`). | `prototipo_ruta_segura` solo tiene archivos públicos; publicar desde `Mapa-Criminalidad` expondría `scripts/`, `pruebas/` y datos crudos. |
| Base de datos: Supabase, solo la tabla `consulta`; el resto del diagrama ER del Hito 2 queda como arquitectura objetivo. | Es lo único que el sistema escribe. Las demás tablas hoy son archivos JSON estáticos. |
| Clave secreta de Supabase solo en el servidor, con seguridad por filas activada y sin políticas. | Nadie fuera del servidor puede leer ni escribir; es la opción más simple de explicar. |
| Búsqueda por dirección con Nominatim a través del servidor, con caché solo en memoria. | La política de Nominatim exige 1 solicitud/s para toda la aplicación y recomienda proxy y caché; la restricción del proyecto prohíbe guardar direcciones en disco o registros. |

## Fase 1 — Servidor listo para Render y web conectada (2026-12-08)

| Archivo | Cambio | Motivo |
|---|---|---|
| `scripts/servidor.py` | Modo `api` (variable `MODO=api`): solo responde `/api`, no sirve archivos. El modo local de `iniciar.py` no cambia. | En Render el servicio es solo API; la web va aparte. |
| `scripts/servidor.py` | Usa la variable `PORT` y escucha en `0.0.0.0` cuando existe. | Render asigna el puerto por esa variable. |
| `scripts/servidor.py` | `GET /api/salud`. | Para despertar el servicio al abrir la web y comprobar que vive. |
| `scripts/servidor.py` | CORS: solo los orígenes de `ORIGENES_PERMITIDOS` (por defecto localhost:8000). Responde la verificación previa (`OPTIONS`) y rechaza con 403 otros orígenes. Expone `Retry-After`. | La web y la API quedan en dominios distintos; solo nuestra web debe poder llamar a la API desde un navegador. |
| `scripts/servidor.py` | IP del cliente leída de `X-Forwarded-For` **contando desde la derecha** (`POSICION_IP_CLIENTE`); si algo no cuadra, se usa la IP de la conexión. | Detrás del proxy de Render la conexión viene del proxy. Render agrega valores a ese encabezado sin borrar lo que mande el cliente, así que el primer valor es falsificable. |
| `scripts/servidor.py` | `GET /api/diagnostico-ip` (solo con `DIAGNOSTICO_IP=1`): dice qué posición coincide con `CF-Connecting-IP` sin mostrar ninguna IP. | Render no documenta cuántos proxies agregan entradas; se comprueba en el despliegue en vez de suponerlo. |
| `scripts/servidor.py` | El límite de 60/min aplica a todo `/api` (antes solo al POST). | RNF_02. |
| `scripts/servidor.py` | Encabezados `X-Content-Type-Options`, `Referrer-Policy`, `Cache-Control: no-store` en la API y HSTS en modo api. Tiempo máximo de 15 s por conexión. | Endurecimiento básico; evita que conexiones lentas ocupen hilos. |
| `scripts/servidor.py` | El almacenamiento quedó separado en una clase (`AlmacenArchivo`); si falla, responde 503 sin detalles. `crear_servidor` da a cada servidor su propia configuración. | Preparar el cambio a Supabase (fase 2) y poder probar varios modos a la vez. |
| `scripts/servidor.py` | Se agregó `/pruebas` a las rutas prohibidas del modo local. | No servir el código de pruebas. |
| `js/registro.js` | `baseDeLaApi()`: si la página se sirve por https usa `api_publica` de `config.json`; por http usa el servidor local. | La web publicada debe llamar a la API de Render; la local, a su propio servidor (también desde un celular en la red). |
| `js/registro.js` | `despertar()` llama a `/api/salud` al abrir la página (espera hasta 90 s). Las consultas hechas mientras tanto esperan en memoria (máx. 20) y se envían cuando responde. Todas las llamadas tienen tiempo máximo. | Render tarda ~1 min en despertar; sin esto se perderían las primeras consultas o quedarían peticiones colgadas. El cálculo de rutas nunca espera al servidor. |
| `js/app.js` | Crea el registro con la dirección de la API y llama a `despertar()` sin esperar. | Conectar lo anterior. |
| `config.json` | Nuevo `api_publica`. | Dirección de la API publicada; se cambia aquí sin tocar código (RNF_09). |
| `pruebas/prueba_servidor.py` | De 5 a 15 pruebas: modo api, CORS, verificación previa, X-Forwarded-For falsificado, diagnóstico sin IP, casos raros de IP. | Verificar lo anterior. |
| `pruebas/registro.test.js` | 6 pruebas nuevas: dirección de la API, campos permitidos, consultas en espera, servidor caído, espera agotada, 429. | Verificar que el registro nunca bloquea y no envía datos prohibidos. |
| `prototipo_ruta_segura/` | Copiados `js/app.js`, `js/registro.js` y `config.json`. | Regla del proyecto: los cambios de la web quedan en los dos repositorios. |

Resultado: 15/15 pruebas de Python y 29/29 de Node pasan (2026-12-08).

## Reorganización en frontend y backend (2026-12-08)

Pedida por el responsable antes de seguir con la fase 2, para que el código sea más legible. Solo se movió y dividió código: el comportamiento no cambia. Las rutas de archivo de la fase 1 (arriba) son las de antes de esta reorganización.

| Cambio | Motivo |
|---|---|
| `prototipo/` se divide en `frontend/` (todo lo que se publica), `backend/api/` (servicio web), `backend/etl/` (scripts de datos), `pruebas/frontend` y `pruebas/backend`, y `docs/`. | Separar lo que corre en el navegador de lo que corre en el servidor. El sitio estático es exactamente `frontend/`, así no se puede publicar por error código del backend. |
| `config.json` pasa a `frontend/config.json`; el backend y el ETL lo leen desde ahí. | La web lo descarga y algunos parámetros (límite por minuto, franjas) los usan ambos lados: una sola fuente de verdad. |
| `datos/` se divide: lo que lee la web (`sectores.json`, `hurtos.json`, `red/`) va a `frontend/datos/`; lo interno del ETL (`equivalencias.csv`, `reporte_carga.json`, `crudos/`) queda en `datos/`. | Que lo público y lo interno no se mezclen. |
| `scripts/servidor.py` (368 líneas) se divide en el paquete `backend/api/`: `configuracion.py`, `seguridad.py`, `validacion.py`, `almacenamiento.py`, `manejador.py`, `servidor.py`, `__main__.py`. Se arranca con `python -m backend.api`. | Un módulo por responsabilidad: la seguridad se revisa en un solo archivo y el almacenamiento se cambia a Supabase sin tocar lo demás. |
| El servidor local sirve solo la carpeta `frontend/`; se quitó la lista de rutas prohibidas. | Antes servía toda la carpeta y había que prohibir rutas una por una; ahora nada del backend es alcanzable por diseño. |
| `AlmacenArchivo` recibe la ruta del archivo en vez de usar una variable global. | Las pruebas usan su propio archivo temporal sin modificar el módulo. |
| `js/app.js` (725 líneas) se divide en `app.js` (arranque, ~110 líneas), `estado.js`, `consulta.js` (flujo de una consulta) y 11 módulos de `interfaz/` (dom, formato, secciones, panel, mensajes, apariencia, leyenda, acerca, periodo, trayecto, resultado). | Cada módulo tiene una sola razón para cambiar; sin dependencias circulares. |
| `geo.js`, `riesgo.js`, `rutas.js` → `js/dominio/`; `datos.js` → `js/servicios/carga.js`; `registro.js` se divide en `servicios/api.js` (cliente HTTP) y `servicios/registro.js`. | El dominio (cálculos probados) queda separado de la comunicación y de la interfaz. |
| Rutas actualizadas en `iniciar.py`, los scripts del ETL, las pruebas, `package.json` (`npm test`), `README.md`, `docs/ACCESIBILIDAD.md` y `CLAUDE.md`. Nuevo `docs/API.md` con el contrato de la API. | Que todo siga funcionando y esté documentado. |
| `frontend/datos/hurtos.json` se restauró desde git tras una regeneración automática de `iniciar.py` que solo cambió la fecha de carga. | Los datos publicados no deben cambiar por una reorganización. |
| `prototipo_ruta_segura/` recibe el contenido de `frontend/` (cambia la carpeta `js/`). | Regla del proyecto: los cambios de la web quedan en los dos repositorios. |

Verificación: 16 pruebas de la API y 6 de datos (Python), 29 del frontend (Node); los 21 módulos del frontend enlazan sin errores; prueba de humo con `python iniciar.py`: página, módulos, datos y API responden 200, y los archivos del backend y del registro, 404. Falta abrirla en un navegador (no hay navegador en el entorno de desarrollo asistido).

## Cambio de nombre de la carpeta: `prototipo/` → `web/` (2026-12-08)

| Cambio | Motivo |
|---|---|
| La carpeta `prototipo/` del repo `Mapa-Criminalidad` pasa a llamarse `web/`. Se actualizaron las rutas en `CLAUDE.md`, `DESIGN.md`, `PRODUCT.md`, `web/README.md` y los comentarios del backend y de las pruebas. En Render, el Root Directory de la API pasa a ser `web`. | Pedido por el responsable. La palabra «prototipo» como concepto (textos de la interfaz, nombre del paquete) y el repo `prototipo_ruta_segura` no cambian. |
| `DESIGN.md` y `PRODUCT.md` apuntaban todavía a rutas anteriores a la reorganización (`css/estilos.css`, `config.json`, `datos/hurtos.json`, `ACCESIBILIDAD.md`); se corrigieron. | Que la documentación apunte a archivos que existen. |

En las secciones anteriores, `prototipo/` es el nombre que tenía la carpeta en ese momento.
