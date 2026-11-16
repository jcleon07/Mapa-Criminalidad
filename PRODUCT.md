# Product

<!-- impeccable:product-schema 1 -->

## Platform

web

## Users

Peatones de Bogotá que van a hacer un trayecto a pie. Pesan lo mismo dos situaciones de uso:

- **Antes de salir:** en casa o en la oficina, normalmente en un computador, comparando con calma las rutas de un trayecto que se hará pronto o con frecuencia.
- **En la calle:** con el celular en la mano, decidiendo en el momento por dónde caminar.

La interfaz tiene que servir igual de bien en escritorio y en celular (desde 360 px), sin favorecer ninguna de las dos.

Audiencia secundaria confirmada: el equipo docente de Sistemas de Información (UNAL), que evalúa el prototipo contra el backlog y los entregables.

## Product Purpose

Ruta Segura Bogotá muestra un mapa de calor del riesgo relativo de hurto a personas por sector catastral y, para un trayecto a pie, compara la **ruta más corta** con una **ruta de menor exposición** al hurto. Dice cuánta exposición se evita y cuánta distancia y tiempo cuesta, para que la persona decida.

En esta etapa, el éxito es cumplir el backlog MUST del Hito 1 y los entregables de cada hito del curso. Las pruebas con personas usuarias y la evolución hacia un producto público no son metas confirmadas por ahora.

## Positioning

La comparación es explícita y cuantificada: dos rutas lado a lado, con distancia, tiempo y exposición R(P), calculada con registros históricos de la DIJIN emparejados con sectores catastrales, filtrables por periodo y por franja día/noche. No da una ruta "segura" sin más: muestra el costo de cada opción.

## Operating Context

- App web estática. El cálculo de rutas corre en el navegador; un servidor Python local (`prototipo/iniciar.py`) prepara los datos, sirve la app y guarda un registro anónimo de consultas.
- `python iniciar.py --publico` permite abrirla desde un celular en la misma red wifi.
- Sin servidor (por ejemplo en GitHub Pages) funciona igual, pero el registro anónimo queda solo en la memoria de la página.
- Hoy la red de calles cubre una zona piloto (Teusaquillo y alrededores) salvo que se descargue toda la ciudad. El mapa marca la zona con rutas disponibles; el mapa de calor siempre cubre toda la ciudad.

## Capabilities and Constraints

- **Implementado (MUST):** mapa de OpenStreetMap con zoom a nivel de calle; mapa de calor por sector (capa activable); origen y destino con un clic o con teclado (O/D), ajustados al tramo más cercano (máximo 100 m); ruta más corta y ruta de menor exposición; distancia, tiempo, exposición, riesgo evitado y distancia extra; avisos cuando la alternativa coincide con la más corta o supera el tope de distancia; mensajes de error claros; periodo por mes y año y franja día/noche; panel "Acerca de los datos".
- **Fuera de este prototipo (SHOULD/COULD):** búsqueda por dirección, ubicación actual, niveles de aversión al riesgo y rutas favoritas.
- **Privacidad:** ningún origen ni destino sale del navegador; el servidor no guarda la IP. Límite de 60 solicitudes por minuto.
- **Parámetros** en `prototipo/config.json` (α, tope de distancia, franjas, tolerancias), no en el código.
- **Terminología fija:** "Ruta más corta", "Ruta de menor exposición" (un solo nombre en todas partes), "Exposición" en lugar de "Riesgo R(P)", "riesgo relativo aproximado", "franja", "periodo". R se describe en palabras (por debajo, cerca, por encima o muy por encima del promedio).
- **Atribución obligatoria:** © OpenStreetMap contributors (ODbL); UAECD, Catastro Distrital (CC BY 4.0); DIJIN, Policía Nacional (SIEDCO).

## Brand Commitments

- Nombre: **Ruta Segura Bogotá**.
- Español de Colombia, tuteo, tono neutral y sobrio, sin alarmismo.
- Nunca prometer seguridad. El aviso "Riesgo relativo aproximado… No describe la situación actual ni garantiza seguridad" se queda siempre visible (RNF_04).

## Evidence on Hand

- Base DIJIN de hurto a personas (`580 VARIOS DELITOS BOGOT.xlsb`, fuera del repositorio); solo se guardan totales por sector, mes y franja en `prototipo/datos/hurtos.json`.
- Sectores y localidades de Catastro Distrital; calles de OpenStreetMap.
- Entregables del Hito 1 en `Entregas/Hito_1/` (diagnóstico, product discovery, ingeniería de procesos, especificación de requerimientos).
- `prototipo/ACCESIBILIDAD.md`: revisión WCAG 2.2 AA y evaluación con las heurísticas de Nielsen.
- No hay testimonios, resultados de pruebas con usuarios ni métricas de uso. No inventarlos.

## Product Principles

1. **Comparar, no prescribir.** Mostrar las dos rutas y su costo; la decisión es de la persona.
2. **Honestidad sobre los datos.** Riesgo relativo, histórico y aproximado; las limitaciones siempre a la vista y nunca una promesa de seguridad.
3. **Igual de útil en escritorio y en la calle.** Ninguna tarea depende de una pantalla grande ni de un mouse.
4. **Privacidad por diseño.** Los puntos del trayecto no salen del navegador.
5. **Trazable al backlog.** Cada función responde a una historia de usuario o a un requerimiento no funcional del Hito 1.

## Accessibility & Inclusion

WCAG 2.2 nivel AA (RNF_06): uso completo con teclado y atajos documentados en pantalla, foco siempre visible, contraste de texto de 4,5:1 o más, objetivos táctiles de 44 px, escala de riesgo distinguible con daltonismo, rutas con trazo distinto (no solo color), origen y destino distinguibles por la forma, soporte para movimiento reducido y para el alto contraste de Windows, pantallas desde 360 px (RNF_05) y reflujo a 320 px.
