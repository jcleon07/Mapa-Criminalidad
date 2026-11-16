#!/usr/bin/env python3
"""Descarga los datos geográficos abiertos que usa Ruta Segura Bogotá.

Solo usa la biblioteca estándar de Python (3.8 o superior). Descarga:

  1. Sectores catastrales (Catastro Distrital, UAECD)  -> datos/crudos/sectores.geojson
  2. Localidades (Catastro Distrital, UAECD)           -> datos/crudos/localidades.geojson
  3. Leaflet 1.9.4 y las fuentes tipográficas          -> vendor/leaflet/ y vendor/fuentes/
  4. Vías de OpenStreetMap (API Overpass), por celdas  -> datos/crudos/osm/c_<fila>_<col>.json

La descarga de OpenStreetMap se puede interrumpir (Ctrl+C) y reanudar: las
celdas ya descargadas no se vuelven a pedir. Las celdas se piden desde la zona
piloto (Teusaquillo) hacia afuera, así que una descarga parcial ya sirve.

Uso:
    python scripts/descargar_datos.py                 # toda Bogotá urbana
    python scripts/descargar_datos.py --zona piloto   # solo Teusaquillo y alrededores
    python scripts/descargar_datos.py --forzar        # vuelve a descargar todo
    python scripts/descargar_datos.py --sin-osm       # solo sectores, localidades, Leaflet y fuentes
"""
import argparse
import json
import math
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
CRUDOS = RAIZ / "datos" / "crudos"
AGENTE = "RutaSeguraBogota/0.1 (prototipo academico, Universidad Nacional de Colombia)"

CATASTRO = "https://serviciosgis.catastrobogota.gov.co/arcgis/rest/services"
URL_SECTORES = CATASTRO + "/catastro/sectorcatastral/MapServer/0/query"
URL_LOCALIDADES = CATASTRO + "/ordenamientoterritorial/localidad/MapServer/0/query"

OVERPASS = [
    "https://overpass.kumi.systems/api/interpreter",
    "https://overpass-api.de/api/interpreter",
    "https://overpass.private.coffee/api/interpreter",
    "https://maps.mail.ru/osm/tools/overpass/api/interpreter",
]

LEAFLET = "https://unpkg.com/leaflet@1.9.4/dist/"
ARCHIVOS_LEAFLET = [
    "leaflet.js", "leaflet.css", "images/marker-icon.png", "images/marker-icon-2x.png",
    "images/marker-shadow.png", "images/layers.png", "images/layers-2x.png",
]

# Fuentes (SIL Open Font License 1.1), publicadas por Fontsource en jsDelivr.
FUENTES = "https://cdn.jsdelivr.net/npm/@fontsource/{paquete}@5.3.0/files/{archivo}"
ARCHIVOS_FUENTES = [
    ("archivo", "archivo-latin-600-normal.woff2"),
    ("archivo", "archivo-latin-700-normal.woff2"),
    ("archivo", "archivo-latin-800-normal.woff2"),
    ("questrial", "questrial-latin-400-normal.woff2"),
]

CELDA = 0.05                      # tamaño de la celda de descarga, en grados
CENTRO_PILOTO = (4.638, -74.084)  # Universidad Nacional, Teusaquillo
ZONA_PILOTO = (4.58, -74.13, 4.70, -74.03)   # sur, oeste, norte, este
TIPO_URBANO = 0                   # SCATIPO de los sectores dentro del perímetro urbano
ETIQUETAS = ("foot", "access", "area", "service", "tunnel", "bridge", "indoor",
             "layer", "name", "sidewalk", "footway", "bicycle")


def decir(texto):
    print(texto, flush=True)


def pedir(url, datos=None, espera=180):
    """GET (o POST si hay datos) y devuelve los bytes de la respuesta."""
    cuerpo = urllib.parse.urlencode(datos).encode() if datos else None
    peticion = urllib.request.Request(url, data=cuerpo, headers={"User-Agent": AGENTE})
    with urllib.request.urlopen(peticion, timeout=espera) as respuesta:
        return respuesta.read()


def pedir_con_reintentos(url, intentos=4, **kw):
    for i in range(intentos):
        try:
            return pedir(url, **kw)
        except (urllib.error.URLError, TimeoutError, OSError) as error:
            if i == intentos - 1:
                raise
            decir(f"   reintento {i + 1} ({error})")
            time.sleep(5 * (i + 1))


# ---------------------------------------------------------------- Catastro

def descargar_capa(url, campos, destino, forzar):
    if destino.exists() and not forzar:
        decir(f"   ya existe {destino.name}")
        return json.loads(destino.read_text(encoding="utf-8"))
    rasgos, desde, pagina = [], 0, 500
    while True:
        consulta = urllib.parse.urlencode({
            "where": "1=1", "outFields": campos, "outSR": 4326, "f": "geojson",
            "maxAllowableOffset": 0.00005, "geometryPrecision": 5,
            "orderByFields": "OBJECTID", "resultOffset": desde, "resultRecordCount": pagina,
        })
        lote = json.loads(pedir_con_reintentos(url + "?" + consulta))
        if "features" not in lote:
            raise RuntimeError(f"Respuesta inesperada de Catastro: {str(lote)[:200]}")
        rasgos.extend(lote["features"])
        decir(f"   {len(rasgos)} elementos")
        if len(lote["features"]) < pagina:
            break
        desde += pagina
    capa = {"type": "FeatureCollection", "features": rasgos,
            "descargado": datetime.now(timezone.utc).isoformat(timespec="seconds")}
    destino.parent.mkdir(parents=True, exist_ok=True)
    destino.write_text(json.dumps(capa, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    return capa


# ---------------------------------------------------------------- Leaflet

def descargar_leaflet(forzar):
    carpeta = RAIZ / "vendor" / "leaflet"
    for nombre in ARCHIVOS_LEAFLET:
        destino = carpeta / nombre
        if destino.exists() and not forzar:
            continue
        destino.parent.mkdir(parents=True, exist_ok=True)
        destino.write_bytes(pedir_con_reintentos(LEAFLET + nombre, espera=60))
    decir("   Leaflet 1.9.4 en vendor/leaflet")


def descargar_fuentes(forzar):
    carpeta = RAIZ / "vendor" / "fuentes"
    carpeta.mkdir(parents=True, exist_ok=True)
    for paquete, archivo in ARCHIVOS_FUENTES:
        destino = carpeta / archivo
        if destino.exists() and not forzar:
            continue
        datos = pedir_con_reintentos(FUENTES.format(paquete=paquete, archivo=archivo), espera=60)
        if not datos.startswith(b"wOF2"):
            raise ValueError(f"{archivo} no es una fuente WOFF2")
        destino.write_bytes(datos)
    decir("   Archivo y Questrial en vendor/fuentes")


# ---------------------------------------------------------------- OpenStreetMap

def caja(geometria):
    """(sur, oeste, norte, este) de una geometría GeoJSON."""
    sur = oeste = math.inf
    norte = este = -math.inf
    pila = [geometria["coordinates"]]
    while pila:
        actual = pila.pop()
        if isinstance(actual[0], (int, float)):
            oeste, este = min(oeste, actual[0]), max(este, actual[0])
            sur, norte = min(sur, actual[1]), max(norte, actual[1])
        else:
            pila.extend(actual)
    return sur, oeste, norte, este


def celdas_urbanas(sectores, zona):
    """Celdas de la rejilla que tocan algún sector urbano, de la más cercana a la UNAL a la más lejana."""
    celdas = set()
    for rasgo in sectores["features"]:
        if rasgo["properties"].get("SCATIPO") != TIPO_URBANO or not rasgo.get("geometry"):
            continue
        sur, oeste, norte, este = caja(rasgo["geometry"])
        if zona and (norte < zona[0] or sur > zona[2] or este < zona[1] or oeste > zona[3]):
            continue
        for fila in range(math.floor(sur / CELDA), math.floor(norte / CELDA) + 1):
            for col in range(math.floor(oeste / CELDA), math.floor(este / CELDA) + 1):
                celdas.add((fila, col))
    if zona:
        celdas = {(f, c) for f, c in celdas
                  if (f + 1) * CELDA > zona[0] and f * CELDA < zona[2]
                  and (c + 1) * CELDA > zona[1] and c * CELDA < zona[3]}

    def distancia(celda):
        lat, lon = (celda[0] + 0.5) * CELDA, (celda[1] + 0.5) * CELDA
        return (lat - CENTRO_PILOTO[0]) ** 2 + (lon - CENTRO_PILOTO[1]) ** 2

    return sorted(celdas, key=distancia)


def compactar(respuesta):
    """Deja de cada vía solo lo que usa el proyecto."""
    vias = []
    for elemento in respuesta.get("elements", []):
        if elemento.get("type") != "way" or not elemento.get("geometry"):
            continue
        etiquetas = elemento.get("tags", {})
        puntos = []
        for punto in elemento["geometry"]:
            puntos.append(round(punto["lat"], 6))
            puntos.append(round(punto["lon"], 6))
        vias.append({
            "id": elemento["id"],
            "h": etiquetas.get("highway", ""),
            "t": {k: etiquetas[k] for k in ETIQUETAS if k in etiquetas},
            "n": elemento.get("nodes", []),
            "g": puntos,
        })
    return vias


def descargar_celda(fila, col, turno):
    sur, oeste = fila * CELDA, col * CELDA
    limites = f"{sur:.4f},{oeste:.4f},{sur + CELDA:.4f},{oeste + CELDA:.4f}"
    consulta = f'[out:json][timeout:170];way["highway"]({limites});out body geom qt;'
    pausa = 10
    for intento in range(12):
        servidor = OVERPASS[(turno + intento) % len(OVERPASS)]
        try:
            texto = pedir(servidor, datos={"data": consulta}, espera=200)
            respuesta = json.loads(texto)
            if "elements" not in respuesta:
                raise ValueError("respuesta sin elementos")
            if respuesta.get("remark", "").startswith("runtime error"):
                raise ValueError(respuesta["remark"][:80])
            return {
                "celda": [fila, col],
                "limites": [round(v, 4) for v in (sur, oeste, sur + CELDA, oeste + CELDA)],
                "fecha_osm": respuesta.get("osm3s", {}).get("timestamp_osm_base", ""),
                "vias": compactar(respuesta),
            }, (turno + intento) % len(OVERPASS)
        except (urllib.error.URLError, TimeoutError, OSError, ValueError) as error:
            nombre = urllib.parse.urlparse(servidor).netloc
            decir(f"      {nombre}: {str(error)[:70]}; se prueba otro servidor")
            if (intento + 1) % len(OVERPASS) == 0:
                decir(f"      todos los servidores están ocupados; espera de {pausa} s")
                time.sleep(pausa)
                pausa = min(pausa * 2, 120)
    raise RuntimeError("Overpass no respondió. Vuelva a ejecutar el script más tarde; la descarga se reanuda.")


def descargar_osm(sectores, zona, forzar):
    carpeta = CRUDOS / "osm"
    carpeta.mkdir(parents=True, exist_ok=True)
    celdas = celdas_urbanas(sectores, zona)
    decir(f"   {len(celdas)} celdas de {CELDA}° por descargar o verificar")
    turno = 0
    for i, (fila, col) in enumerate(celdas, 1):
        destino = carpeta / f"c_{fila}_{col}.json"
        if destino.exists() and not forzar:
            continue
        inicio = time.time()
        celda, turno = descargar_celda(fila, col, turno)
        temporal = destino.with_suffix(".tmp")
        temporal.write_text(json.dumps(celda, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
        temporal.replace(destino)
        decir(f"   [{i}/{len(celdas)}] celda {fila}_{col}: {len(celda['vias'])} vías "
              f"({time.time() - inicio:.0f} s)")
        time.sleep(2)
    return len(celdas)


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    opciones = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    opciones.add_argument("--zona", choices=["todo", "piloto"], default="todo",
                          help="todo: Bogotá urbana (por defecto); piloto: Teusaquillo y alrededores")
    opciones.add_argument("--forzar", action="store_true", help="vuelve a descargar lo que ya existe")
    opciones.add_argument("--sin-osm", action="store_true", help="no descarga las vías de OpenStreetMap")
    args = opciones.parse_args()

    decir("1/4 Sectores catastrales (Catastro Distrital)")
    sectores = descargar_capa(URL_SECTORES, "SCACODIGO,SCANOMBRE,SCATIPO", CRUDOS / "sectores.geojson", args.forzar)
    decir("2/4 Localidades (Catastro Distrital)")
    descargar_capa(URL_LOCALIDADES, "LOCCODIGO,LOCNOMBRE", CRUDOS / "localidades.geojson", args.forzar)
    decir("3/4 Leaflet y fuentes")
    try:
        descargar_leaflet(args.forzar)
    except Exception as error:  # la aplicación puede cargar Leaflet desde el CDN
        decir(f"   no se pudo descargar Leaflet ({error}); la aplicación usará el CDN")
    try:
        descargar_fuentes(args.forzar)
    except Exception as error:  # la aplicación puede cargar las fuentes desde el CDN
        decir(f"   no se pudieron descargar las fuentes ({error}); la aplicación usará el CDN")
    if args.sin_osm:
        decir("4/4 OpenStreetMap: omitido (--sin-osm)")
    else:
        decir("4/4 Vías de OpenStreetMap (puede tardar varios minutos; se puede interrumpir y reanudar)")
        descargar_osm(sectores, ZONA_PILOTO if args.zona == "piloto" else None, args.forzar)
    decir("Listo. Siguiente paso: python scripts/construir_datos.py")


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        decir("\nDescarga interrumpida. Al volver a ejecutar el script continúa donde quedó.")
        sys.exit(1)
    except Exception as error:
        decir(f"\nNo se pudo completar la descarga: {error}")
        sys.exit(2)
