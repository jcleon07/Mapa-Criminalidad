# Accesibilidad, usabilidad e identidad visual

Este documento resume la revisión de la interfaz del prototipo: la identidad visual, los criterios de accesibilidad (WCAG 2.2, nivel AA) y la evaluación con las 10 heurísticas de usabilidad de Nielsen.

## 1. Identidad visual

El sistema visual está en `DESIGN.md`, en la raíz del repositorio, y sale de las capturas de referencia que eligió el equipo:

- **Fondo blanco** (`#FFFFFF`) con texto negro.
- **Un solo acento, con significado:** naranja para lo importante o nuevo (la ruta de menor exposición, la acción principal, la selección, el foco). Sobre blanco, `#FF8E4F` va solo como relleno con texto negro o como trazo con contorno negro, porque solo alcanza 2,3:1; como texto, ícono o foco se usa `#A84A16` (5,7:1). Gris `#828282` para lo secundario (la ruta más corta, los bordes de controles) y `#6B6B6B` para el texto de apoyo.
- **Líneas de 1 px** (`#D9D9D9`) para separar zonas. Sin cajas con fondo, sin sombras, sin degradados, esquinas rectas.
- **Excepciones:** la escala de riesgo (ámbar a vino) es un dato, no parte de la paleta. Las rutas, y sus muestras en la leyenda, llevan un contorno negro para separarse de los halos y del fondo claro.
- **Tipografía (de las capturas):** Archivo, una grotesca pesada, para títulos, cifras y toda la negrita; Questrial, una geométrica ligera, para el texto. Títulos en minúscula con mayúscula inicial; mayúsculas sostenidas solo en rótulos.
- **Compromiso de legibilidad:** antes el texto usaba Atkinson Hyperlegible, diseñada para baja visión, que distingue mejor letras como I, l y 1. Questrial es menos clara en eso. Para compensar, el texto se mantiene en 17 px como mínimo para la lectura, el de apoyo usa un gris más oscuro (`#595959`, 7:1) y la negrita se dibuja con Archivo en lugar de inventarla sobre Questrial.

## 2. Accesibilidad (WCAG 2.2 AA)

Una auditoría automática recorre cada texto y control visible, en escritorio y a 360 px, con el panel de resultados y el diálogo abiertos (`/tmp/ui/auditoria.js` durante el desarrollo).

| Criterio | Antes | Después |
|---|---|---|
| 1.4.3 Contraste del texto (4,5:1) | Cumplía | Cumple. Texto 21:1, texto de apoyo 7:1, naranja de texto 5,7:1; el gris `#828282` solo en títulos de 22 px en negrita (3,8:1, permitido para texto grande) |
| Tamaño de letra (mínimo 14 px, cuerpo 17 px) | 46 textos entre 10,9 y 13,8 px | Ninguno por debajo de 14 px. Atribución del mapa en 12,5 px |
| 1.4.11 Contraste de controles (3:1) | 10 controles con borde de 1,4:1 o 2,9:1 | Bordes grises de 3,8:1; botón principal naranja con borde negro |
| 1.4.1 El color no es el único medio | Cumplía | Además: rutas con trazo continuo y discontinuo, origen en círculo y destino en cuadrado, riesgo descrito en palabras |
| 1.4.10 Reflujo a 320 px y zoom al 200 % | No se había probado | Sin desplazamiento horizontal en los dos casos |
| 2.1.1 Teclado | Cumplía en lo básico | Saltos al panel y al mapa, atajos documentados en pantalla, Esc cierra el diálogo y el foco vuelve al botón que lo abrió |
| 2.4.7 Foco visible | Anillo azul de 3 px | Anillo naranja oscuro (`#A84A16`) con borde blanco interior, visible sobre la interfaz y sobre el mapa |
| 2.5.8 Tamaño de objetivo (24 px; 44 px recomendados) | Algunos controles de 40 px | Controles de 44 px o más |
| 3.1.1 Idioma | `lang="es"`, pero los botones de zoom decían «Zoom in» y «Zoom out» | Todo en español: «Acercar», «Alejar» |
| 4.1.2 Nombre, rol y valor | Mapa sin rol | Mapa con rol `application` y descripción de las teclas; interruptor del mapa de calor con rol `switch`; estado «ocupado» mientras se calculan rutas |
| Movimiento reducido | Solo transiciones de la interfaz | También las animaciones de zoom y encuadre del mapa |
| Alto contraste de Windows | Sin soporte | Bordes, foco y franja elegida se conservan con los colores del sistema |

## 3. Heurísticas de Nielsen

| # | Heurística | Antes | Problema encontrado | Corrección |
|---|---|---|---|---|
| 1 | Visibilidad del estado del sistema | Parcial | El paso actual se leía solo en texto; no se veía qué tan riesgoso era el punto elegido | Indicador «Paso 1 de 2». Cada punto fijado dice el riesgo de su sector («2,1 veces el promedio, por encima del promedio»). Estado «ocupado» durante el cálculo |
| 2 | Coincidencia con el mundo real | No | Jerga técnica: «Riesgo R(P)», «riesgo relativo medio 18,9» | «Exposición» en lugar de «Riesgo R(P)». R se describe en palabras (por debajo, cerca, por encima o muy por encima del promedio) |
| 3 | Control y libertad | Parcial | Si se cambiaba el periodo o la franja no había forma de volver a los valores iniciales | Botón «Volver a los valores por defecto». Se mantienen Invertir y Borrar |
| 4 | Consistencia y estándares | No | La misma ruta tenía tres nombres («alternativa», «menor exposición al riesgo», «menor exposición»). Botones de zoom en inglés | Un solo nombre en todas partes: «Ruta de menor exposición». Interfaz completa en español |
| 5 | Prevención de errores | Cumplía | — | Se conservan: botones desactivados cuando no aplican, ajuste automático del periodo, zona de cobertura marcada en el mapa |
| 6 | Reconocer antes que recordar | Cumplía | — | Se conservan la leyenda, las fichas A y B en el panel y en el mapa, y el periodo en la leyenda. Los atajos de teclado quedan a la vista en «¿Cómo se usa?» |
| 7 | Flexibilidad y eficiencia | Cumplía | — | Atajos O y D, Invertir, valores por defecto según la hora actual |
| 8 | Diseño estético y minimalista | Parcial | Un párrafo largo de ayuda de teclado siempre visible; resumen largo en el celular | La ayuda pasa a un desplegable. Resumen y aviso más cortos en el celular. Jerarquía clara con títulos condensados |
| 9 | Ayudar a reconocer y recuperarse de errores | Cumplía | — | Cada mensaje dice qué pasó y qué hacer. Ahora llevan ícono y borde, no solo color de fondo |
| 10 | Ayuda y documentación | Parcial | Solo existía «Acerca de los datos»; no había instrucciones de uso | Sección «¿Cómo se usa?» con los pasos y los atajos de teclado, en el mismo panel |

**Resultado.** Antes se cumplían por completo 4 de las 10 heurísticas (5, 6, 7 y 9). Con las correcciones se cumplen las 10.

## 4. Pruebas

- `node --test`: cálculo de riesgo y rutas, incluida la descripción en palabras de R.
- `python -m unittest pruebas/prueba_datos.py pruebas/prueba_servidor.py`: scripts de datos y servidor.
- Prueba de interfaz en un navegador automatizado, en escritorio, a 360 px y a 320 px, y con zoom al 200 %. Cubre: flujo completo, errores, teclado, foco visible en cada control, límite de consultas y registro anónimo.

**Pendiente.** Las pruebas automáticas corren sin internet, con fuentes de reserva. La tipografía real se revisó aparte, en una muestra de los componentes con Archivo y Questrial. Falta una prueba con lector de pantalla (NVDA o TalkBack) y con personas usuarias.
