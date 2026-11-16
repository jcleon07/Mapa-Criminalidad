# DESIGN.md: Ruta Segura Bogotá

Sistema visual del prototipo (`prototipo/`). Paleta, forma y tipografía tomadas de las capturas de referencia; el espaciado se mantiene de la app actual. **(est.)** = estimación o derivado, no medido en las capturas.

## Color

| Token | Valor | Uso |
|---|---|---|
| `fondo` | `#FFFFFF` | Fondo principal |
| `texto` | `#000000` | Texto de lectura (21:1) |
| `acento` | `#FF8E4F` | Lo importante o nuevo, **solo como relleno con texto negro encima** (9,2:1) **o como trazo con contorno negro**. Nunca como texto sobre blanco (2,3:1) |
| `acento-texto` | `#A84A16` **(est., derivado)** | El acento cuando es texto, ícono, borde de selección o foco (5,7:1) |
| `secundario` | `#828282` | Lo antiguo o de apoyo: bordes de controles y trazos (3,8:1). Como texto, solo desde 24 px |
| `texto-apoyo` | `#595959` **(est., derivado)** | Texto secundario de menos de 24 px (7:1) |
| `divisor` | `#D9D9D9` **(est.)** | Líneas de 1 px que separan zonas (decorativas) |
| `negro` | `#000000` | Contorno de trazos y fichas en color de acento |

Medidos en las capturas: `#FFFFFF`, `#000000`, `#FF8E4F` y `#828282`.

**Reglas**
- Un solo acento. Nada más lleva color de interfaz; la escala de riesgo del mapa es un dato, no parte de esta paleta.
- El color significa algo: **naranja = importante o nuevo** (p. ej., la ruta de menor exposición); **gris = secundario o antiguo** (p. ej., la ruta más corta, las etiquetas).
- Texto siempre con contraste de 4,5:1 o más (3:1 desde 24 px). Los bordes de controles, 3:1 o más.

## Forma (de las capturas)

- Zonas separadas por **líneas de 1 px** (`divisor`), horizontales o verticales; sin cajas ni tarjetas con fondo.
- **Radio de borde: 0.** Sin sombras. Sin degradados.
- El foco de teclado se mantiene visible, aunque rompa la regla de «sin adornos».

## Tipografía (de las capturas)

El estilo sale de las capturas; los tamaños son los de la app. Los nombres de las fuentes no se pueden confirmar desde una imagen: **la identificación es visual (est.)**. Las dos son libres (OFL).

| Rol | Estilo observado | Fuente (est.) | App: tamaño · peso |
|---|---|---|---|
| Títulos y cifras | Grotesca muy pesada, compacta, «a» de dos pisos, «g» de un piso | **Archivo** | 34 px (cabecera), 23 px (secciones), 22 px (rutas), 26–64 px (cifras) · 800 · tracking −0,01 em |
| Texto | Sans geométrica ligera, trazo fino y uniforme | **Questrial** (parecida a Glacial Indifference de Canva) | 17 px · 400 · interlineado 1,5 |
| Texto secundario | Igual que el texto | **Questrial** | 15 px; mínimo absoluto 14 px · 400 |
| Rótulos | Mayúsculas espaciadas, pequeñas | **Questrial** | 15 px · 400 · tracking 0,1 em |
| Negritas (énfasis, botones, etiquetas) | Questrial no tiene negrita | **Archivo** | mismo tamaño · 700 |

- Títulos en **minúscula con mayúscula inicial**. Las mayúsculas sostenidas, solo en rótulos.
- Por el trazo fino de Questrial, el texto de apoyo usa `#595959` (7:1) en vez de un gris más claro.

## Espaciado (se mantiene de la app actual)

- Márgenes del panel: 24 px (12 px bajo 860 px de ancho). Separación entre secciones: 26 px.
- Separaciones internas: 8 / 12 / 14 px. Controles táctiles de 44 px de alto como mínimo.
