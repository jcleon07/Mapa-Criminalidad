#!/usr/bin/env python3
"""Carga en Supabase las tablas del mapa (barrio, nodo_vial, segmento_vial, estadistica_hurto_barrio,
fuente_corte) y verifica que la base devuelva exactamente los mismos datos que publica el ETL.

  frontend/datos/sectores.json   ->  fuente_corte (catastro) + barrio
  frontend/datos/hurtos.json     ->  fuente_corte (dijin)    + estadistica_hurto_barrio
  frontend/datos/red/*.json      ->  fuente_corte (osm)      + nodo_vial + segmento_vial
  datos/red_osm.json (opcional)  ->  id_osm_nodo, id_osm_way y nombre_calle (lo escribe construir_datos.py)

Antes: ejecutar backend/sql/esquema_mapa.sql en el editor SQL de Supabase (una vez).
Cada carga reemplaza todo el contenido de esas tablas (no toca la tabla consulta).

Las claves se leen de variables de entorno, nunca de un archivo del repositorio:
    Windows (PowerShell):  $env:SUPABASE_URL="https://xxxx.supabase.co"; $env:SUPABASE_CLAVE_SECRETA="sb_secret_..."
    Linux / macOS:         export SUPABASE_URL=...  SUPABASE_CLAVE_SECRETA=...
Uso (desde la carpeta web/):
    python backend/etl/cargar_supabase.py              carga y verifica
    python backend/etl/cargar_supabase.py --verificar  solo verifica lo que ya está en la base

Solo usa la biblioteca estándar.
"""
import argparse
import json
import os
import sys
import time
import urllib.error
import urllib.request
from decimal import Decimal

from comun import DATOS, DATOS_WEB, decir, leer_config, leer_json, preparar_salida

AGENTE = "RutaSeguraBogota-Carga/1.0 (Universidad Nacional de Colombia)"
LOTES = {"barrios": 200, "nodos": 10000, "segmentos": 4000, "estadisticas": 10000}
CELDAS_POR_VERIFICACION = 8   # pocas por llamada: Supabase corta las consultas que tardan demasiado


class ErrorDeCarga(Exception):
    pass


class ClienteSupabase:
    """Llama funciones de la base (POST /rest/v1/rpc/<nombre>) con la clave secreta."""

    def __init__(self, url, clave, espera=180):
        if not url.startswith("https://") and "localhost" not in url and "127.0.0.1" not in url:
            raise ErrorDeCarga("SUPABASE_URL debe empezar con https://")
        self.base = f"{url.rstrip('/')}/rest/v1/rpc/"
        self.clave = clave
        self.espera = espera

    def rpc(self, nombre, argumentos=None):
        cuerpo = json.dumps(argumentos or {}, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
        peticion = urllib.request.Request(
            self.base + nombre, data=cuerpo, method="POST",
            headers={"apikey": self.clave, "Content-Type": "application/json", "Accept": "application/json",
                     "User-Agent": AGENTE})
        try:
            with urllib.request.urlopen(peticion, timeout=self.espera) as respuesta:
                texto = respuesta.read().decode("utf-8")
        except urllib.error.HTTPError as error:
            # El cuerpo del error de PostgREST explica qué falló (sin repetir la clave).
            detalle = error.read().decode("utf-8", "replace")[:400]
            raise ErrorDeCarga(f"{nombre}: Supabase respondió {error.code}. {detalle}") from None
        except (urllib.error.URLError, TimeoutError, OSError) as error:
            raise ErrorDeCarga(f"{nombre}: Supabase no responde ({type(error).__name__})") from None
        return json.loads(texto) if texto else None


# ---------------------------------------------------------------- lectura de los archivos del ETL

def clave_numerica(clave):
    fila, columna = clave.split("_")
    return int(fila), int(columna)


def leer_datos():
    sectores = leer_json(DATOS_WEB / "sectores.json")
    hurtos = leer_json(DATOS_WEB / "hurtos.json")
    indice = leer_json(DATOS_WEB / "red" / "indice.json")
    claves = sorted(indice["celdas"], key=clave_numerica)
    celdas = {clave: leer_json(DATOS_WEB / "red" / f"c_{clave}.json") for clave in claves}
    osm = None
    ruta_osm = DATOS / "red_osm.json"
    if ruta_osm.exists():
        osm = leer_json(ruta_osm)
        if len(osm.get("nodos", [])) != indice["nodos"] or len(osm.get("tramos", [])) != indice["tramos"]:
            decir("   aviso: datos/red_osm.json no corresponde a esta red (otra ejecución del ETL); se omiten los ids de OSM")
            osm = None
    return sectores, hurtos, indice, celdas, osm


# ---------------------------------------------------------------- filas para cada tabla

def filas_fuentes(sectores, hurtos, indice):
    detalle_catastro = {k: sectores[k] for k in ("descargado", "area_ciudad_m2", "localidades")}
    detalle_osm = {k: indice[k] for k in ("fuente", "fecha_osm", "construido", "celda_grados")}
    detalle_dijin = {k: v for k, v in hurtos.items() if k != "sectores"}
    return [
        {"id_fuente": 1, "nombre_fuente": "catastro", "descripcion": sectores["fuente"],
         "fecha_corte": sectores["descargado"][:10],
         "total_registros_cargados": len(sectores["sectores"]) + len(sectores["otros"]), "detalle": detalle_catastro},
        {"id_fuente": 2, "nombre_fuente": "osm", "descripcion": indice["fuente"],
         "fecha_corte": (indice.get("fecha_osm") or indice["construido"])[:10],
         "total_registros_cargados": indice["tramos"], "detalle": detalle_osm},
        {"id_fuente": 3, "nombre_fuente": "dijin", "descripcion": hurtos["fuente"],
         "fecha_corte": hurtos["ultima_fecha"],
         "total_registros_cargados": hurtos["resumen"]["registros_leidos"], "detalle": detalle_dijin},
    ]


def filas_barrios(sectores):
    filas = []
    for i, s in enumerate(sectores["sectores"]):
        poligonos = [[[[anillo[k], anillo[k + 1]] for k in range(0, len(anillo), 2)] for anillo in pol]
                     for pol in s["p"]]
        filas.append({"id_barrio": i, "codigo_barrio": s["c"], "nombre_barrio": s["n"], "codigo_localidad": s["l"],
                      "localidades_vecinas": s.get("v"), "urbano": True, "area_m2": s["a"], "radio_halo_m": s["r"],
                      "lon": s["x"], "lat": s["y"],
                      "poligono": {"type": "MultiPolygon", "coordinates": poligonos}})
    base = len(sectores["sectores"])
    for j, s in enumerate(sectores["otros"]):
        filas.append({"id_barrio": base + j, "codigo_barrio": s["c"], "nombre_barrio": s["n"], "codigo_localidad": s["l"],
                      "localidades_vecinas": s.get("v"), "urbano": False, "area_m2": None, "radio_halo_m": None,
                      "lon": None, "lat": None, "poligono": None})
    return filas


def coordenadas_globales(indice, celdas):
    """Latitud y longitud (en microgrados) de cada nodo por su número global."""
    lat = [0] * indice["nodos"]
    lon = [0] * indice["nodos"]
    for c in celdas.values():
        for i, (y, x) in enumerate(zip(c["y"], c["x"])):
            lat[c["b"] + i] = c["lat0"] + y
            lon[c["b"] + i] = c["lon0"] + x
    return lat, lon


def filas_nodos(celdas, lat, lon, osm):
    for clave, c in celdas.items():
        for i in range(len(c["y"])):
            n = c["b"] + i
            yield {"id_nodo": n, "id_osm_nodo": osm["nodos"][n] if osm else None,
                   "lon": lon[n] / 1e6, "lat": lat[n] / 1e6, "celda": clave}


def filas_segmentos(celdas, lat, lon, osm, velocidad_kmh):
    metros_por_segundo = Decimal(str(velocidad_kmh)) / Decimal("3.6")
    numero = 0
    for c in celdas.values():
        for j in range(len(c["u"])):
            u, v = c["b"] + c["u"][j], c["v"][j]
            puntos = [[lon[u] / 1e6, lat[u] / 1e6]]
            g = c["g"][j]
            if g:
                puntos += [[(c["lon0"] + g[k + 1]) / 1e6, (c["lat0"] + g[k]) / 1e6] for k in range(0, len(g), 2)]
            puntos.append([lon[v] / 1e6, lat[v] / 1e6])
            largo = Decimal(c["l"][j]) / 10
            via, nombre = (osm["tramos"][numero] if osm else (None, None))
            yield {"id_segmento": numero, "id_osm_way": via, "nombre_calle": nombre,
                   "longitud_metros": str(largo),
                   "tiempo_base_segundos": str((largo / metros_por_segundo).quantize(Decimal("0.1"))),
                   "linea": {"type": "LineString", "coordinates": puntos},
                   "id_barrio": c["s"][j] if c["s"][j] >= 0 else None,
                   "id_barrio_vecino": c["t"][j] if c["t"][j] >= 0 else None,
                   "id_nodo_origen": u, "id_nodo_destino": v}
            numero += 1


def filas_estadisticas(sectores, hurtos):
    id_de = {s["c"]: i for i, s in enumerate(sectores["sectores"])}
    id_de.update({s["c"]: len(sectores["sectores"]) + j for j, s in enumerate(sectores["otros"])})
    meses = hurtos["meses"]
    for codigo, series in hurtos["sectores"].items():
        if codigo not in id_de:
            raise ErrorDeCarga(f"hurtos.json tiene el sector {codigo}, que no está en sectores.json")
        for franja, serie in series.items():
            for k, conteo in enumerate(serie):
                if conteo:
                    yield {"id_barrio": id_de[codigo], "franja_horaria": franja, "mes": meses[k], "conteo_hechos": conteo}


# ---------------------------------------------------------------- carga y verificación

def en_lotes(filas, tamano):
    lote = []
    for fila in filas:
        lote.append(fila)
        if len(lote) == tamano:
            yield lote
            lote = []
    if lote:
        yield lote


def subir(cliente, funcion, filas, tamano, nombre):
    total, inicio = 0, time.time()
    for lote in en_lotes(filas, tamano):
        total += cliente.rpc(funcion, {"filas": lote})
        decir(f"      {nombre}: {total} filas ({time.time() - inicio:.0f} s)")
    return total


def cargar(cliente, sectores, hurtos, indice, celdas, osm, config):
    decir("1/6 Vaciando las tablas del mapa (no toca la tabla consulta)")
    cliente.rpc("vaciar_datos_mapa")
    decir("2/6 fuente_corte")
    subir(cliente, "cargar_fuentes", filas_fuentes(sectores, hurtos, indice), 10, "fuentes")
    decir("3/6 barrio")
    subir(cliente, "cargar_barrios", filas_barrios(sectores), LOTES["barrios"], "barrios")
    lat, lon = coordenadas_globales(indice, celdas)
    decir("4/6 nodo_vial")
    subir(cliente, "cargar_nodos", filas_nodos(celdas, lat, lon, osm), LOTES["nodos"], "nodos")
    decir("5/6 segmento_vial")
    subir(cliente, "cargar_segmentos", filas_segmentos(celdas, lat, lon, osm, config["velocidad_peatonal_kmh"]),
          LOTES["segmentos"], "segmentos")
    decir("6/6 estadistica_hurto_barrio")
    subir(cliente, "cargar_estadisticas", filas_estadisticas(sectores, hurtos), LOTES["estadisticas"], "estadísticas")


def diferencia(nombre, esperado, obtenido):
    """Primera diferencia entre dos documentos JSON, o None si son iguales."""
    if type(esperado) is not type(obtenido) and not (isinstance(esperado, (int, float)) and isinstance(obtenido, (int, float))):
        return f"{nombre}: tipo {type(esperado).__name__} en el archivo y {type(obtenido).__name__} en la base"
    if isinstance(esperado, dict):
        if set(esperado) != set(obtenido):
            return f"{nombre}: claves distintas ({sorted(set(esperado) ^ set(obtenido))[:5]})"
        for clave in esperado:
            d = diferencia(f"{nombre}.{clave}", esperado[clave], obtenido[clave])
            if d:
                return d
        return None
    if isinstance(esperado, list):
        if len(esperado) != len(obtenido):
            return f"{nombre}: {len(esperado)} elementos en el archivo y {len(obtenido)} en la base"
        for i, (a, b) in enumerate(zip(esperado, obtenido)):
            d = diferencia(f"{nombre}[{i}]", a, b)
            if d:
                return d
        return None
    return None if esperado == obtenido else f"{nombre}: {esperado!r} en el archivo y {obtenido!r} en la base"


def verificar(cliente, sectores, hurtos, indice, celdas):
    decir("Actualizando las estadísticas de las tablas (ANALYZE)")
    cliente.rpc("analizar_datos_mapa")
    decir("Verificación: la base debe devolver lo mismo que los archivos del ETL")
    errores = []
    for nombre, funcion, esperado in (("sectores.json", "datos_sectores", sectores),
                                      ("hurtos.json", "datos_hurtos", hurtos),
                                      ("red/indice.json", "red_indice", indice)):
        d = diferencia(nombre, esperado, cliente.rpc(funcion))
        decir(f"   {nombre}: {'igual' if not d else 'DISTINTO'}")
        if d:
            errores.append(d)
    claves = list(celdas)
    distintas = 0
    for k in range(0, len(claves), CELDAS_POR_VERIFICACION):
        grupo = claves[k:k + CELDAS_POR_VERIFICACION]
        obtenidas = cliente.rpc("red_celdas", {"claves": grupo}) or {}
        for clave in grupo:
            d = diferencia(f"c_{clave}.json", celdas[clave], obtenidas.get(clave))
            if d:
                distintas += 1
                if distintas <= 3:
                    errores.append(d)
    decir(f"   celdas de la red: {len(claves) - distintas} de {len(claves)} iguales")
    for error in errores:
        decir(f"   - {error}")
    return not errores and distintas == 0


def mostrar_espacio(cliente):
    espacio = cliente.rpc("espacio_datos_mapa") or {}
    total = sum(espacio.values())
    for tabla, bytes_ in sorted(espacio.items(), key=lambda par: -par[1]):
        decir(f"   {tabla}: {bytes_ / 1e6:.1f} MB")
    decir(f"   total: {total / 1e6:.1f} MB (el plan gratuito de Supabase incluye 500 MB por proyecto)")


def main():
    preparar_salida()
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--verificar", action="store_true", help="solo verificar, sin cargar")
    argumentos = parser.parse_args()
    url, clave = os.environ.get("SUPABASE_URL", ""), os.environ.get("SUPABASE_CLAVE_SECRETA", "")
    if not url or not clave:
        decir("Faltan las variables de entorno SUPABASE_URL y SUPABASE_CLAVE_SECRETA (ver el comienzo de este archivo).")
        return 1
    try:
        cliente = ClienteSupabase(url, clave)
        sectores, hurtos, indice, celdas, osm = leer_datos()
        decir(f"Datos del ETL: {len(sectores['sectores'])} sectores urbanos, {len(hurtos['sectores'])} con hurtos, "
              f"{indice['nodos']} nodos y {indice['tramos']} tramos en {len(celdas)} celdas"
              f"{'; con ids de OpenStreetMap' if osm else ''}")
        inicio = time.time()
        if not argumentos.verificar:
            cargar(cliente, sectores, hurtos, indice, celdas, osm, leer_config())
            decir(f"Carga terminada en {time.time() - inicio:.0f} s")
        correcto = verificar(cliente, sectores, hurtos, indice, celdas)
        decir("Espacio ocupado")
        mostrar_espacio(cliente)
    except ErrorDeCarga as error:
        decir(f"Error: {error}")
        return 1
    decir("Listo: la base tiene los mismos datos que los archivos." if correcto else
          "La verificación encontró diferencias: no active la lectura desde la base hasta corregirlas.")
    return 0 if correcto else 2


if __name__ == "__main__":
    sys.exit(main())
