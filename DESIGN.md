# DESIGN.md: Ruta Segura Bogotá

Paleta terracota y maquetación del prototipo (valores de `prototipo/css/estilos.css`). Rótulos de `templates/behance_map.jpg` e íconos en círculo de `templates/map_figma.png`. **(est.)** = estimado de una captura.

## Color

| Token | Valor | Uso |
|---|---|---|
| `fondo` / `superficie` / `hundido` | `#FAF7F2` / `#FFFFFF` / `#F2EDE5` | App (crema) / panel, tarjetas, controles / grupos, hover, aviso de limitaciones |
| `texto` / `tenue` | `#2B2A27` / `#6B675F` | Lectura 13,4:1 / apoyo y rótulos 5,3:1 |
| `acento` | `#E07A4F` | Único acento, **como relleno con texto carbón encima** (4,8:1): acción principal, ficha A, ruta de menor exposición. Nunca como texto |
| `acento-texto` / `acento-suave` | `#A4502C` / `#FBE6DA` | Acento como texto, ícono o foco (5,2:1; 4,6:1 sobre `acento-suave`) / selección, etiquetas, círculo de los íconos |
| `borde` / `borde-fuerte` / `divisor` | `#CFC7BA` / `#8C857A` / `#E8E2D8` | Botones / selects, interruptor apagado, ruta corta (3,65:1) / líneas de 1 px |

La escala de riesgo del mapa (`#F6B44A` → `#67000D`) es un dato, no parte de la paleta. Nada de violeta.

## Tipografía: Golos Text (400 / 500 / 600 / 700)

Grotesca para interfaces de Paratype (OFL). Elegida para no caer en las fuentes por defecto de la IA (Inter, Poppins, Figtree, DM Sans…): letras amplias y abiertas que se leen bien a 14–15 px, con cifras tabulares.

| Rol | Tamaño · peso |
|---|---|
| Nombre de la app · sección · ruta | 22 · 19 · 18 px · 700 |
| **Exposición, la cifra protagonista** (y total de hurtos) | 40 px (34 px en celular) · 700 · tracking −0,02 em · tabulares; `acento-texto` en la ruta de menor exposición |
| Distancia y tiempo | 17 px · 600 · tabulares, debajo de la exposición |
| Texto · secundario | 17 px · 400 · interlineado 1,5 · 15 px (mínimo 14 px) |
| Rótulos (Behance) | MAYÚSCULAS, 14 px · 600 · tracking 0,08 em · `tenue`. En Behance miden unos 11 px con 0,1 em **(est.)**; se suben al mínimo del proyecto |

Los rótulos solo nombran un dato o un grupo (Exposición, Distancia, Tiempo, Desde, Hasta, Franja horaria, Leyenda). Títulos y botones en minúscula con mayúscula inicial.

## Forma y detalles

- **Radios:** 8 · 10 (botones, selects) · 12 (tarjetas, puntos, leyenda) · 20 px (diálogo, hoja inferior) · píldora. **Sombra** solo en lo que flota sobre el mapa.
- **Íconos en círculo (Figma):** en avisos, mensajes y el aviso de limitaciones, un ícono de línea de 18 px en `acento-texto` dentro de un círculo de 32 px en `acento-suave`, sin caja alrededor.
- **Rutas:** la más corta, continua en `ruta-corta`; la de menor exposición, discontinua en `acento`. Las dos llevan un halo blanco sobre el mapa.

## Maquetación y espaciado

- **Escritorio:** panel izquierdo de 400 px que se pliega (botón o `[`), con el mapa a la derecha. **Celular (hasta 860 px):** mapa arriba y hoja inferior con agarradera.
- Márgenes del panel de 24 px (12 px en celular), 26 px entre secciones con divisor, separaciones internas de 8 / 12 / 14 px. Controles de 44 px de alto como mínimo.
