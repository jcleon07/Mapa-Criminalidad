# Ruta Segura Bogotá: prototipo (Hito 2)

Aplicación web que muestra un mapa de calor del riesgo relativo de hurto a personas en Bogotá y compara, para un trayecto a pie, la **ruta más corta** con una **ruta de menor exposición al riesgo**. Implementa el MVP del product backlog del Hito 1: todas las historias de usuario y los requerimientos no funcionales con prioridad MUST.

## Cómo ejecutarlo

Requisitos: Python 3.8 o superior e internet la primera vez. No hay que instalar paquetes.

```
cd web
python iniciar.py
```

`iniciar.py` hace lo que falte y abre la aplicación en `http://localhost:8000`:

1. **Descarga** sectores catastrales y localidades (Catastro Distrital), Leaflet, las fuentes y las calles de OpenStreetMap. La primera vez baja la zona piloto (Teusaquillo y alrededores, unos minutos).
2. **Construye** los sectores y la red peatonal que lee la aplicación.
3. **Carga** la base DIJIN de hurto a personas (`580 VARIOS DELITOS BOGOT.xlsb`, que busca en esta carpeta y en las dos superiores) y la empareja con los sectores.
4. **Sirve** la aplicación.

| Comando | Para qué |
|---|---|
| `python iniciar.py --zona todo` | Descarga las calles de toda Bogotá urbana (tarda más; se puede interrumpir con Ctrl+C y reanudar). |
| `python iniciar.py --actualizar` | Vuelve a construir los datos, por ejemplo tras cambiar `config.json` o `datos/equivalencias.csv`. |
| `python iniciar.py --publico` | Permite abrirla desde un celular en la misma red wifi (`http://IP-del-computador:8000`), útil para las pruebas con usuarios. |
| `python iniciar.py --puerto 8080` | Usa otro puerto. |

Mientras la red de calles no cubra toda la ciudad, el mapa marca con línea punteada la zona donde se pueden pedir rutas. El mapa de calor siempre cubre toda la ciudad.

## Cobertura del backlog (MUST)

| ID | Qué pide | Dónde está |
|---|---|---|
| HU_01 | Mapa de Bogotá con datos de OpenStreetMap, zoom hasta nivel de calle, mouse y gestos | `frontend/js/interfaz/mapa.js` (Leaflet + teselas de OSM) |
| HU_02a | Carga y normalización de la base (fecha, hora, barrio, cantidad, fuente; sufijo E-n; adaptadores) | `backend/etl/cargar_hurtos.py`, `backend/etl/xlsb.py` |
| HU_02b | Emparejamiento con sectores, porcentaje, lista de no emparejados, meta del 70 % | `backend/etl/cargar_hurtos.py`, `datos/equivalencias.csv`, `datos/reporte_carga.json` |
| HU_02c | R por sector, periodo y franja; totales precalculados | `frontend/datos/hurtos.json`, `frontend/js/dominio/riesgo.js` |
| HU_02d | R de cada tramo: sector del punto medio, el mayor en un límite, R = 1 sin sector | `backend/etl/construir_datos.py`, `frontend/js/dominio/riesgo.js` |
| HU_02e | Registro anónimo de consultas, sin coordenadas ni IP | `frontend/js/servicios/registro.js`, `backend/api/` (`validacion.py`, `almacenamiento.py`) |
| HU_03 | Halo rojo por sector, intensidad según R, capa activable, leyenda con fuente, periodo y franja | `frontend/js/interfaz/mapa.js`, `frontend/js/interfaz/leyenda.js` |
| HU_04 | Origen y destino con un clic, ajuste al tramo más cercano (máximo 100 m) | `frontend/js/consulta.js`, `frontend/js/interfaz/trayecto.js`, `frontend/js/dominio/rutas.js` |
| HU_06 | Ruta más corta (α = 0) y alternativa (α por defecto), colores y leyenda | `frontend/js/dominio/rutas.js`, `frontend/js/interfaz/mapa.js` |
| HU_07 | Distancia, tiempo y R(P); riesgo evitado y distancia extra; mensaje si R(P) = 0 | `frontend/js/interfaz/resultado.js`, `frontend/js/dominio/rutas.js` |
| HU_08 | Aviso si la alternativa supera TOPE_DIST o coincide con la más corta | `frontend/js/dominio/rutas.js`, `frontend/js/interfaz/resultado.js` |
| HU_09 | Mensajes claros: fuera del perímetro, sin camino, mismo punto | `frontend/js/consulta.js`, `frontend/js/interfaz/mensajes.js` |
| HU_13 | Periodo por mes y año, franjas día y noche, valores por defecto, total de hurtos, recálculo | `frontend/js/interfaz/periodo.js`, `frontend/js/dominio/riesgo.js` |
| HU_14 | Panel "Acerca de los datos" | `frontend/js/interfaz/acerca.js` |
| RNF_01 | Cálculo en 5 s o menos | Se calcula en el navegador de cada persona; el tiempo se muestra y se registra |
| RNF_02 (abuso) | Revisar lo que se recibe; 60 solicitudes por minuto por IP | `backend/api/seguridad.py`, `frontend/js/servicios/registro.js` |
| RNF_02 (privacidad) | No guardar orígenes ni destinos; IP sin conservar | Ningún punto sale del navegador; el servidor no escribe la IP |
| RNF_03 | Atribución © OpenStreetMap contributors y fuentes con sus condiciones | Mapa y panel "Acerca de los datos" |
| RNF_04 | Lenguaje neutral y aviso de limitaciones siempre visible | Franja amarilla superior y textos de la interfaz |
| RNF_05 | Pantallas desde 360 px | `frontend/css/estilos.css` |
| RNF_06 | Teclado, contraste y escala distinguible con daltonismo | Ver `docs/ACCESIBILIDAD.md`: WCAG 2.2 AA, foco doble visible, escala de riesgo de luminosidad continua, rutas con trazo distinto |
| RNF_07 | Valores iguales al cálculo manual; la alternativa nunca con más riesgo | `pruebas/frontend/riesgo.test.js`, `pruebas/frontend/rutas.test.js` |

La búsqueda por dirección (HU_05, SHOULD) está en «Tu trayecto a pie»: la web llama a `POST /api/direcciones` (ver `docs/API.md`) y, si el servidor no responde, invita a marcar el punto en el mapa. Ubicación actual, niveles de aversión y rutas favoritas no están en este prototipo.

## Identidad visual y accesibilidad

El diseño sigue `DESIGN.md` (raíz del repositorio): fondo crema, un solo acento verde de seguridad con significado (rojo solo para avisos de problema), tipografía Golos Text, bordes redondeados y un panel lateral que se puede ocultar. `docs/ACCESIBILIDAD.md` trae la revisión WCAG 2.2 AA y la evaluación con las 10 heurísticas de Nielsen.

## Estructura

```
web/
  iniciar.py              prepara los datos que falten y abre la aplicación (modo local)
  package.json            npm test: pruebas del frontend
  frontend/               lo que se publica como sitio estático (Render: Root Directory web/frontend)
    index.html, css/, vendor/
    config.json           parámetros del glosario: α, TOPE_DIST, franjas, ajuste, velocidad, límite, API...
    datos/                sectores, hurtos y red peatonal que lee la web (los genera el ETL)
    js/
      app.js              punto de entrada: carga los datos, crea los servicios y conecta la interfaz
      estado.js           estado compartido
      consulta.js         flujo de una consulta: fijar puntos, calcular rutas, cambiar el periodo
      dominio/            cálculos puros y probados: geo.js, riesgo.js, rutas.js
      servicios/          carga.js (datos desde la API, con los archivos de respaldo), api.js, registro.js
      interfaz/           mapa, panel, secciones, mensajes, periodo, trayecto, resultado, leyenda, acerca...
  backend/
    api/                  servicio web: python -m backend.api (ver docs/API.md)
      configuracion.py    variables de entorno y config.json
      seguridad.py        IP del cliente, límite por minuto, orígenes permitidos (CORS)
      validacion.py       campos permitidos de una consulta
      almacenamiento.py   dónde se guardan las consultas
      datos.py            datos del mapa desde Supabase (o archivos), con caché en memoria
      perimetro.py        ¿el punto está en un sector urbano? (misma regla que la web)
      direcciones.py      búsqueda por dirección con Nominatim: normalización, turno de 1/s, caché, perímetro
      manejador.py        rutas HTTP
      servidor.py         arma el servidor;  __main__.py  arranque
    etl/                  descargar_datos, construir_datos, cargar_hurtos, cargar_supabase, xlsb, comun
    sql/esquema.sql       tabla consulta en Supabase: restricciones y seguridad por filas
    sql/esquema_mapa.sql  tablas del Hito 2 (barrio, nodo_vial, segmento_vial, estadistica_hurto_barrio,
                          fuente_corte) con PostGIS y las funciones que usa la API
    sql/medicion.sql      RNF_01 con el uso real (percentil 95 de tiempo_calculo_ms)
  datos/                  uso interno del ETL: equivalencias.csv (se edita a mano), reporte_carga.json, crudos/
  pruebas/
    frontend/             *.test.js (Node)
    backend/              prueba_*.py (unittest) y la ciudad ficticia de las pruebas de datos
    carga/                banco de rutas, carga de la API y tiempos en Render
    despliegue/           verificación del despliegue y prueba de direcciones reales
    sql/                  prueba del SQL en un PostgreSQL local (imitación mínima de PostGIS y de Supabase)
  docs/                   API.md (contrato), dossier_1_4.md (sección 1.4 del dossier), diagramas/ (Mermaid, SVG y PNG),
                          ENTREGA_TEMA_D_EQUIPO.md (endpoints y tablas, instalación y despliegue, servicios y precios,
                          declaración de IA), REGISTRO_CAMBIOS_TEMA_D.md, ACCESIBILIDAD.md, evidencias/
```

Reglas de la organización: el frontend nunca importa nada del backend (se comunican solo por HTTP); dentro del frontend, `dominio/` no toca la página, `interfaz/` solo muestra y `consulta.js` decide qué pasa; en el backend, la API y el ETL no dependen uno del otro.

Los parámetros se cambian en `frontend/config.json` sin tocar el código. Después de cambiar franjas, tolerancias o equivalencias hay que ejecutar `python iniciar.py --actualizar`.

## Pruebas

```
npm test                                                        # frontend: riesgo, rutas y registro (Node 21 o superior)
python -m unittest discover -s pruebas/backend -p "prueba_*.py" # backend: API y scripts de datos
```

Para revisar el despliegue en Render (API, web, CORS, IP detrás del proxy, base de datos y límite por minuto): `python pruebas/despliegue/verificar_despliegue.py --limite`. Para probar la búsqueda con direcciones reales: `python pruebas/despliegue/probar_direcciones.py`.

Medición de tiempos (fase 4): `node pruebas/carga/banco_rutas.mjs` (cálculo de rutas, RNF_01), `python pruebas/carga/carga_servidor.py` (20 usuarios contra la API en local) y `python pruebas/carga/latencia_render.py` (arranque en frío, API y descarga en Render). Los resultados quedan en `docs/evidencias/`; `backend/sql/medicion.sql` calcula RNF_01 con el uso real.

Las pruebas de datos usan una ciudad ficticia (`pruebas/backend/datos_de_prueba.py`), no datos reales.

## Fuentes de datos

- **Mapa base y calles:** © OpenStreetMap contributors, licencia ODbL. Las calles se consultan con Overpass API.
- **Sectores catastrales y localidades:** Unidad Administrativa Especial de Catastro Distrital (UAECD), Datos Abiertos Bogotá, licencia Creative Commons Atribución 4.0.
- **Hurto a personas:** DIJIN, Policía Nacional de Colombia (SIEDCO). La base no se copia al repositorio; solo se guardan los totales por sector, mes y franja.

## Decisiones y límites de este prototipo

- **El cálculo de rutas corre en el navegador.** No hay un servicio de rutas en el servidor, así que el tiempo de respuesta no depende de cuántas personas lo usen a la vez. El límite de 60 solicitudes por minuto por IP protege la API, y la interfaz aplica el mismo límite a los cálculos.
- **Perímetro urbano:** sectores catastrales con `SCATIPO = 0`. "La ciudad" en la fórmula de R es el conjunto de esos sectores y sus casos emparejados.
- **Emparejamiento:** un barrio cruza con un sector si el nombre normalizado coincide y la localidad es la del sector o una con la que el sector limita. Si no, se prueban variantes (sin artículo, sin numeral final, palabras en otro orden, sin el sufijo que agrega Catastro) y, por último, `datos/equivalencias.csv`. Si varios sectores comparten nombre, los casos se reparten según el área.
- **Tramo en un límite:** un tramo toma el mayor R de dos sectores cuando su punto medio está a 12 m o menos del límite (`tolerancia_limite_m`).
- **Red peatonal:** se descartan autopistas, vías en obra, carriles exclusivos de bus, corredores interiores, accesos privados, parqueaderos, ciclorrutas sin paso peatonal y deprimidos vehiculares. Las islas de menos de 200 nodos sin conexión con el resto se eliminan.
- **Halo:** círculo centrado en el sector con el radio de un círculo de su misma área; crece hasta 40 % y se oscurece según R. El rojo más intenso corresponde al percentil 95 de R entre los sectores con casos (`percentil_referencia`).
- **Sin servidor o con el servidor dormido** la aplicación funciona igual: el registro anónimo espera en memoria a que la API responda o se queda solo en la página.
