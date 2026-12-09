"""API de Ruta Segura Bogotá. Solo usa la biblioteca estándar de Python.

Módulos (cada uno con una sola responsabilidad):
  configuracion.py   variables de entorno y config.json
  seguridad.py       IP del cliente, límite de solicitudes por minuto y orígenes permitidos (CORS)
  validacion.py      campos que puede traer una consulta
  almacenamiento.py  dónde se guardan las consultas
  manejador.py       rutas HTTP: qué responde cada petición
  servidor.py        arma el servidor con lo anterior
  __main__.py        arranque: python -m backend.api
"""
