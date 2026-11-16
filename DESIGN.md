# DESIGN.md: Ruta Segura Bogotá

Sistema visual del prototipo (`prototipo/`). Colores suaves sobre crema, bordes redondeados, una
sola familia tipográfica y un panel lateral que se puede plegar. Los tokens viven en
`prototipo/css/estilos.css` (`:root`).

## Color

| Token | Valor | Uso | Contraste |
|---|---|---|---|
| `fondo` | `#FAF7F2` | Fondo de la app (crema) | — |
| `superficie` | `#FFFFFF` | Panel, leyenda, diálogo, tarjetas, controles | — |
| `hundido` | `#F2EDE5` | Controles agrupados, aviso de limitaciones, hover | — |
| `texto` | `#2B2A27` | Texto de lectura (carbón, nunca negro puro) | 13,4:1 sobre crema |
| `tenue` | `#6B675F` | Texto de apoyo | 5,3:1 sobre crema, 4,8:1 sobre `hundido` |
| `acento` | `#E07A4F` | Lo importante o nuevo, **como relleno con texto carbón encima** (acción principal, ficha A, ruta de menor exposición) | 4,8:1 con carbón |
| `acento-texto` | `#A4502C` | El acento cuando es texto, ícono, borde de selección o foco | 5,2:1 sobre crema |
| `acento-suave` | `#FBE6DA` | Fondo de selección y de avisos | carbón 11,9:1 |
| `borde` | `#CFC7BA` | Contorno suave de botones (los identifica su texto) | decorativo |
| `borde-fuerte` | `#8C857A` | Selects, interruptor apagado, hover; ruta más corta | 3,65:1 |
| `divisor` | `#E8E2D8` | Líneas de 1 px entre zonas | decorativo |

**Reglas**
- Un solo acento. Naranja = importante o nuevo; gris cálido = secundario. Nada de violeta.
- La escala de riesgo del mapa (ámbar → vino) es un dato, no parte de la paleta.
- Texto con 4,5:1 o más. Donde un borde es lo único que identifica un control (select, interruptor), 3:1 o más.

## Forma

- **Radios en una sola escala:** 8 px (fichas, kbd), 10 px (botones, selects), 12 px (tarjetas, puntos, leyenda, avisos), 20 px (diálogo, hoja inferior en el celular), píldora para etiquetas y el control segmentado.
- **Sombra solo en lo que flota sobre el mapa:** leyenda, zoom, "Mostrar panel", carga, diálogo. El panel no lleva sombra: lo separa un divisor de 1 px.
- Sin degradados de adorno. Las teselas del mapa base van en gris cálido (filtro) para combinar con el crema.
- Íconos de línea de 24 px dibujados con trazo de 1,9 px, extremos redondeados. Nada de caracteres tipográficos usados como íconos (⇅, ✕, ↺).

## Tipografía

Una sola familia: **Figtree** (OFL), pesos 400, 500, 600 y 700.

| Rol | Tamaño · peso |
|---|---|
| Nombre de la app | 22 px · 700 |
| Títulos de sección | 19 px · 700 |
| Títulos de ruta | 18 px · 700 |
| Cifras | 26 px (rutas), 48 px (total) · 600–700, numerales tabulares |
| Texto | 17 px · 400 · interlineado 1,5 |
| Texto secundario | 15 px; mínimo absoluto 14 px · 400 |
| Énfasis, botones, etiquetas | mismo tamaño · 600 |

- Títulos en minúscula con mayúscula inicial. Sin mayúsculas sostenidas.

## Panel lateral

- En pantallas anchas (más de 860 px) el panel mide 400 px y se pliega con el botón de su cabecera o con la tecla `[`. Plegado, aparece "Mostrar panel" arriba a la izquierda del mapa. La preferencia se recuerda en el navegador.
- Al plegarse, el contenido queda fuera del orden de tabulación y el foco pasa al botón opuesto; el mapa se reajusta al terminar la animación (sin animación con movimiento reducido).
- En el celular el panel es una hoja inferior con agarradera y el botón "Panel".

## Lo que no se hace

Numeración decorativa de secciones ("01 ·"), mayúsculas espaciadas como rótulo, contornos negros, íconos de adorno, tarjetas dentro de tarjetas, violeta, sombras en elementos que no flotan.

## Espaciado

- Márgenes del panel: 24 px (12 px bajo 860 px de ancho). Separación entre secciones: 26 px con un divisor.
- Separaciones internas: 8 / 12 / 14 px. Controles táctiles de 44 px de alto como mínimo.
