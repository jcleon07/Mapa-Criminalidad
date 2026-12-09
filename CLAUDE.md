# Ruta Segura Bogotá

Proyecto de Sistemas de Información (UNAL). El prototipo está en `web/`; ver `web/README.md`.

Sistema visual (colores, forma, tipografía, espaciado):

@DESIGN.md

## Reglas

- Cada vez que termines una página, ejecuta `/impeccable polish` sobre ella antes de darla por terminada.
- Organización: `web/frontend/` (sitio estático), `web/backend/api/` (servicio web) y `web/backend/etl/` (preparación de datos). Ver `web/README.md`.
- Despliegue: todo sale de este repo (rama `prototype`). En Render, la web es un sitio estático con Root Directory `web/frontend` y la API un servicio web con Root Directory `web`. Render solo vuelve a desplegar un servicio cuando cambian archivos dentro de su Root Directory. El repo `prototipo_ruta_segura` ya no se usa: no copiar nada allí.
- La API (`web/backend/api/`) se despliega en Render como servicio web desde este repo (rama `prototype`, carpeta `web`, `python -m backend.api`).
