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
- **Servicio dormido**: en el plan gratuito de Render el servicio se apaga tras 15 min sin uso. Render indica
  que despertar tarda cerca de un minuto; medido el 2026-12-09: 17,5 s. La web llama a `/api/salud` al abrir para despertarlo.

## `GET /api/salud`

Comprueba que el servicio está vivo.

```
200  {"ok": true, "servicio": "ruta-segura-api", "almacen": "supabase", "datos": "supabase"}
```

`almacen` dice dónde se guardan las consultas: `supabase` cuando están `SUPABASE_URL` y `SUPABASE_CLAVE_SECRETA` (Render), `archivo` si no (modo local, `registros/consultas.jsonl`). `datos` dice de dónde salen los datos del mapa: `supabase` (tablas del Hito 2) o `archivos` (`frontend/datos/`, modo local o `DATOS_MAPA=archivos`).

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
| `fuente_datos` | `"supabase"` o `"archivos"` | de dónde cargó la web los datos del mapa en esa sesión (para medir RNF_01 según el origen) |

Los textos solo admiten letras, números, `-` y `_`: no cabe una coordenada ni una dirección. `periodo_desde` y `periodo_hasta` deben tener la forma `AAAA-MM`; los números decimales se redondean a entero. Son las mismas reglas que las restricciones de la tabla `consulta` (`backend/sql/esquema.sql`).

El servidor agrega `fecha` (UTC, truncada al minuto) e inserta la fila en Supabase con su API REST (`POST /rest/v1/consulta`, clave secreta en el encabezado `apikey`).

| Código | Cuándo |
|---|---|
| `201 {"ok": true}` | se guardó |
| `400` | campo no permitido, tipo equivocado, fuera de rango o JSON inválido |
| `403` | origen no permitido |
| `413` | cuerpo vacío o de más de 2 KB |
| `429` | más de 60 solicitudes por minuto (con `Retry-After: 60`) |
| `503` | no se pudo guardar: Supabase respondió con error o no respondió en 5 s (en la consola queda solo el motivo, nunca los datos) |

## `POST /api/direcciones` (HU_05, búsqueda por dirección)

Busca una dirección de Bogotá y devuelve las opciones que caen dentro del perímetro urbano. El servidor
consulta a **Nominatim**, el buscador de OpenStreetMap, y cumple su política de uso
(https://operations.osmfoundation.org/policies/nominatim/): una solicitud por segundo para toda la
aplicación, caché, aplicación identificada y atribución visible.

**La dirección va en el cuerpo, nunca en la URL** (`GET /api/direcciones?...` responde 404).

```
POST /api/direcciones
Content-Type: application/json

{"direccion": "Cra 8 # 10-65"}
```

- `direccion`: texto de 1 a 150 caracteres; letras (con tildes), números, espacios y `# . , - / ° º`. Ningún otro campo.
- El servidor normaliza la nomenclatura antes de buscar: `Cra 8 # 10-65` → `Carrera 8 10-65, Bogotá`
  (también `Cl`, `Kr`, `AK`, `AC`, `Dg`, `Tv`, `Av`, `No.`, `N°`...).

### Respuesta 200: con resultados

```json
{
  "consulta": "Carrera 8 10-65, Bogotá",
  "resultados": [
    {"nombre": "Carrera 8 # 10-65", "detalle": "Centro Administrativo · Candelaria",
     "lat": 4.5977, "lon": -74.0763, "tipo": "direccion"}
  ],
  "mensaje": null,
  "atribucion": "Búsqueda: Nominatim. Datos © OpenStreetMap contributors, licencia ODbL."
}
```

| Campo | Qué es |
|---|---|
| `resultados` | 0 a 5 opciones, todas dentro del perímetro urbano, sin repetidos (mismo nombre a menos de 250 m), en el orden de relevancia de Nominatim. **Si el texto trae placa** (`# 10-65`), solo se aceptan resultados con placa en esa misma vía: nunca un tramo de la vía en otra parte de la ciudad |
| `nombre` | vía y placa (`Carrera 8 # 10-65`) o nombre del lugar (`Plaza de Bolívar`) |
| `detalle` | barrio catastral y localidad, para distinguir opciones parecidas |
| `lat`, `lon` | coordenadas (6 decimales) para fijar el punto en el mapa |
| `tipo` | `direccion` (se encontró la placa), `cruce` (la placa no está en OpenStreetMap y se ubicó en la esquina de su cuadra; ver abajo), `via` o `lugar` (solo cuando se buscó por nombre, sin placa) |
| `mensaje` | `null`, o un texto para mostrar tal cual (ver abajo) |
| `atribucion` | texto que la pantalla **debe mostrar** junto a los resultados |

### Respuesta 200: no encontrada o fuera de Bogotá

```json
{"consulta": "Carrera 7 40-62, Bogotá", "resultados": [],
 "mensaje": "No encontramos esa dirección exacta en Bogotá. Revisa la nomenclatura (por ejemplo, Calle 45 # 13-20), busca el lugar por su nombre o marca el punto en el mapa.",
 "atribucion": "..."}
```

| Caso | `mensaje` |
|---|---|
| texto con placa, OpenStreetMap no tiene esa placa y tampoco se encontró el cruce de las dos vías | «No encontramos esa dirección exacta en Bogotá. Revisa la nomenclatura (por ejemplo, Calle 45 # 13-20), busca el lugar por su nombre o marca el punto en el mapa.» |
| nombre de lugar no encontrado | «No encontramos ese lugar en Bogotá. Prueba con la dirección o marca el punto en el mapa.» |
| encontrado, pero fuera del perímetro urbano | «Esa dirección está fuera del perímetro urbano de Bogotá. Elige un punto dentro de la ciudad.» |

OpenStreetMap no tiene todas las placas de Bogotá (en muchos barrios no tiene ninguna), pero sí casi todas las
calles. Por eso, si Nominatim no devuelve la placa, el servidor busca el **cruce** de la vía con la vía de la
placa en la base: «Calle 39G Sur # 68G-64» se ubica en el cruce de la Calle 39G Sur con la Carrera 68G
(función `public.buscar_cruce`, sobre los nombres de `segmento_vial`). El punto queda en la esquina de la cuadra,
a lo sumo a una cuadra de la puerta; el resultado sale con `tipo` `cruce` y nombre «Calle 39G Sur con Carrera 68G».
Para una calle se prueban Carrera, Avenida Carrera y Transversal; para una carrera, Calle, Avenida Calle y Diagonal;
«Sur» o «Este» al final de la placa van con la vía del cruce («Carrera 72 # 40-20 Sur» -> Calle 40 Sur). Si
Nominatim no responde pero el cruce se encuentra, la búsqueda responde igual. Los lugares conocidos se
encuentran también por su nombre.

### Errores

| Código | Cuándo | Qué hacer en la pantalla |
|---|---|---|
| `400` | dirección vacía, muy larga, con caracteres no válidos u otros campos | mostrar `error` junto al campo |
| `403` | origen no permitido (CORS) | — (no ocurre desde la web publicada) |
| `429` | más de 60 solicitudes por minuto desde la misma IP | esperar `Retry-After` segundos |
| `503` + `Retry-After: 3` | muchas búsquedas a la vez: esperar el turno superaría 6 s | mostrar `error`; permitir reintentar |
| `503` | Nominatim no responde o rechazó la búsqueda | mostrar `error` y ofrecer marcar el punto en el mapa |

### Reglas para la pantalla (tema C)

Implementadas en `frontend/js/servicios/direcciones.js` (llamada y errores) y `frontend/js/interfaz/busqueda.js` (formulario en «Tu trayecto a pie»); pruebas en `pruebas/frontend/direcciones.test.js`.

1. **Sin autocompletar**: buscar solo cuando la persona confirma (botón «Buscar» o Enter). La política de
   Nominatim prohíbe la búsqueda mientras se escribe.
2. Mientras busca, desactivar el botón y mostrar «Buscando…». Puede tardar: menos de 1 s normalmente y ~20 s
   si la API estaba dormida (medido; Render indica hasta ~1 min). Usar un tiempo máximo de espera de 90 s.
3. Si hay **varias opciones**, mostrarlas en una lista (`nombre` + `detalle`) para que la persona elija; con
   una sola, se puede fijar directamente. Al elegir, fijar el punto con `lat` y `lon` como si se hubiera
   tocado el mapa (HU_04: luego se ajusta a la calle más cercana).
4. Si `tipo` es `via` (búsqueda por nombre de una vía), avisar que la vía es larga y que conviene ajustar el punto en el mapa. Si es `cruce`, avisar que el punto es la esquina de la cuadra.
5. Si no hay resultados o hay error, mostrar el texto y **ofrecer marcar el punto en el mapa** (HU_05).
6. Mostrar siempre `atribucion` cerca de los resultados.
7. **Privacidad**: avisar, por ejemplo en «Acerca de los datos», que el texto buscado se envía a Nominatim
   (OpenStreetMap) para ubicarlo, y que la aplicación no lo guarda. Nominatim recibe la IP del servidor,
   no la de la persona.

### Ejemplo en JavaScript

```js
import { baseDeLaApi, pedirConEspera } from './servicios/api.js';

const respuesta = await pedirConEspera(`${baseDeLaApi(estado.config)}direcciones`, {
  method: 'POST',
  headers: { 'Content-Type': 'application/json' },
  body: JSON.stringify({ direccion: texto }),
}, 90000);
const cuerpo = await respuesta.json();
if (!respuesta.ok) mostrarError(cuerpo.error);
else if (cuerpo.resultados.length === 0) mostrarError(cuerpo.mensaje);   // + ofrecer marcar en el mapa
else mostrarOpciones(cuerpo.resultados, cuerpo.mensaje, cuerpo.atribucion);
```

## Datos del mapa (tablas `barrio`, `nodo_vial`, `segmento_vial`, `estadistica_hurto_barrio`, `fuente_corte`)

La web carga los sectores, los hurtos y la red peatonal desde la base de datos a través de estas rutas. Cada
respuesta tiene **exactamente el mismo formato** que el archivo equivalente de `frontend/datos/`, así que el
cálculo de rutas del navegador no cambió. La API las arma con funciones SQL (`backend/sql/esquema_mapa.sql`) y
las guarda en memoria: al arrancar lee toda la red en segundo plano (unos segundos) y la renueva cada 6 horas.

| Ruta | Equivale a | Tabla de origen |
|---|---|---|
| `GET /api/datos/sectores` | `datos/sectores.json` | `barrio` + `fuente_corte` (catastro) |
| `GET /api/datos/hurtos` | `datos/hurtos.json` | `estadistica_hurto_barrio` + `fuente_corte` (dijin) |
| `GET /api/red/indice` | `datos/red/indice.json` | `nodo_vial`, `segmento_vial` + `fuente_corte` (osm) |
| `POST /api/red/celdas` | `datos/red/c_{fila}_{columna}.json`, varias a la vez | `nodo_vial`, `segmento_vial` |

- Encabezado `X-Origen-Datos: supabase` (o `archivos`), expuesto por CORS: la web lo usa para saber de dónde salieron.
- Comprimidas con gzip si el navegador lo acepta. Las tres `GET` llevan `Cache-Control: private, max-age=3600`.
- `POST /api/red/celdas` recibe `{"claves": ["221_-3704", "222_-3703"]}` (hasta 250 claves, cuerpo de hasta 8 KB)
  y devuelve `{"221_-3704": {...}, "222_-3703": {...}}` con las que existen. Las claves van en el cuerpo y no en la
  URL porque dicen por qué zona va la ruta; tampoco se escriben en la consola. Una consulta pide todas sus celdas
  en una sola solicitud, para no gastar el límite de 60 por minuto.

| Código | Cuándo |
|---|---|
| `200` | datos entregados |
| `400` | claves que no tienen la forma `fila_columna` o más de 250 |
| `413` | cuerpo vacío o de más de 8 KB |
| `503` | la base no respondió o está vacía (falta ejecutar `cargar_supabase.py`); la web usa entonces los archivos |

**Respaldo en la web** (`frontend/js/servicios/carga.js`): si estas rutas no responden en 4 s al abrir (por
ejemplo, la API está dormida) o en 5 s al pedir celdas, la web usa los archivos del sitio estático por el resto
de la sesión. Así sigue calculando rutas con el servidor dormido o caído. `datos_desde_api: false` en
`config.json` hace que use siempre los archivos.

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
| `SUPABASE_URL` | `https://<proyecto>.supabase.co` | proyecto de Supabase (debe ser https) |
| `SUPABASE_CLAVE_SECRETA` | `sb_secret_...` (solo en Render) | clave secreta para insertar las consultas y leer los datos del mapa; nunca en el repositorio ni en el chat |
| `DATOS_MAPA` | no definida (`supabase`) | `archivos` hace que la API entregue los datos del mapa desde `frontend/datos/` en vez de la base |
| `NOMINATIM_CONTACTO` | `jualopezle@unal.edu.co` | contacto en el User-Agent que identifica la aplicación ante Nominatim |
| `NOMINATIM_URL` | no definida (usa `https://nominatim.openstreetmap.org`) | permite cambiar de servicio si OpenStreetMap lo pide |
