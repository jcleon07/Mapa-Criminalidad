#!/usr/bin/env python3
"""Convierte los datos crudos descargados en los archivos que lee la aplicación.

  datos/crudos/sectores.geojson + localidades.geojson  ->  frontend/datos/sectores.json
  datos/crudos/osm/c_*.json                             ->  frontend/datos/red/indice.json + c_*.json
                                                            + datos/red_osm.json (ids de OSM, para la base)

La red peatonal implementa el enabler HU_02d: cada tramo guarda el sector que
contiene su punto medio y, si ese punto está sobre un límite entre sectores, también
el sector vecino (la aplicación toma el mayor de los dos R). Un tramo fuera de todo
sector queda sin sector y la aplicación le asigna R = 1.

Solo usa la biblioteca estándar. Uso:
    python backend/etl/construir_datos.py
"""
import math
import sys
import time
from collections import defaultdict
from datetime import date

from comun import (CRUDOS, DATOS, DATOS_WEB, KX, KY, area_y_centroide, caja, decir, dentro_de_poligonos,
                   distancia_a_segmento_m, distancia_m, escribir_json, leer_config, leer_json,
                   poligonos, preparar_salida)

# Vías por las que no camina un peatón.
NO_PEATONAL = {
    "motorway", "motorway_link", "construction", "proposed", "planned", "abandoned", "razed",
    "raceway", "bus_guideway", "busway", "corridor", "elevator", "escalator", "platform",
    "bus_stop", "rest_area", "services", "ladder", "no", "emergency_bay",
}
SOLO_A_PIE = {"footway", "path", "pedestrian", "steps", "living_street", "track"}
PIE_PERMITIDO = {"yes", "designated", "permissive", "official"}
SERVICIO_PRIVADO = {"private", "driveway", "parking_aisle"}


# ---------------------------------------------------------------- sectores

def localidades_vecinas(pols, centro, localidad_de, metros=250, muestras=24):
    """Localidades que quedan a `metros` o menos del borde del sector (para barrios de borde)."""
    vecinas = set()
    for pol in pols:
        exterior = pol[0]
        paso = max(1, len(exterior) // muestras)
        for x, y in (punto[:2] for punto in exterior[::paso]):
            dx, dy = (x - centro[0]) * KX, (y - centro[1]) * KY
            largo = math.hypot(dx, dy) or 1.0
            vecinas.add(localidad_de(x + dx / largo * metros / KX, y + dy / largo * metros / KY))
    return vecinas


def construir_sectores(config):
    capa = leer_json(CRUDOS / "sectores.geojson")
    localidades = []
    ruta_loc = CRUDOS / "localidades.geojson"
    if ruta_loc.exists():
        for rasgo in leer_json(ruta_loc)["features"]:
            pols = poligonos(rasgo.get("geometry"))
            if pols:
                propiedades = rasgo["properties"]
                localidades.append((str(propiedades.get("LOCCODIGO", "")).zfill(2),
                                    propiedades.get("LOCNOMBRE", ""), pols, caja(pols)))

    def localidad_de(x, y):
        for codigo, _, pols, (oeste, sur, este, norte) in localidades:
            if oeste <= x <= este and sur <= y <= norte and dentro_de_poligonos(x, y, pols):
                return codigo
        return ""

    urbanos_tipo = set(config["tipos_sector_urbano"])
    urbanos, otros = [], []
    for rasgo in capa["features"]:
        propiedades = rasgo["properties"]
        pols = poligonos(rasgo.get("geometry"))
        area, centro = area_y_centroide(pols)
        if not pols or centro is None:
            continue
        registro = {
            "c": str(propiedades.get("SCACODIGO", "")).strip(),
            "n": " ".join(str(propiedades.get("SCANOMBRE", "")).split()),
            "l": localidad_de(centro[0], centro[1]),
        }
        vecinas = localidades_vecinas(pols, centro, localidad_de) - {registro["l"], ""}
        if vecinas:
            registro["v"] = sorted(vecinas)
        if propiedades.get("SCATIPO") in urbanos_tipo:
            registro.update({
                "x": round(centro[0], 6), "y": round(centro[1], 6),
                "a": round(area), "r": round(math.sqrt(area / math.pi)),
                "p": [[[round(v, 5) for punto in anillo for v in punto[:2]] for anillo in pol] for pol in pols],
            })
            urbanos.append(registro)
        else:
            otros.append(registro)
    urbanos.sort(key=lambda s: s["c"])
    otros.sort(key=lambda s: s["c"])
    salida = {
        "fuente": "Sector Catastral. Unidad Administrativa Especial de Catastro Distrital (UAECD)",
        "descargado": capa.get("descargado", ""),
        "area_ciudad_m2": sum(s["a"] for s in urbanos),
        "localidades": {codigo: nombre for codigo, nombre, _, _ in sorted(localidades)},
        "sectores": urbanos,
        "otros": otros,
    }
    escribir_json(DATOS_WEB / "sectores.json", salida)
    decir(f"   {len(urbanos)} sectores urbanos ({salida['area_ciudad_m2'] / 1e6:.1f} km²) y "
          f"{len(otros)} fuera del perímetro urbano -> frontend/datos/sectores.json")
    return salida


# ---------------------------------------------------------------- red peatonal

def transitable(via):
    tipo, etiquetas = via["h"], via["t"]
    if not tipo or tipo in NO_PEATONAL:
        return False
    if etiquetas.get("area") == "yes" or etiquetas.get("indoor") == "yes":
        return False
    pie = etiquetas.get("foot")
    if pie in ("no", "private", "use_sidepath"):
        return False
    permitido = pie in PIE_PERMITIDO
    if tipo == "cycleway" and not permitido:
        return False
    if etiquetas.get("access") in ("no", "private") and not permitido:
        return False
    if etiquetas.get("service") in SERVICIO_PRIVADO and not permitido:
        return False
    if etiquetas.get("tunnel") == "yes" and tipo not in SOLO_A_PIE and not permitido:
        return False      # deprimidos vehiculares
    return True


def leer_vias():
    vias, fechas = {}, []
    archivos = sorted((CRUDOS / "osm").glob("c_*.json"))
    for archivo in archivos:
        celda = leer_json(archivo)
        if celda.get("fecha_osm"):
            fechas.append(celda["fecha_osm"])
        for via in celda["vias"]:
            if via["id"] not in vias and len(via["n"]) >= 2 and len(via["n"]) * 2 == len(via["g"]):
                vias[via["id"]] = via
    return vias, len(archivos), (max(fechas) if fechas else "")


class IndiceSectores:
    """Rejillas para saber rápido en qué sector cae un punto y qué límites tiene cerca."""

    PASO = 0.004      # rejilla de cajas de sectores (unos 440 m)
    PASO_SEG = 0.0008  # rejilla de segmentos de límite (unos 88 m)

    def __init__(self, sectores, tolerancia_m):
        self.tolerancia = tolerancia_m
        self.pols = []
        self.cajas = defaultdict(list)
        self.segmentos = defaultdict(list)
        for i, sector in enumerate(sectores):
            pols = [[[(anillo[k], anillo[k + 1]) for k in range(0, len(anillo), 2)] for anillo in pol]
                    for pol in sector["p"]]
            self.pols.append(pols)
            oeste, sur, este, norte = caja(pols)
            for cx in range(int(oeste // self.PASO), int(este // self.PASO) + 1):
                for cy in range(int(sur // self.PASO), int(norte // self.PASO) + 1):
                    self.cajas[(cx, cy)].append(i)
            for pol in pols:
                for anillo in pol:
                    for k in range(len(anillo)):
                        x1, y1 = anillo[k]
                        x2, y2 = anillo[(k + 1) % len(anillo)]
                        for cx in range(int(min(x1, x2) // self.PASO_SEG), int(max(x1, x2) // self.PASO_SEG) + 1):
                            for cy in range(int(min(y1, y2) // self.PASO_SEG), int(max(y1, y2) // self.PASO_SEG) + 1):
                                self.segmentos[(cx, cy)].append((i, x1, y1, x2, y2))

    def sectores_de(self, x, y):
        """(sector que contiene el punto, sector vecino si el punto está sobre un límite); -1 si no hay."""
        dentro = -1
        for i in self.cajas.get((int(x // self.PASO), int(y // self.PASO)), ()):
            if dentro_de_poligonos(x, y, self.pols[i]):
                dentro = i
                break
        cercanos = {}
        cx, cy = int(x // self.PASO_SEG), int(y // self.PASO_SEG)
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                for i, x1, y1, x2, y2 in self.segmentos.get((cx + dx, cy + dy), ()):
                    if i == dentro:
                        continue
                    d = distancia_a_segmento_m(x, y, x1, y1, x2, y2)
                    if d <= self.tolerancia and d < cercanos.get(i, math.inf):
                        cercanos[i] = d
        vecinos = sorted(cercanos, key=cercanos.get)
        if dentro < 0:
            return (vecinos[0] if vecinos else -1), (vecinos[1] if len(vecinos) > 1 else -1)
        return dentro, (vecinos[0] if vecinos else -1)


def punto_medio(puntos, largo):
    """Punto a mitad de camino de una polilínea [(lat, lon), ...]."""
    mitad, recorrido = largo / 2.0, 0.0
    for (lat1, lon1), (lat2, lon2) in zip(puntos, puntos[1:]):
        tramo = distancia_m(lat1, lon1, lat2, lon2)
        if recorrido + tramo >= mitad and tramo > 0:
            t = (mitad - recorrido) / tramo
            return lat1 + t * (lat2 - lat1), lon1 + t * (lon2 - lon1)
        recorrido += tramo
    return puntos[-1]


def construir_tramos(vias, largo_maximo):
    """Parte las vías peatonales en tramos entre cruces (y en trozos de largo acotado)."""
    usos = defaultdict(int)
    for via in vias:
        nodos = via["n"]
        for nodo in nodos:
            usos[nodo] += 1
        usos[nodos[0]] += 1
        usos[nodos[-1]] += 1
    coordenadas, tramos = {}, []
    for via in vias:
        nodos, g = via["n"], via["g"]
        puntos = [(g[2 * i], g[2 * i + 1]) for i in range(len(nodos))]
        inicio, largo = 0, 0.0
        for i in range(1, len(nodos)):
            largo += distancia_m(puntos[i - 1][0], puntos[i - 1][1], puntos[i][0], puntos[i][1])
            ultimo = i == len(nodos) - 1
            if ultimo or usos[nodos[i]] >= 2 or largo >= largo_maximo:
                if nodos[inicio] != nodos[i] and largo > 0:
                    coordenadas[nodos[inicio]] = puntos[inicio]
                    coordenadas[nodos[i]] = puntos[i]
                    tramos.append((nodos[inicio], nodos[i], largo, puntos[inicio:i + 1],
                                   via["id"], via["t"].get("name")))
                inicio, largo = i, 0.0
    return coordenadas, tramos


def componentes_grandes(tramos, minimo):
    """Conserva la componente conexa mayor y las que tengan al menos `minimo` nodos."""
    padre = {}

    def raiz(a):
        while padre.setdefault(a, a) != a:
            padre[a] = padre[padre[a]]
            a = padre[a]
        return a

    for u, v, *_ in tramos:
        ru, rv = raiz(u), raiz(v)
        if ru != rv:
            padre[ru] = rv
    tamanos = defaultdict(int)
    for nodo in list(padre):
        tamanos[raiz(nodo)] += 1
    if not tamanos:
        return [], 0
    mayor = max(tamanos.values())
    validas = {r for r, n in tamanos.items() if n >= minimo or n == mayor}
    conservados = [t for t in tramos if raiz(t[0]) in validas]
    return conservados, len(tramos) - len(conservados)


def construir_red(config, sectores):
    vias, n_archivos, fecha_osm = leer_vias()
    if not vias:
        decir("   no hay celdas de OpenStreetMap en datos/crudos/osm; se omite la red peatonal")
        return None
    peatonales = [v for v in vias.values() if transitable(v)]
    decir(f"   {len(vias)} vías en {n_archivos} celdas descargadas; {len(peatonales)} transitables a pie")
    coordenadas, tramos = construir_tramos(peatonales, config["largo_maximo_tramo_m"])
    tramos, descartados = componentes_grandes(tramos, config["componente_minimo_nodos"])
    decir(f"   {len(tramos)} tramos ({descartados} descartados por estar en islas sin conexión)")

    paso = config["celda_red_grados"]

    def celda_de(nodo):
        lat, lon = coordenadas[nodo]
        return int(lat // paso), int(lon // paso)

    usados = sorted({n for t in tramos for n in t[:2]}, key=lambda n: (celda_de(n), n))
    numero = {nodo: i for i, nodo in enumerate(usados)}
    celdas = defaultdict(lambda: {"nodos": [], "tramos": []})
    for nodo in usados:
        celdas[celda_de(nodo)]["nodos"].append(nodo)

    indice_sectores = IndiceSectores(sectores["sectores"], config["tolerancia_limite_m"])
    sin_sector = en_limite = 0
    inicio = time.time()
    for k, (u, v, largo, puntos, via, nombre) in enumerate(tramos):
        if k and k % 100000 == 0:
            decir(f"      {k} tramos con sector asignado ({time.time() - inicio:.0f} s)")
        lat, lon = punto_medio(puntos, largo)
        s1, s2 = indice_sectores.sectores_de(lon, lat)
        sin_sector += s1 < 0
        en_limite += s2 >= 0
        celdas[celda_de(u)]["tramos"].append((u, v, largo, puntos, s1, s2, via, nombre))

    carpeta = DATOS_WEB / "red"
    carpeta.mkdir(parents=True, exist_ok=True)
    for viejo in carpeta.glob("c_*.json"):
        viejo.unlink()
    resumen = {}
    ids_tramos = []
    for (fila, col), contenido in sorted(celdas.items()):
        lat0, lon0 = round(fila * paso * 1e6), round(col * paso * 1e6)
        base = numero[contenido["nodos"][0]]
        archivo = {
            "b": base, "lat0": lat0, "lon0": lon0,
            "y": [round(coordenadas[n][0] * 1e6) - lat0 for n in contenido["nodos"]],
            "x": [round(coordenadas[n][1] * 1e6) - lon0 for n in contenido["nodos"]],
            "u": [], "v": [], "l": [], "s": [], "t": [], "g": [],
        }
        for u, v, largo, puntos, s1, s2, via, nombre in contenido["tramos"]:
            ids_tramos.append([via, nombre])
            archivo["u"].append(numero[u] - base)
            archivo["v"].append(numero[v])
            archivo["l"].append(round(largo * 10))
            archivo["s"].append(s1)
            archivo["t"].append(s2)
            intermedios = puntos[1:-1]
            archivo["g"].append([c for lat, lon in intermedios
                                 for c in (round(lat * 1e6) - lat0, round(lon * 1e6) - lon0)] if intermedios else 0)
        escribir_json(carpeta / f"c_{fila}_{col}.json", archivo)
        resumen[f"{fila}_{col}"] = [base, len(contenido["nodos"]), len(contenido["tramos"])]
    indice = {
        "fuente": "© OpenStreetMap contributors (ODbL), consultado con Overpass API",
        "fecha_osm": fecha_osm, "construido": date.today().isoformat(),
        "celda_grados": paso, "nodos": len(usados), "tramos": len(tramos),
        "tramos_sin_sector": int(sin_sector), "tramos_en_limite": int(en_limite),
        "sectores": len(sectores["sectores"]), "celdas": resumen,
    }
    escribir_json(carpeta / "indice.json", indice)
    # Ids de OpenStreetMap de cada nodo y tramo, en el orden de los archivos de la red. La web no los
    # necesita; los usa backend/etl/cargar_supabase.py para llenar id_osm_nodo, id_osm_way y nombre_calle.
    escribir_json(DATOS / "red_osm.json", {"nodos": usados, "tramos": ids_tramos})
    decir(f"   {len(usados)} nodos y {len(tramos)} tramos en {len(resumen)} celdas -> frontend/datos/red/")
    decir(f"   tramos sin sector (R = 1): {sin_sector}; tramos sobre un límite entre sectores: {en_limite}")
    return indice


def main():
    preparar_salida()
    config = leer_config()
    if not (CRUDOS / "sectores.geojson").exists():
        decir("Falta datos/crudos/sectores.geojson. Ejecute primero: python backend/etl/descargar_datos.py")
        return 1
    decir("1/2 Sectores catastrales")
    sectores = construir_sectores(config)
    decir("2/2 Red peatonal (HU_02d)")
    construir_red(config, sectores)
    decir("Listo. Siguiente paso: python backend/etl/cargar_hurtos.py")
    return 0


if __name__ == "__main__":
    sys.exit(main())
