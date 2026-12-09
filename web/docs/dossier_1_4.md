# 1.4 Servidor y base de datos

Responsable: Juan Camilo López León (tema D). Desarrollo asistido por IA (Claude); registro de cambios en web/docs/REGISTRO_CAMBIOS_TEMA_D.md.

## 1.4.1 Arquitectura

Las rutas se calculan en el navegador. El servidor entrega los datos del mapa desde la base de datos, guarda un registro anónimo de cada consulta e intermedia la búsqueda de direcciones. Así el tiempo de cálculo no depende del número de usuarios y ningún origen ni destino sale del dispositivo (RNF_02).

![Figura 1. Arquitectura de componentes](diagramas/arquitectura.png)

*Figura 1. Arquitectura de componentes. En verde, lo desarrollado por el equipo; en gris, servicios externos; en azul, la base de datos.*

| Componente | Tecnología | Función |
|---|---|---|
| Web | JavaScript sin marcos y Leaflet; Render Static Site | Mapa de calor y cálculo de rutas (Dijkstra con costo longitud × (1 + α·riesgo)). Publica también los datos como respaldo |
| API | Python, solo biblioteca estándar; Render Web Service | Datos del mapa, registro de consultas y búsqueda de direcciones. Se duerme tras 15 min sin uso |
| Base de datos | Supabase (PostgreSQL + PostGIS) | Seis tablas: consulta y las cinco del mapa del Hito 2 |
| Direcciones y mapa | Nominatim y teselas de OpenStreetMap | Geocodificación y mapa de fondo |
| ETL | Scripts de Python | Procesa Catastro, OpenStreetMap y DIJIN; carga la base |

### Decisiones de diseño

| Decisión | Motivo |
|---|---|
| Web y API en dos servicios | La web abre al instante aunque la API esté dormida |
| Datos del mapa en la base, con los archivos como respaldo | La base es la fuente (modelo del Hito 2); si la API no responde en 4 s, la web usa los archivos y sigue calculando rutas |
| La API arma el mismo formato que los archivos | El cálculo de rutas no cambió; la carga verifica que base y archivos sean idénticos |
| Nominatim a través del servidor | Es la única forma de garantizar 1 solicitud por segundo para toda la aplicación y de que Nominatim no reciba la IP de las personas |

## 1.4.2 Despliegue y API

La web (https://ruta-segura-bogota.onrender.com) y la API (https://ruta-segura-bogota-api.onrender.com) se despliegan en Render desde la rama main de un solo repositorio. Las claves solo están en las variables de entorno de Render. Los pasos completos están en web/docs/ENTREGA_TEMA_D_EQUIPO.md.

Rutas de la API (contrato completo en web/docs/API.md):

| Ruta | Uso |
|---|---|
| GET /api/salud | La web la llama al abrir, para despertar la API |
| GET /api/datos/sectores, GET /api/datos/hurtos, GET /api/red/indice | Datos del mapa desde las tablas barrio, estadistica_hurto_barrio, nodo_vial y segmento_vial |
| POST /api/red/celdas | Calles de un trayecto, en una sola solicitud |
| POST /api/consultas | Registro anónimo tras cada cálculo, sin esperar respuesta (HU_02e) |
| POST /api/direcciones | Búsqueda por dirección (HU_05) |

### Seguridad y privacidad (RNF_02)

- **Datos mínimos.** Una consulta solo admite periodo, franja, nivel, distancias, riesgos, tiempo, resultado y origen de los datos: no cabe una coordenada ni una dirección. No se guarda la IP y la fecha se trunca al minuto.
- **Límite de abuso.** 60 solicitudes por minuto por IP. La IP real se lee en X-Forwarded-For contando desde la derecha, así que falsificar el encabezado no permite evadir el límite (comprobado en producción).
- **CORS.** Solo la web publicada y localhost pueden llamar a la API desde un navegador.
- **Cifrado y registros.** Todo el tráfico va por HTTPS con HSTS, y los registros del servidor no incluyen IP, cuerpo ni dirección buscada. Las celdas pedidas van en el cuerpo, no en la URL.

## 1.4.3 Modelo de datos

![Figura 2. Modelo entidad-relación](diagramas/entidad_relacion.png)

*Figura 2. Modelo entidad-relación. Borde verde: tablas implementadas en Supabase. Punteado: arquitectura objetivo.*

**Tablas del mapa.** fuente_corte, barrio, nodo_vial, segmento_vial y estadistica_hurto_barrio siguen el modelo del Hito 2, con geometrías de PostGIS: 1230 sectores, 190 667 nodos, 273 938 tramos y 84 917 conteos mensuales. Tres cambios: la estadística lleva el mes en la clave porque la aplicación filtra por periodo; no se guarda el índice de riesgo porque depende del periodo y la franja que elige la persona; y cada tramo guarda también el sector vecino cuando está sobre un límite (HU_02d). reporte_fuente_barrio sigue como arquitectura objetivo.

**Tabla consulta.** Una fila por cálculo, con restricciones CHECK iguales a la validación de la API y sin relaciones, porque es anónima.

**Seguridad.** Las seis tablas tienen la seguridad por filas activa y sin políticas, y los roles públicos no tienen permisos: la clave publicable no puede leer ni escribir. El servidor solo inserta consultas y solo lee e inserta en las tablas del mapa.

## 1.4.4 Búsqueda por dirección (HU_05)

La dirección viaja en el cuerpo de la solicitud, nunca en la URL. Se normaliza a la nomenclatura de Bogotá y se busca en Nominatim dentro de la ciudad; la API descarta lo que queda fuera del perímetro urbano y, si el texto trae placa, lo que no tiene esa placa en la misma vía. En la web, la búsqueda está en «Tu trayecto a pie»: se busca al pulsar «Buscar» o Enter, con varias opciones se muestra una lista para elegir, y al elegir se fija el origen o el destino como si se hubiera tocado el mapa. Si no hay resultados o el servicio falla, la web invita a marcar el punto en el mapa; «Acerca de los datos» explica que el texto se envía a Nominatim y no se guarda. Para cumplir la política de Nominatim: una solicitud por segundo para toda la aplicación, caché de 15 minutos en memoria, aplicación identificada, atribución a OpenStreetMap y sin autocompletar.

## 1.4.5 Pruebas y resultados

| Prueba | Resultado |
|---|---|
| Automáticas | 72 del backend y 42 del frontend; todas pasan |
| Carga de la base | 550 000 filas cargadas en Supabase en 119 s; sectores, hurtos, índice y las celdas revisadas salen de la base idénticos a los archivos |
| Despliegue en Render | 18 de 18 revisiones (CORS, web sin código del backend, consultas guardadas, datos del mapa desde Supabase); límite exacto en la solicitud 61 |
| 16 direcciones reales | 9 correctas, 7 sin resultado con mensaje claro, 0 incorrectas; de 0,3 a 0,7 s por búsqueda |
| Carga local, 20 usuarios | 0 errores en ~40 000 solicitudes y peor caso de 135 ms, tras ampliar la cola de conexiones de 5 a 128 |
| Producción | Arranque en frío de 17,5 s (la web no lo espera); registro de una consulta con mediana de 0,3 s y p95 de 0,5 s |

**RNF_01 (rutas en 5 s o menos en el 95 % de los casos).** El cálculo en el navegador tiene un p95 de 0,3 s en 400 viajes y el 100 % queda por debajo de 5 s. Medido en producción con una conexión de ~14 Mbps (viaje p95 de cada tramo, peor de tres intentos), leer la red desde la base da 0,7 s de punta a punta en 0,5–2 km, 1,1 s en 2–5 km, 2,2 s en 5–10 km y 3,9 s en 10–20 km; con los archivos estáticos, el tramo más largo da 3,5 s. Con conexiones más lentas, ese tramo necesita unos 6 Mbps para cumplir. Aún no hay datos de uso real; web/backend/sql/medicion.sql los calculará cuando existan, separados por origen de los datos. Evidencias en web/docs/evidencias/.

## 1.4.6 Limitaciones

- **Planes gratuitos.** La API se duerme tras 15 minutos sin uso y Supabase pausa el proyecto tras 7 días sin actividad. La primera visita después de dormir usa los archivos de respaldo. Los planes de pago cuestan 7 USD (Render) y 25 USD (Supabase) al mes.
- **Viajes largos con conexión lenta.** Para cumplir RNF_01 entre 10 y 20 km habría que descargar menos celdas de la red.
- **Placas en OpenStreetMap.** 4 de 12 placas probadas no existen allí; la aplicación lo indica y sugiere buscar por nombre o marcar en el mapa.

## Fuentes (consultadas el 9 de diciembre de 2026)

- Render: Deploy for Free y Pricing (render.com/docs/free, render.com/pricing).
- Supabase: API keys, Row Level Security, PostGIS y Pricing (supabase.com).
- OpenStreetMap Foundation: Nominatim y Tile Usage Policy (operations.osmfoundation.org).
