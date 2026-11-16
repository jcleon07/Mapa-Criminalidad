# Accesibilidad, usabilidad e identidad visual

Este documento resume la revisión de la interfaz del prototipo: la identidad visual, los criterios de accesibilidad (WCAG 2.2, nivel AA) y la evaluación con las 10 heurísticas de usabilidad de Nielsen.

## 1. Identidad visual

El sistema visual está en `DESIGN.md`, en la raíz del repositorio. En el rediseño de noviembre de 2026 se pasó de un estilo de alto contraste con esquinas rectas a uno más suave:

- **Fondo crema** (`#FAF7F2`) con superficies blancas y texto carbón (`#2B2A27`, 13,4:1), en lugar de negro puro sobre blanco.
- **Un solo acento, con significado:** verde de seguridad para lo importante o seguro (la ruta de menor exposición, la acción principal, la selección). `#3FA66F` va como relleno con texto carbón encima (4,7:1); como texto, ícono o foco se usa `#1E6B45` (6,1:1; 5,6:1 sobre el fondo de selección). Los avisos de problema van en rojo (`#AE3328`, 6:1), para que un error no se lea como algo favorable. Gris cálido `#8C857A` para lo secundario (la ruta más corta) y `#6B675F` para el texto de apoyo (5,3:1).
- **Bordes redondeados** en una sola escala (8, 10, 12 y 20 px). Sombra solo en lo que flota sobre el mapa. Sin contornos negros: las rutas llevan un halo blanco para separarse del mapa.
- **Excepción:** la escala de riesgo (ámbar a vino) es un dato, no parte de la paleta.
- **Tipografía:** una sola familia, Golos Text (Paratype, OFL), con pesos de 400 a 700 y cifras tabulares. Títulos en minúscula con mayúscula inicial; las mayúsculas sostenidas solo en rótulos de 14 px que nombran un dato (Exposición, Distancia, Desde…).
- **Modo oscuro:** botón en la esquina superior derecha con `aria-pressed`; al abrir sigue la preferencia del sistema y después recuerda la elección. Mantiene la estructura y los contrastes AA: texto `#F2EDE5` sobre `#232220` (13,6:1), apoyo 6,6:1, verde de texto `#7CCB9C` (8,2:1), rojo de aviso `#F29386` (7:1) y texto oscuro sobre el verde de relleno (5,8:1).
- **Rutas:** la de menor exposición va continua, gruesa y encima; la más corta, discontinua y debajo. Se distinguen por el trazo además del color.
- **Panel plegable:** en pantallas anchas el panel se oculta con un botón o con la tecla `[`, y se recupera con "Mostrar panel".

## 2. Accesibilidad (WCAG 2.2 AA)

Una auditoría automática recorre cada texto y control visible, en escritorio y a 360 px, con el panel de resultados y el diálogo abiertos (`/tmp/ui/auditoria.js` durante el desarrollo).

| Criterio | Antes | Después |
|---|---|---|
| 1.4.3 Contraste del texto (4,5:1) | Cumplía | Cumple. Texto 13,4:1, texto de apoyo 5,3:1 (4,8:1 sobre los fondos grises), verde de texto 6,1:1 (5,6:1 sobre la selección), rojo de aviso 6:1 |
| Tamaño de letra (mínimo 14 px, cuerpo 17 px) | 46 textos entre 10,9 y 13,8 px | Ninguno por debajo de 14 px. Atribución del mapa en 12,5 px |
| 1.4.11 Contraste de controles (3:1) | 10 controles con borde de 1,4:1 o 2,9:1 | Selects e interruptor con borde o pista de 3,65:1. Los botones llevan un borde suave decorativo: los identifica su texto y su relleno |
| 1.4.1 El color no es el único medio | Cumplía | Además: rutas con trazo continuo (menor exposición) y discontinuo (más corta), origen en círculo y destino en cuadrado, riesgo descrito en palabras |
| 1.4.10 Reflujo a 320 px y zoom al 200 % | No se había probado | Sin desplazamiento horizontal en los dos casos |
| 2.1.1 Teclado | Cumplía en lo básico | Saltos al panel y al mapa, atajos documentados en pantalla, Esc cierra el diálogo y el foco vuelve al botón que lo abrió |
| 2.4.7 Foco visible | Anillo azul de 3 px | Anillo verde oscuro (`#1E6B45`; `#7CCB9C` en modo oscuro) de 2 px separado del control, 3 px sobre el mapa |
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
| 8 | Diseño estético y minimalista | Parcial | Un párrafo largo de ayuda de teclado siempre visible; resumen largo en el celular | La ayuda pasa a un desplegable. Resumen y aviso más cortos en el celular. Jerarquía con una sola familia y pesos 400 a 700. El panel se puede ocultar para ver solo el mapa |
| 9 | Ayudar a reconocer y recuperarse de errores | Cumplía | — | Cada mensaje dice qué pasó y qué hacer. Llevan ícono y texto, no solo color de fondo |
| 10 | Ayuda y documentación | Parcial | Solo existía «Acerca de los datos»; no había instrucciones de uso | Sección «¿Cómo se usa?» con los pasos y los atajos de teclado, en el mismo panel |

**Resultado.** Antes se cumplían por completo 4 de las 10 heurísticas (5, 6, 7 y 9). Con las correcciones se cumplen las 10.

## 4. Pruebas

- `node --test`: cálculo de riesgo y rutas, incluida la descripción en palabras de R.
- `python -m unittest pruebas/prueba_datos.py pruebas/prueba_servidor.py`: scripts de datos y servidor.
- Prueba de interfaz en un navegador automatizado, en escritorio, a 360 px y a 320 px, y con zoom al 200 %. Cubre: flujo completo, errores, teclado, foco visible en cada control, límite de consultas y registro anónimo.

**Pendiente.** Las pruebas automáticas corren sin internet, con fuentes de reserva. La tipografía real (Golos Text) se revisó aparte, con capturas de Chrome sin ventana a 1440 y 390 px. Falta una prueba con lector de pantalla (NVDA o TalkBack) y con personas usuarias.
