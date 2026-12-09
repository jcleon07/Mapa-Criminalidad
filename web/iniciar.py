#!/usr/bin/env python3
"""Prepara los datos que falten y abre Ruta Segura Bogotá en el navegador.

    python iniciar.py                 # descarga lo que falte (zona piloto), construye los datos y abre la aplicación
    python iniciar.py --zona todo     # descarga las calles de toda Bogotá urbana (tarda más; se puede reanudar)
    python iniciar.py --actualizar    # vuelve a construir los datos con lo que haya descargado

Pasos (los tres primeros son scripts de backend/etl/ que también se pueden ejecutar solos):
  1. descargar_datos.py   sectores catastrales, localidades, Leaflet y calles de OpenStreetMap
  2. construir_datos.py   sectores y red peatonal para la aplicación (HU_02d) -> frontend/datos/
  3. cargar_hurtos.py     base DIJIN -> casos por sector, mes y franja (HU_02a, HU_02b, HU_02c) -> frontend/datos/
  4. backend.api          sirve frontend/ y la API en http://localhost:8000
"""
import argparse
import subprocess
import sys
import threading
import webbrowser
from pathlib import Path

RAIZ = Path(__file__).resolve().parent
ETL = RAIZ / "backend" / "etl"
FRONTEND = RAIZ / "frontend"
DATOS_WEB = FRONTEND / "datos"     # lo que genera el ETL y lee la web
DATOS = RAIZ / "datos"              # uso interno del ETL (crudos, equivalencias)


def ejecutar(script, *argumentos):
    print(f"\n=== {script} ===", flush=True)
    return subprocess.call([sys.executable, str(ETL / script), *argumentos], cwd=str(RAIZ))


def mas_nuevo(origenes, destino):
    """True si algún archivo de origen es más reciente que el destino (o el destino no existe)."""
    if not destino.exists():
        return True
    return any(o.stat().st_mtime > destino.stat().st_mtime for o in origenes if o.exists())


def main():
    opciones = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    opciones.add_argument("--zona", choices=["piloto", "todo"], default=None,
                          help="piloto: Teusaquillo y alrededores (por defecto la primera vez); todo: Bogotá urbana")
    opciones.add_argument("--actualizar", action="store_true", help="vuelve a construir los datos")
    opciones.add_argument("--puerto", type=int, default=8000)
    opciones.add_argument("--publico", action="store_true", help="permite abrirla desde un celular de la misma red")
    opciones.add_argument("--sin-navegador", action="store_true")
    args = opciones.parse_args()

    crudos = DATOS / "crudos"
    celdas = list((crudos / "osm").glob("c_*.json"))
    if args.zona or not (crudos / "sectores.geojson").exists() or not celdas:
        codigo = ejecutar("descargar_datos.py", "--zona", args.zona or "piloto")
        celdas = list((crudos / "osm").glob("c_*.json"))
        if not (crudos / "sectores.geojson").exists():
            print("\nNo se pudieron descargar los sectores catastrales. Revise la conexión y vuelva a intentar.")
            return 1
        if codigo != 0 and celdas:
            print("\nLa descarga de calles quedó incompleta; se sigue con las zonas ya descargadas.")

    if not (FRONTEND / "vendor" / "fuentes" / "golos-text-latin-400-normal.woff2").exists() or not (FRONTEND / "vendor" / "leaflet").exists():
        ejecutar("descargar_datos.py", "--sin-osm")   # recursos de la interfaz que falten (no repite lo ya descargado)

    indice = DATOS_WEB / "red" / "indice.json"
    if args.actualizar or mas_nuevo([crudos / "sectores.geojson", *celdas], indice if celdas else DATOS_WEB / "sectores.json"):
        if ejecutar("construir_datos.py") != 0:
            return 1
    if args.actualizar or mas_nuevo([DATOS_WEB / "sectores.json", DATOS / "equivalencias.csv", FRONTEND / "config.json"], DATOS_WEB / "hurtos.json"):
        if ejecutar("cargar_hurtos.py") != 0 and not (DATOS_WEB / "hurtos.json").exists():
            print("\nNo se pudo cargar la base de hurtos; la aplicación no tendrá datos de riesgo.")
            return 1

    sys.path.insert(0, str(RAIZ))
    from backend.api.servidor import crear_servidor
    try:
        servidor = crear_servidor(args.puerto, args.publico)
    except OSError:
        print(f"\nEl puerto {args.puerto} está ocupado. Pruebe: python iniciar.py --puerto {args.puerto + 1}")
        return 1
    direccion = f"http://localhost:{args.puerto}"
    print(f"\nRuta Segura Bogotá en {direccion}  (Ctrl+C para detener)", flush=True)
    if not args.sin_navegador:
        threading.Timer(0.8, lambda: webbrowser.open(direccion)).start()
    try:
        servidor.serve_forever()
    except KeyboardInterrupt:
        print("\nServidor detenido.")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        print("\nInterrumpido. Al ejecutar de nuevo «python iniciar.py» se continúa con lo que ya está descargado.")
        sys.exit(1)
