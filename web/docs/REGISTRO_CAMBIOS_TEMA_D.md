
## Corrección: mapa base bloqueado por OpenStreetMap en modo local (2026-12-08)

| Cambio | Motivo |
|---|---|
| `backend/api/manejador.py`: el encabezado `Referrer-Policy: no-referrer` se envía solo en las respuestas de `/api`, ya no en la página. | Error introducido en la fase 1: con ese encabezado en `index.html` el navegador dejaba de enviar el `Referer` al pedir las teselas, y tile.openstreetmap.org las bloqueaba («Access blocked … tile usage policy»). Su política exige un Referer válido y prohíbe una Referrer-Policy restrictiva. Solo afectaba el modo local (`python iniciar.py`); el sitio publicado no usa este servidor. Detectado por el responsable al probar la app. |
| `pruebas/backend/prueba_servidor.py`: prueba nueva `test_6_la_pagina_permite_enviar_el_referer_a_openstreetmap`. | Que no vuelva a pasar. |

## Un solo repositorio: se deja de usar `prototipo_ruta_segura` (2026-12-09)

| Decisión | Motivo |
|---|---|
| La web y la API se despliegan en Render desde `Mapa-Criminalidad` (rama `prototype`): sitio estático con Root Directory `web/frontend` y servicio web con Root Directory `web`. El repo `prototipo_ruta_segura` deja de usarse y ya no se copian cambios allí (reemplaza la decisión previa del 2026-12-08). | Decisión del responsable. Tras la reorganización, `web/frontend/` contiene solo lo público: si Render publica únicamente esa carpeta, no se expone código del backend y ya no hace falta un repo espejo que mantener sincronizado. Además, Render solo vuelve a desplegar un servicio cuando cambian archivos dentro de su Root Directory. |
| `CLAUDE.md` y `web/README.md` actualizados. | Quitar la regla de copia al repo espejo. |
| `frontend/datos/hurtos.json` quedó con fecha de carga 2026-12-08: `iniciar.py` volvió a procesar la base porque `config.json` tenía una fecha de modificación más reciente. Los totales no cambian. | Registro de lo ocurrido; no requiere acción. |

## Rama de trabajo: `main` (2026-12-09)

| Decisión | Motivo |
|---|---|
| Se trabaja y se despliega desde la rama `main`, que ya contiene todo lo de `prototype`. Render usa `main` en los dos servicios. `CLAUDE.md` actualizado. | Decisión del responsable para la entrega final. |
