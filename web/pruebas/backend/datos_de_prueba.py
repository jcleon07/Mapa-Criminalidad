"""Genera una ciudad pequeña de mentira para probar los scripts de datos y la aplicación.

Crea, en la carpeta indicada, los mismos archivos crudos que descarga scripts/descargar_datos.py:
una rejilla de sectores catastrales, cuatro localidades y una malla de calles con el formato de
OpenStreetMap, además de una fuente de hurtos en CSV (otro formato que la base DIJIN, HU_02a).
Nada de esto son datos reales.
"""
import csv
import json
from pathlib import Path

SUR, OESTE = 4.60, -74.12
LADO_SECTOR = 0.008          # unos 890 m
FILAS, COLUMNAS = 12, 10
PASO_CALLE = 0.001           # una calle cada 110 m
HUECO = (4.640, -74.088, 4.644, -74.084)   # manzana grande sin calles (sur, oeste, norte, este)


def nombre_sector(fila, col):
    return f"BARRIO {fila + 1} {chr(65 + col)}"


def localidad(fila, col):
    return f"{1 + (fila >= FILAS // 2) * 2 + (col >= COLUMNAS // 2):02d}"


def cuadro(sur, oeste, norte, este):
    return [[[oeste, sur], [este, sur], [este, norte], [oeste, norte], [oeste, sur]]]


def crear(raiz, nombres=None):
    """`nombres`: lista opcional de (nombre, localidad) para los sectores, en vez de BARRIO n X."""
    raiz = Path(raiz)
    crudos = raiz / "datos" / "crudos"
    (crudos / "osm").mkdir(parents=True, exist_ok=True)

    sectores = []
    for fila in range(FILAS):
        for col in range(COLUMNAS):
            k = fila * COLUMNAS + col
            sur, oeste = SUR + fila * LADO_SECTOR, OESTE + col * LADO_SECTOR
            sectores.append({
                "type": "Feature",
                "geometry": {"type": "Polygon", "coordinates": cuadro(sur, oeste, sur + LADO_SECTOR, oeste + LADO_SECTOR)},
                "properties": {"SCACODIGO": f"{9000 + k:06d}", "SCATIPO": 0,
                               "SCANOMBRE": nombres[k][0] if nombres else nombre_sector(fila, col)},
            })
    # Un sector rural al norte: no forma parte del perímetro urbano.
    norte = SUR + FILAS * LADO_SECTOR
    sectores.append({"type": "Feature", "properties": {"SCACODIGO": "109999", "SCATIPO": 1, "SCANOMBRE": "VEREDA DE PRUEBA"},
                     "geometry": {"type": "Polygon", "coordinates": cuadro(norte, OESTE, norte + 0.02, OESTE + 0.04)}})
    (crudos / "sectores.geojson").write_text(json.dumps(
        {"type": "FeatureCollection", "features": sectores, "descargado": "2026-01-01T00:00:00+00:00"}), encoding="utf-8")

    medio_lat, medio_lon = SUR + FILAS // 2 * LADO_SECTOR, OESTE + COLUMNAS // 2 * LADO_SECTOR
    este, tope = OESTE + COLUMNAS * LADO_SECTOR, SUR + FILAS * LADO_SECTOR
    cuadrantes = {"01": (SUR, OESTE, medio_lat, medio_lon), "02": (SUR, medio_lon, medio_lat, este),
                  "03": (medio_lat, OESTE, tope, medio_lon), "04": (medio_lat, medio_lon, tope, este)}
    (crudos / "localidades.geojson").write_text(json.dumps({"type": "FeatureCollection", "features": [
        {"type": "Feature", "properties": {"LOCCODIGO": codigo, "LOCNOMBRE": f"LOCALIDAD {codigo}"},
         "geometry": {"type": "Polygon", "coordinates": cuadro(*limites)}} for codigo, limites in cuadrantes.items()]}),
        encoding="utf-8")

    # Malla de calles: cada calle es una vía con un nodo en cada cruce.
    n_lat = round(FILAS * LADO_SECTOR / PASO_CALLE) + 1
    n_lon = round(COLUMNAS * LADO_SECTOR / PASO_CALLE) + 1
    nodo = lambda i, j: 1_000_000 + i * 1000 + j
    punto = lambda i, j: (round(SUR + i * PASO_CALLE, 6), round(OESTE + j * PASO_CALLE, 6))
    en_hueco = lambda lat, lon: HUECO[0] < lat < HUECO[2] and HUECO[1] < lon < HUECO[3]

    def via(identificador, celdas, tipo="residential", etiquetas=None):
        nodos, geometria = [], []
        for i, j in celdas:
            lat, lon = punto(i, j)
            nodos.append(nodo(i, j))
            geometria += [lat, lon]
        return {"id": identificador, "h": tipo, "t": etiquetas or {}, "n": nodos, "g": geometria}

    vias, siguiente = [], 1
    for i in range(n_lat):          # calles (oeste-este)
        tramo = []
        for j in range(n_lon):
            if en_hueco(*punto(i, j)):
                if len(tramo) > 1:
                    vias.append(via(siguiente, tramo)); siguiente += 1
                tramo = []
            else:
                tramo.append((i, j))
        if len(tramo) > 1:
            vias.append(via(siguiente, tramo)); siguiente += 1
    for j in range(n_lon):          # carreras (sur-norte)
        tramo = []
        for i in range(n_lat):
            if en_hueco(*punto(i, j)):
                if len(tramo) > 1:
                    vias.append(via(siguiente, tramo)); siguiente += 1
                tramo = []
            else:
                tramo.append((i, j))
        if len(tramo) > 1:
            vias.append(via(siguiente, tramo)); siguiente += 1
    # Vías que la red peatonal debe descartar, y una isla sin conexión con el resto.
    vias.append({"id": 900001, "h": "motorway", "t": {}, "n": [5, 6], "g": [4.61, -74.13, 4.69, -74.13]})
    vias.append({"id": 900002, "h": "service", "t": {"access": "private"}, "n": [7, 8], "g": [4.6005, -74.1195, 4.6005, -74.1185]})
    vias.append({"id": 900003, "h": "footway", "t": {}, "n": [9, 10, 11], "g": [4.6421, -74.0862, 4.6421, -74.0858, 4.6419, -74.0858]})
    (crudos / "osm" / "c_92_-1483.json").write_text(json.dumps(
        {"celda": [92, -1483], "limites": [4.6, -74.15, 4.65, -74.1], "fecha_osm": "2026-01-01T00:00:00Z", "vias": vias}),
        encoding="utf-8")
    return {"sectores": FILAS * COLUMNAS, "vias": len(vias)}


def crear_fuente_csv(ruta):
    """Fuente de prueba con un formato distinto al de la DIJIN. Devuelve el total de casos."""
    filas = [
        # fecha, hora, barrio, cantidad
        ("2021-01-15", "08:30", "BARRIO 6 E E-3", 30),      # día
        ("2021-02-10", "20:15", "BARRIO 6 E E-3", 10),      # noche
        ("2021-02-11", "23:50", "EL BARRIO 6 F ETAPA E-4", 20),   # artículo y palabra genérica: nombre aproximado
        ("2021-03-01", "05:59", "BARRIO 7 E E-3", 8),       # noche (antes de las 06:00)
        ("2021-03-02", "06:00", "BARRIO 7 E E-3", 4),       # día
        ("2021-03-03", "12:00", "BARRIO 1 A E-1", 6),
        ("2021-03-04", "12:00", "BARRIO 1 A E-4", 5),       # mismo nombre, localidad lejana: sin cruce
        ("2021-03-05", "12:00", "ZONA INEXISTENTE E-2", 7), # sin cruce
        ("2021-03-06", "12:00", "CENTRO", 3),               # solo nombra una zona
        ("2021-03-07", "12:00", "", 2),                     # sin barrio: excluido
        ("", "12:00", "BARRIO 2 B E-1", 1),                 # sin fecha: excluido
    ]
    with open(ruta, "w", newline="", encoding="utf-8") as archivo:
        escritor = csv.writer(archivo)
        escritor.writerow(["fecha", "hora", "barrio", "cantidad", "fuente"])
        for fila in filas:
            escritor.writerow([*fila, "PRUEBA"])
    return sum(f[3] for f in filas)


if __name__ == "__main__":
    import sys
    print(crear(sys.argv[1]))
