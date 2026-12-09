# Ruta Segura Bogotá

Proyecto de Sistemas de Información (UNAL). El prototipo está en `web/`; ver `web/README.md`.

Sistema visual (colores, forma, tipografía, espaciado):

@DESIGN.md

## Reglas

- Cada vez que termines una página, ejecuta `/impeccable polish` sobre ella antes de darla por terminada.
- Organización: `web/frontend/` (sitio estático), `web/backend/api/` (servicio web) y `web/backend/etl/` (preparación de datos). Ver `web/README.md`.
- Versión publicada: repo `jcleon07/prototipo_ruta_segura` (copia local en `../prototipo_ruta_segura`), desplegado como sitio estático en Render (y en GitHub Pages hasta que se desactive). Cada cambio en `web/frontend/` debe copiarse a la raíz de ese repo: el contenido completo de `frontend/`, nada más (nunca `backend/`, pruebas, `registros/` ni `datos/`).
- La API (`web/backend/api/`) se despliega en Render como servicio web desde este repo (rama `prototype`, carpeta `web`, `python -m backend.api`).
