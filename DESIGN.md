# DESIGN.md: Ruta Segura Bogotá

Paleta verde de seguridad y maquetación del prototipo (valores de `web/frontend/css/estilos.css`). Rótulos de `templates/behance_map.jpg` e íconos en círculo de `templates/map_figma.png`. **(est.)** = estimado de una captura.

## Color

| Token | Valor | Uso |
|---|---|---|
| `fondo` / `superficie` / `hundido` | `#FAF7F2` / `#FFFFFF` / `#F2EDE5` | App (crema) / panel, tarjetas, controles / grupos, hover, aviso de limitaciones |
| `texto` / `tenue` | `#2B2A27` / `#6B675F` | Lectura 13,4:1 / apoyo y rótulos 5,3:1 |
| `acento` | `#3FA66F` | Verde de seguridad, único acento, **como relleno con texto carbón encima** (4,7:1): acción principal, ficha A, ruta de menor exposición (3,05:1 contra su halo blanco). Nunca como texto |
| `acento-texto` / `acento-suave` | `#1E6B45` / `#E2F2E7` | Acento como texto, ícono, foco o aviso favorable (6,1:1; 5,6:1 sobre `acento-suave`) / selección, etiquetas, círculo de los íconos |
| `alerta-texto` / `alerta-suave` | `#AE3328` / `#FBE3DF` | Solo avisos de problema: mensajes de error, avisos sin ✓, aviso de limitaciones y error de carga (6:1; 5,2:1 sobre `alerta-suave`) |
| `borde` / `borde-fuerte` / `divisor` | `#CFC7BA` / `#8C857A` / `#E8E2D8` | Botones / selects, interruptor apagado, ruta corta (3,65:1) / líneas de 1 px |

**Modo oscuro** (botón en la esquina superior derecha; al abrir sigue al sistema y luego recuerda la elección): misma estructura y mismo verde de relleno. `fondo` `#1A1917` · `superficie` `#232220` · `hundido` `#2C2A27` · `texto` `#F2EDE5` (13,6:1) · `tenue` `#ADA69B` (6,6:1) · `acento-texto` `#7CCB9C` (8,2:1) · `acento-suave` `#1E3327` · `alerta-texto` `#F29386` (7:1) · `alerta-suave` `#3A2321` · `divisor` `#34312D` · `borde-fuerte` `#857E73` · ruta corta `#A39C91`. El texto sobre el verde pasa a `#1A1917` (5,8:1); la ruta verde da 3,8:1 sobre el mapa oscuro. El mapa base se oscurece (teselas invertidas y desaturadas) y el halo de las rutas pasa a `#1A1917`.

Verde = seguro o importante; rojo = problema; gris cálido = secundario. La escala de riesgo del mapa (`#F6B44A` → `#67000D`) es un dato, no parte de la paleta. Nada de violeta.

## Tipografía: Golos Text (400 / 500 / 600 / 700)

Grotesca para interfaces de Paratype (OFL). Elegida para no caer en las fuentes por defecto de la IA (Inter, Poppins, Figtree, DM Sans…): letras amplias y abiertas que se leen bien a 14–15 px, con cifras tabulares.

| Rol | Tamaño · peso |
|---|---|
| Nombre de la app · sección · ruta | 22 · 19 · 18 px · 700 |
| **% de riesgo evitado, la única cifra grande** (y total de hurtos) | 40 px (34 px en celular) · 700 · tracking −0,02 em · tabulares · `acento-texto`. Solo en la ruta de menor exposición |
| Exposición, distancia y tiempo | 17 px · 600 · tabulares, en fila (la ruta más corta no lleva cifra grande) |
| Texto · secundario | 17 px · 400 · interlineado 1,5 · 15 px (mínimo 14 px) |
| Rótulos (Behance) | MAYÚSCULAS, 14 px · 600 · tracking 0,08 em · `tenue`. En Behance miden unos 11 px con 0,1 em **(est.)**; se suben al mínimo del proyecto |

Los rótulos solo nombran un dato o un grupo (Riesgo evitado, Exposición, Distancia, Tiempo, Desde, Hasta, Franja horaria, Leyenda). Títulos y botones en minúscula con mayúscula inicial.

## Forma y detalles

- **Radios:** 8 · 10 (botones, selects) · 12 (tarjetas, puntos, leyenda) · 20 px (diálogo, hoja inferior) · píldora. **Sombra** solo en lo que flota sobre el mapa.
- **Íconos en círculo (Figma):** en avisos, mensajes y el aviso de limitaciones, un ícono de línea de 18 px dentro de un círculo de 32 px, sin caja alrededor: en `alerta-texto` sobre `alerta-suave` si es un problema, en `acento-texto` sobre `acento-suave` si es favorable.
- **Rutas:** la de menor exposición, **continua, 7 px, en `acento` y siempre encima**; la más corta, discontinua, 5 px, en `ruta-corta` y debajo. Las dos llevan un halo (blanco en modo claro, `#1A1917` en oscuro); los colores salen del CSS (`.ruta-*`), así que cambian con el tema.

## Maquetación y espaciado

- **Escritorio:** panel izquierdo de 400 px que se pliega (botón o `[`), con el mapa a la derecha. **Celular (hasta 860 px):** mapa arriba y hoja inferior con agarradera.
- Márgenes del panel de 24 px (12 px en celular), 26 px entre secciones con divisor, separaciones internas de 8 / 12 / 14 px. Controles de 44 px de alto como mínimo.
