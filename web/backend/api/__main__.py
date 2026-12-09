"""Arranque del servicio:  python -m backend.api   (desde la carpeta web/)

    python -m backend.api                  # http://localhost:8000 (aplicación y API)
    python -m backend.api --puerto 8080
    python -m backend.api --publico        # también desde otros equipos de la red (pruebas en celular)
    MODO=api PORT=10000 python -m backend.api   # como corre en Render: solo API

Para el uso diario es más cómodo `python iniciar.py`, que además prepara los datos que falten.
"""
import argparse
import os

from .servidor import crear_servidor


def main():
    opciones = argparse.ArgumentParser(description="Servidor de Ruta Segura Bogotá")
    opciones.add_argument("--puerto", type=int, default=None)
    opciones.add_argument("--publico", action="store_true", help="acepta conexiones de otros equipos de la red")
    args = opciones.parse_args()
    puerto_render = os.environ.get("PORT")
    puerto = args.puerto or (int(puerto_render) if puerto_render else 8000)
    servidor = crear_servidor(puerto, args.publico or bool(puerto_render))
    manejador = servidor.RequestHandlerClass
    modo = "solo API" if manejador.ajustes["modo_api"] else "aplicación y API"
    print(f"Ruta Segura Bogotá ({modo}) en el puerto {puerto}; consultas en {manejador.almacen.nombre}, "
          f"datos del mapa desde {manejador.datos.nombre}  (Ctrl+C para detener)", flush=True)
    try:
        servidor.serve_forever()
    except KeyboardInterrupt:
        print("\nServidor detenido.")


if __name__ == "__main__":
    main()
