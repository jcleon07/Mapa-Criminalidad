# Ruta Segura Bogotá: prototipo (Hito 2)

Aplicación web que muestra un mapa de calor del riesgo relativo de hurto a personas en Bogotá y compara, para un trayecto a pie, la **ruta más corta** con una **ruta de menor exposición al riesgo**. Implementa el MVP del product backlog del Hito 1: todas las historias de usuario y los requerimientos no funcionales con prioridad MUST.

## Cómo ejecutarlo

Requisitos: Python 3.8 o superior e internet la primera vez. No hay que instalar paquetes.

```
cd prototipo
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
| HU_01 | Mapa de Bogotá con datos de OpenStreetMap, zoom hasta nivel de calle, mouse y gestos | `js/mapa.js` (Leaflet + teselas de OSM) |
| HU_02a | Carga y normalización de la base (fecha, hora, barrio, cantidad, fuente; sufijo E-n; adaptadores) | `scripts/cargar_hurtos.py`, `scripts/xlsb.py` |
| HU_02b | Emparejamiento con sectores, porcentaje, lista de no emparejados, meta del 70 % | `scripts/cargar_hurtos.py`, `datos/equivalencias.csv`, `datos/reporte_carga.json` |
| HU_02c | R por sector, periodo y franja; totales precalculados | `datos/hurtos.json`, `js/riesgo.js` |
| HU_02d | R de cada tramo: sector del punto medio, el mayor en un límite, R = 1 sin sector | `scripts/construir_datos.py`, `js/riesgo.js` |
| HU_02e | Registro anónimo de consultas, sin coordenadas ni IP | `js/registro.js`, `scripts/servidor.py` (`registros/consultas.jsonl`) |
| HU_03 | Halo rojo por sector, intensidad según R, capa activable, leyenda con fuente, periodo y franja | `js/mapa.js`, leyenda en `index.html` |
| HU_04 | Origen y destino con un clic, ajuste al tramo más cercano (máximo 100 m) | `js/app.js`, `js/rutas.js` |
| HU_06 | Ruta más corta (α = 0) y alternativa (α por defecto), colores y leyenda | `js/rutas.js`, `js/mapa.js` |
| HU_07 | Distancia, tiempo y R(P); riesgo evitado y distancia extra; mensaje si R(P) = 0 | `js/app.js`, `js/rutas.js` |
| HU_08 | Aviso si la alternativa supera TOPE_DIST o coincide con la más corta | `js/rutas.js`, `js/app.js` |
| HU_09 | Mensajes claros: fuera del perímetro, sin camino, mismo punto | `js/app.js` |
| HU_13 | Periodo por mes y año, franjas día y noche, valores por defecto, total de hurtos, recálculo | `js/app.js`, `js/riesgo.js` |
| HU_14 | Panel "Acerca de los datos" | `js/app.js` |
| RNF_01 | Cálculo en 5 s o menos | Se calcula en el navegador de cada persona; el tiempo se muestra y se registra |
| RNF_02 (abuso) | Revisar lo que se recibe; 60 solicitudes por minuto por IP | `scripts/servidor.py`, `js/registro.js` |
| RNF_02 (privacidad) | No guardar orígenes ni destinos; IP sin conservar | Ningún punto sale del navegador; el servidor no escribe la IP |
| RNF_03 | Atribución © OpenStreetMap contributors y fuentes con sus condiciones | Mapa y panel "Acerca de los datos" |
| RNF_04 | Lenguaje neutral y aviso de limitaciones siempre visible | Franja amarilla superior y textos de la interfaz |
| RNF_05 | Pantallas desde 360 px | `css/estilos.css` |
| RNF_06 | Teclado, contraste y escala distinguible con daltonismo | Ver `ACCESIBILIDAD.md`: WCAG 2.2 AA, foco doble visible, escala de riesgo de luminosidad continua, rutas con trazo distinto |
| RNF_07 | Valores iguales al cálculo manual; la alternativa nunca con más riesgo | `pruebas/riesgo.test.js`, `pruebas/rutas.test.js` |

Las historias SHOULD y COULD (búsqueda por dirección, ubicación actual, niveles de aversión, rutas favoritas) no están en este prototipo.

## Identidad visual y accesibilidad

El diseño sigue `DESIGN.md` (raíz del repositorio): fondo crema, un solo acento verde de seguridad con significado (rojo solo para avisos de problema), tipografía Golos Text, bordes redondeados y un panel lateral que se puede ocultar. `ACCESIBILIDAD.md` trae la revisión WCAG 2.2 AA y la evaluación con las 10 heurísticas de Nielsen.

## Estructura

```
prototipo/
  index.html, css/, js/      interfaz (módulos: datos, riesgo, rutas, mapa, registro, app)
  vendor/                    Leaflet y fuentes (se descargan)
  config.json                parámetros del glosario: α, TOPE_DIST, franjas, distancia de ajuste, velocidad...
  iniciar.py                 prepara los datos y abre la aplicación
  scripts/                   descarga, construcción de datos, carga de hurtos y servidor local
  datos/                     archivos que lee la aplicación (se generan); equivalencias.csv se edita a mano
  pruebas/                   pruebas automáticas
```

Los parámetros se cambian en `config.json` sin tocar el código. Después de cambiar franjas, tolerancias o equivalencias hay que ejecutar `python iniciar.py --actualizar`.

## Pruebas

```
node --test                                                            # riesgo y rutas (Node 18 o superior)
python -m unittest pruebas/prueba_datos.py pruebas/prueba_servidor.py  # scripts de datos y servidor
```

Las pruebas de datos usan una ciudad ficticia (`pruebas/datos_de_prueba.py`), no datos reales.

## Fuentes de datos

- **Mapa base y calles:** © OpenStreetMap contributors, licencia ODbL. Las calles se consultan con Overpass API.
- **Sectores catastrales y localidades:** Unidad Administrativa Especial de Catastro Distrital (UAECD), Datos Abiertos Bogotá, licencia Creative Commons Atribución 4.0.
- **Hurto a personas:** DIJIN, Policía Nacional de Colombia (SIEDCO). La base no se copia al repositorio; solo se guardan los totales por sector, mes y franja.

## Decisiones y límites de este prototipo

- **El cálculo de rutas corre en el navegador.** No hay un servicio de rutas en el servidor, así que el tiempo de respuesta no depende de cuántas personas lo usen a la vez. El límite de 60 solicitudes por minuto por IP protege el registro de consultas del servidor local, y la interfaz aplica el mismo límite a los cálculos.
- **Perímetro urbano:** sectores catastrales con `SCATIPO = 0`. "La ciudad" en la fórmula de R es el conjunto de esos sectores y sus casos emparejados.
- **Emparejamiento:** un barrio cruza con un sector si el nombre normalizado coincide y la localidad es la del sector o una con la que el sector limita. Si no, se prueban variantes (sin artículo, sin numeral final, palabras en otro orden, sin el sufijo que agrega Catastro) y, por último, `datos/equivalencias.csv`. Si varios sectores comparten nombre, los casos se reparten según el área.
- **Tramo en un límite:** un tramo toma el mayor R de dos sectores cuando su punto medio está a 12 m o menos del límite (`tolerancia_limite_m`).
- **Red peatonal:** se descartan autopistas, vías en obra, carriles exclusivos de bus, corredores interiores, accesos privados, parqueaderos, ciclorrutas sin paso peatonal y deprimidos vehiculares. Las islas de menos de 200 nodos sin conexión con el resto se eliminan.
- **Halo:** círculo centrado en el sector con el radio de un círculo de su misma área; crece hasta 40 % y se oscurece según R. El rojo más intenso corresponde al percentil 95 de R entre los sectores con casos (`percentil_referencia`).
- **Sin servidor** (por ejemplo en GitHub Pages) la aplicación funciona igual, pero el registro anónimo queda solo en la memoria de la página.
