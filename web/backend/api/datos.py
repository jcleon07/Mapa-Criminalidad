"""Datos del mapa que la API entrega a la web: sectores, hurtos y red peatonal.

Dos fuentes con la misma interfaz y el mismo formato de salida (el de los archivos de frontend/datos/):
  FuenteSupabase  lee las tablas del modelo del Hito 2 con las funciones de backend/sql/esquema_mapa.sql
  FuenteArchivos  lee los archivos que publica el ETL (modo local y pruebas)

DatosEnCache guarda en memoria lo ya leído: los datos solo cambian cuando se vuelve a correr el ETL y la
carga, así que cada documento y cada celda se piden a la base una vez cada `vigencia` segundos.
"""
import gzip
import json
import re
import sys
import threading
import time
import urllib.error
import urllib.request

from .configuracion import FRONTEND

DOCUMENTOS = {"sectores": ("datos_sectores", "sectores.json"),
              "hurtos": ("datos_hurtos", "hurtos.json"),
              "indice": ("red_indice", "red/indice.json")}
CLAVE_CELDA = re.compile(r"^-?[0-9]{1,5}_-?[0-9]{1,6}$")
MAXIMO_CELDAS = 250   # la ciudad entera tiene 215 celdas
CELDAS_POR_LLAMADA = 8   # a la base, para no llegar al tiempo máximo por consulta de Supabase


class ErrorDeDatos(Exception):
    """No se pudieron leer los datos. El mensaje solo dice qué falló, nunca la clave."""


def compacto(valor):
    return json.dumps(valor, ensure_ascii=False, separators=(",", ":")).encode("utf-8")


class FuenteArchivos:
    nombre = "archivos"

    def __init__(self, carpeta=FRONTEND / "datos"):
        self.carpeta = carpeta

    def documento(self, nombre):
        try:
            return (self.carpeta / DOCUMENTOS[nombre][1]).read_bytes()
        except OSError as error:
            raise ErrorDeDatos(f"archivo de {nombre}: {type(error).__name__}") from None

    def celdas(self, claves):
        resultado = {}
        for clave in claves:
            ruta = self.carpeta / "red" / f"c_{clave}.json"
            if ruta.exists():
                resultado[clave] = ruta.read_bytes()
        return resultado


class FuenteSupabase:
    """Llama las funciones de la base con la API REST de Supabase (POST /rest/v1/rpc/<función>)."""
    nombre = "supabase"
    AGENTE = "RutaSeguraBogota-API/1.0 (Universidad Nacional de Colombia)"

    def __init__(self, url, clave, espera=20.0):
        self.base = f"{url.rstrip('/')}/rest/v1/rpc/"
        self.clave = clave
        self.espera = espera

    def rpc(self, funcion, argumentos=None):
        peticion = urllib.request.Request(
            self.base + funcion, data=compacto(argumentos or {}), method="POST",
            headers={"apikey": self.clave, "Content-Type": "application/json", "Accept": "application/json",
                     "User-Agent": self.AGENTE})
        try:
            with urllib.request.urlopen(peticion, timeout=self.espera) as respuesta:
                return json.loads(respuesta.read().decode("utf-8"))
        except urllib.error.HTTPError as error:
            raise ErrorDeDatos(f"Supabase respondió {error.code} en {funcion}") from None
        except (urllib.error.URLError, TimeoutError, OSError, ValueError) as error:
            raise ErrorDeDatos(f"Supabase no responde en {funcion} ({type(error).__name__})") from None

    def documento(self, nombre):
        valor = self.rpc(DOCUMENTOS[nombre][0])
        if not isinstance(valor, dict):
            raise ErrorDeDatos(f"la base no tiene datos de {nombre}; ¿se ejecutó cargar_supabase.py?")
        return compacto(valor)

    def celdas(self, claves):
        claves = list(claves)
        resultado = {}
        for k in range(0, len(claves), CELDAS_POR_LLAMADA):
            valor = self.rpc("red_celdas", {"claves": claves[k:k + CELDAS_POR_LLAMADA]}) or {}
            resultado.update({clave: compacto(celda) for clave, celda in valor.items()})
        return resultado


class DatosEnCache:
    def __init__(self, fuente, vigencia=6 * 3600):
        self.fuente = fuente
        self.nombre = fuente.nombre
        self.vigencia = vigencia
        self.candado = threading.Lock()
        self.documentos = {}    # nombre -> (momento, bytes, bytes comprimidos)
        self.cache_celdas = {}  # clave -> (momento, bytes)

    def vigente(self, momento):
        return time.monotonic() - momento < self.vigencia

    def documento(self, nombre, comprimido=False):
        """Bytes del documento (JSON compacto), comprimidos con gzip si se pide."""
        with self.candado:
            guardado = self.documentos.get(nombre)
        if not guardado or not self.vigente(guardado[0]):
            crudo = self.fuente.documento(nombre)
            guardado = (time.monotonic(), crudo, gzip.compress(crudo, 6))
            with self.candado:
                self.documentos[nombre] = guardado
        return guardado[2] if comprimido else guardado[1]

    def celdas(self, claves):
        """JSON {clave: celda} con las celdas que existen; pide a la fuente solo las que faltan."""
        with self.candado:
            faltan = [c for c in claves if c not in self.cache_celdas or not self.vigente(self.cache_celdas[c][0])]
        if faltan:
            nuevas = self.fuente.celdas(faltan)
            ahora = time.monotonic()
            with self.candado:
                for clave, datos in nuevas.items():
                    self.cache_celdas[clave] = (ahora, datos)
        with self.candado:
            partes = [compacto(c) + b":" + self.cache_celdas[c][1] for c in claves if c in self.cache_celdas]
        return b"{" + b",".join(partes) + b"}"


def calentar(datos, indice_de_celdas=None, grupo=CELDAS_POR_LLAMADA):
    """Lee de una vez todos los documentos y todas las celdas para tenerlos en memoria.

    Corre en un hilo aparte al arrancar el servicio: así la primera consulta de cada persona no espera
    a que la base arme las celdas. Si algo falla, cada solicitud las pedirá a la base cuando las necesite.
    """
    inicio = time.monotonic()
    try:
        for nombre in DOCUMENTOS:
            datos.documento(nombre)
        claves = sorted(indice_de_celdas or json.loads(datos.documento("indice"))["celdas"])
        for k in range(0, len(claves), grupo):
            datos.celdas(claves[k:k + grupo])
        sys.stderr.write(f"Datos del mapa en memoria: {len(claves)} celdas en {time.monotonic() - inicio:.1f} s\n")
    except ErrorDeDatos as error:
        sys.stderr.write(f"No se pudieron precargar los datos del mapa: {error}\n")


def calentar_en_segundo_plano(datos):
    threading.Thread(target=calentar, args=(datos,), name="precarga-datos", daemon=True).start()


def validar_claves(datos):
    """Devuelve (claves sin repetir, None) o (None, mensaje de error)."""
    claves = datos.get("claves") if isinstance(datos, dict) else None
    if not isinstance(claves, list) or not claves:
        return None, 'Se espera {"claves": ["fila_columna", ...]}.'
    if len(claves) > MAXIMO_CELDAS:
        return None, f"Se pueden pedir hasta {MAXIMO_CELDAS} celdas a la vez."
    if not all(isinstance(c, str) and CLAVE_CELDA.match(c) for c in claves):
        return None, "Alguna clave de celda no tiene la forma fila_columna."
    return list(dict.fromkeys(claves)), None
