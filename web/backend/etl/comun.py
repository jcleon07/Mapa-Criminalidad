"""Utilidades compartidas por los scripts de datos (ETL): rutas, configuración y geometría plana.

Rutas:
  DATOS_WEB  frontend/datos   lo que genera el ETL y lee la web (se publica)
  DATOS      datos            uso interno del ETL: equivalencias.csv, reporte_carga.json
  CRUDOS     datos/crudos     descargas originales (no se suben a git)
"""
import json
import math
import os
import sys
import unicodedata
from pathlib import Path

# La variable RUTA_SEGURA_RAIZ permite a las pruebas trabajar sobre una carpeta temporal.
RAIZ = Path(os.environ.get("RUTA_SEGURA_RAIZ") or Path(__file__).resolve().parents[2])
FRONTEND = RAIZ / "frontend"
DATOS_WEB = FRONTEND / "datos"
DATOS = RAIZ / "datos"
CRUDOS = DATOS / "crudos"

# Proyección local: a la latitud de Bogotá un grado mide casi lo mismo en toda la ciudad.
LAT_REF = 4.65
KX = 111320.0 * math.cos(math.radians(LAT_REF))   # metros por grado de longitud
KY = 110574.0                                      # metros por grado de latitud


def decir(texto=""):
    print(texto, flush=True)


def preparar_salida():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")


def leer_config():
    config = json.loads((FRONTEND / "config.json").read_text(encoding="utf-8"))
    return {k: v for k, v in config.items() if not k.startswith("_")}


def leer_json(ruta):
    return json.loads(Path(ruta).read_text(encoding="utf-8"))


def escribir_json(ruta, datos):
    ruta = Path(ruta)
    ruta.parent.mkdir(parents=True, exist_ok=True)
    temporal = ruta.with_name(ruta.name + ".tmp")
    temporal.write_text(json.dumps(datos, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    temporal.replace(ruta)


def sin_tildes(texto):
    plano = unicodedata.normalize("NFD", texto)
    return "".join(c for c in plano if unicodedata.category(c) != "Mn")


# ---------------------------------------------------------------- geometría

def distancia_m(lat1, lon1, lat2, lon2):
    return math.hypot((lon2 - lon1) * KX, (lat2 - lat1) * KY)


def poligonos(geometria):
    """Lista de polígonos (cada uno, lista de anillos de [lon, lat]) de una geometría GeoJSON."""
    if not geometria:
        return []
    if geometria["type"] == "Polygon":
        return [geometria["coordinates"]]
    if geometria["type"] == "MultiPolygon":
        return geometria["coordinates"]
    return []


def _anillo(anillo):
    """Área con signo (grados²) y suma de momentos de un anillo."""
    area = mx = my = 0.0
    n = len(anillo)
    for i in range(n):
        x1, y1 = anillo[i][0], anillo[i][1]
        x2, y2 = anillo[(i + 1) % n][0], anillo[(i + 1) % n][1]
        f = x1 * y2 - x2 * y1
        area += f
        mx += (x1 + x2) * f
        my += (y1 + y2) * f
    return area / 2.0, mx, my


def area_y_centroide(pols):
    """Área en m² (exterior menos huecos) y centroide [lon, lat] de una lista de polígonos."""
    total = cx = cy = 0.0
    for pol in pols:
        for i, anillo in enumerate(pol):
            area, mx, my = _anillo(anillo)
            if area == 0:
                continue
            signo = 1.0 if i == 0 else -1.0
            peso = signo * abs(area)
            total += peso
            cx += peso * (mx / (6.0 * area))
            cy += peso * (my / (6.0 * area))
    if total <= 0:
        return 0.0, None
    return total * KX * KY, [cx / total, cy / total]


def dentro_de_anillo(x, y, anillo):
    dentro = False
    j = len(anillo) - 1
    for i in range(len(anillo)):
        xi, yi = anillo[i][0], anillo[i][1]
        xj, yj = anillo[j][0], anillo[j][1]
        if (yi > y) != (yj > y) and x < (xj - xi) * (y - yi) / (yj - yi) + xi:
            dentro = not dentro
        j = i
    return dentro


def dentro_de_poligonos(x, y, pols):
    """True si (lon, lat) cae en algún polígono (regla par-impar: los huecos quedan fuera)."""
    for pol in pols:
        cruces = False
        for anillo in pol:
            if dentro_de_anillo(x, y, anillo):
                cruces = not cruces
        if cruces:
            return True
    return False


def caja(pols):
    """(oeste, sur, este, norte) de una lista de polígonos."""
    xs = [p[0] for pol in pols for anillo in pol for p in anillo]
    ys = [p[1] for pol in pols for anillo in pol for p in anillo]
    return min(xs), min(ys), max(xs), max(ys)


def distancia_a_segmento_m(x, y, x1, y1, x2, y2):
    """Distancia en metros de (lon, lat) al segmento (lon1, lat1)-(lon2, lat2)."""
    px, py = (x - x1) * KX, (y - y1) * KY
    dx, dy = (x2 - x1) * KX, (y2 - y1) * KY
    largo2 = dx * dx + dy * dy
    t = 0.0 if largo2 == 0 else max(0.0, min(1.0, (px * dx + py * dy) / largo2))
    return math.hypot(px - t * dx, py - t * dy)
