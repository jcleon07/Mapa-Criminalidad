
## Corrección: mapa base bloqueado por OpenStreetMap en modo local (2026-12-08)

| Cambio | Motivo |
|---|---|
| `backend/api/manejador.py`: el encabezado `Referrer-Policy: no-referrer` se envía solo en las respuestas de `/api`, ya no en la página. | Error introducido en la fase 1: con ese encabezado en `index.html` el navegador dejaba de enviar el `Referer` al pedir las teselas, y tile.openstreetmap.org las bloqueaba («Access blocked … tile usage policy»). Su política exige un Referer válido y prohíbe una Referrer-Policy restrictiva. Solo afectaba el modo local (`python iniciar.py`); el sitio publicado no usa este servidor. Detectado por el responsable al probar la app. |
| `pruebas/backend/prueba_servidor.py`: prueba nueva `test_6_la_pagina_permite_enviar_el_referer_a_openstreetmap`. | Que no vuelva a pasar. |
