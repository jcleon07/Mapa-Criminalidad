"""Búsqueda de direcciones de Bogotá (HU_05) a través de Nominatim, el buscador de OpenStreetMap.

El servidor hace de intermediario entre la web y Nominatim para cumplir su política de uso
(https://operations.osmfoundation.org/policies/nominatim/):
  - máximo 1 solicitud por segundo para TODA la aplicación (TurnoGlobal);
  - resultados en caché (CacheEnMemoria), para no repetir la misma consulta;
  - aplicación identificada con un User-Agent propio y un contacto;
  - sin autocompletar: la web solo busca cuando la persona confirma (lo pide el contrato, docs/API.md);
  - la dirección del servicio se cambia con NOMINATIM_URL, por si OpenStreetMap lo pide.
Privacidad (RNF_02): la dirección buscada no se guarda en disco ni en la consola; Nominatim no recibe
la IP de la persona (recibe la del servidor). La caché vive solo en memoria y se indexa por un hash.
"""
import hashlib
import json
import math
import re
import threading
import time
import unicodedata
import urllib.error
import urllib.parse
import urllib.request
from collections import OrderedDict

ATRIBUCION = "Búsqueda: Nominatim. Datos © OpenStreetMap contributors, licencia ODbL."
LARGO_MAXIMO = 150
PERMITIDOS = re.compile(r"^[\w\s#.,\-/°º]+$", re.UNICODE)      # letras (con tildes), números y signos de una dirección

# Abreviaturas de la nomenclatura de Bogotá -> nombre completo. El orden importa (lo más largo primero).
ABREVIATURAS = [
    (r"(?:av(?:enida|da)?\.?\s*(?:carrera|cra|kra|kr|cr)\.?|ak)", "Avenida Carrera"),
    (r"(?:av(?:enida|da)?\.?\s*(?:calle|cll|cl)\.?|ac)", "Avenida Calle"),
    (r"(?:carrera|cra|kra|kr|crr|cr)\.?", "Carrera"),
    (r"(?:calle|clle|cll|cl)\.?", "Calle"),
    (r"(?:diagonal|diag|dg)\.?", "Diagonal"),
    (r"(?:transversal|transv|trans|tv|tr)\.?", "Transversal"),
    (r"(?:avenida|avda|av)\.?", "Avenida"),
]
NUMERAL = re.compile(r"\s*(?:#|n[°ºo]\.?|nro\.?|num\.?|número|numero)\s*", re.IGNORECASE)
PLACA = re.compile(r"\s+\d+\s*[a-z]?\s*(?:bis)?\s*[a-z]?\s*-\s*\d+[a-z]?\b.*$", re.IGNORECASE)   # « 13-20» y lo que siga
BOGOTA = re.compile(r",?\s*bogot[aá](?:\s*d\.?\s*c\.?)?\s*$", re.IGNORECASE)


class ErrorDeBusqueda(Exception):
    """Nominatim no respondió bien. El mensaje solo lleva el motivo (código o tipo), nunca la dirección."""


class Ocupado(Exception):
    """Demasiadas búsquedas en fila: esperar el turno superaría el tiempo máximo."""


def validar_direccion(datos):
    """Devuelve (texto, None) o (None, mensaje de error para la persona)."""
    if not isinstance(datos, dict) or set(datos) - {"direccion"}:
        return None, "Se esperaba un objeto con el campo direccion."
    texto = datos.get("direccion")
    if not isinstance(texto, str) or not texto.strip():
        return None, "Escribe una dirección."
    texto = " ".join(texto.split())
    if len(texto) > LARGO_MAXIMO:
        return None, f"La dirección no puede tener más de {LARGO_MAXIMO} caracteres."
    if not PERMITIDOS.match(texto):
        return None, "La dirección tiene caracteres no válidos."
    return texto, None


def normalizar(texto):
    """«Cra 8 # 10-65» -> «Carrera 8 10-65, Bogotá». Nominatim entiende mejor los nombres completos."""
    texto = " ".join(texto.split())
    texto = BOGOTA.sub("", texto).strip(" ,")
    for patron, completo in ABREVIATURAS:
        texto = re.sub(rf"(?<![\w]){patron}(?=\s|\d|$)", completo + " ", texto, flags=re.IGNORECASE)
    texto = NUMERAL.sub(" ", texto)
    texto = re.sub(r"(\d)\s*-\s*(\d)", r"\1-\2", texto)          # «13 - 20» -> «13-20»
    texto = re.sub(r"\b(bis|sur|este)\b", lambda m: m.group(1).capitalize(), texto, flags=re.IGNORECASE)
    texto = " ".join(texto.split())
    return f"{texto}, Bogotá"


# Placa completa: «Calle 39G Sur 68G-64» -> vía «Calle 39G Sur», cruce «68G», distancia 64 m (y sufijo Sur/Este
# del cruce cuando va al final: «Carrera 72 40-20 Sur» -> cruce «Calle 40 Sur»).
TIPOS_CALLE = ("Avenida Calle", "Calle", "Diagonal")
TIPOS_CARRERA = ("Avenida Carrera", "Carrera", "Transversal")
NUMERO_DE_VIA = r"\d+(?:\s?[A-Za-z](?![A-Za-z]))?(?:\s[Bb][Ii][Ss])?(?:\s?[A-Za-z](?![A-Za-z]))?"
PLACA_PARTES = re.compile(
    rf"^(?P<tipo>Avenida Carrera|Avenida Calle|Carrera|Calle|Diagonal|Transversal)\s(?P<numero>{NUMERO_DE_VIA})"
    rf"(?:\s(?P<sufijo_via>Sur|Este))?\s(?P<cruce>{NUMERO_DE_VIA})\s*-\s*\d+(?:\s?[A-Za-z](?![A-Za-z]))?"
    rf"(?:\s(?P<sufijo_cruce>Sur|Este))?$")


def clave_via(nombre):
    """Igual que public.clave_via en la base: «Calle 39 G Sur» -> «calle39gsur»."""
    sin_tildes = unicodedata.normalize("NFKD", nombre).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]", "", sin_tildes)


def con_alias(nombres):
    """Agrega los otros nombres de cada vía (ALIAS_DE_VIAS) y la variante con o sin «Avenida»."""
    variantes = set()
    for nombre in nombres:
        variantes.add(nombre)
        for tipo in ("Carrera", "Calle"):
            if nombre.startswith(f"Avenida {tipo} "):
                variantes.add(nombre[len("Avenida "):])
            elif nombre.startswith(f"{tipo} "):
                variantes.add(f"Avenida {nombre}")
    claves = {clave_via(nombre) for nombre in variantes}
    for grupo in ALIAS_DE_VIAS:
        if any(comparable(nombre) in grupo for nombre in variantes):
            claves.update(clave_via(otro) for otro in grupo)
    return sorted(claves)


def partes_de_placa(normalizada):
    """«Calle 39G Sur 68G-64, Bogotá» -> («Calle 39G Sur», [«Avenida Carrera 68G», «Carrera 68G», «Transversal 68G»]).

    None si el texto no es una placa de la nomenclatura (por ejemplo, un nombre de lugar).
    """
    partes = PLACA_PARTES.match(normalizada.rsplit(",", 1)[0].strip())
    if not partes:
        return None
    via = f"{partes['tipo']} {partes['numero']}" + (f" {partes['sufijo_via']}" if partes["sufijo_via"] else "")
    tipos = TIPOS_CARRERA if partes["tipo"] in TIPOS_CALLE else TIPOS_CALLE
    sufijo = f" {partes['sufijo_cruce']}" if partes["sufijo_cruce"] else ""
    return via, [f"{tipo} {partes['cruce']}{sufijo}" for tipo in tipos]


def via_de(normalizada):
    """«Carrera 8 10-65, Bogotá» -> «Carrera 8». None si el texto no trae placa (es un nombre de lugar)."""
    sin_ciudad = normalizada.rsplit(",", 1)[0]
    via = PLACA.sub("", sin_ciudad).strip()
    return via if via and via != sin_ciudad else None


# Avenidas que en OpenStreetMap pueden aparecer con su nombre o con su número.
ALIAS_DE_VIAS = [
    {"avenida boyaca", "avenida carrera 72"},
    {"avenida caracas", "avenida carrera 14"},
    {"avenida carrera 30", "avenida norte quito sur", "avenida nqs"},
    {"avenida carrera 68", "avenida 68"},
    {"avenida ciudad de cali", "avenida carrera 86"},
    {"avenida el dorado", "avenida calle 26"},
    {"avenida primero de mayo", "avenida calle 22 sur"},
]


def comparable(texto):
    """Minúsculas, sin tildes y con espacios simples, para comparar nombres de vías."""
    sin_tildes = unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode()
    return " ".join(sin_tildes.casefold().replace(".", " ").split())


def misma_via(pedida, encontrada):
    """¿La vía del resultado es la que pidió la persona? («Avenida Carrera 15» = «avenida carrera 15»)."""
    a, b = comparable(pedida), comparable(encontrada or "")
    if not b:
        return False
    return a == b or any(a in grupo and b in grupo for grupo in ALIAS_DE_VIAS)


def distancia_m(lat1, lon1, lat2, lon2):
    """Distancia aproximada en metros (proyección local; suficiente dentro de Bogotá)."""
    dx = (lon2 - lon1) * 111320 * math.cos(math.radians((lat1 + lat2) / 2))
    dy = (lat2 - lat1) * 110574
    return math.hypot(dx, dy)


class CacheEnMemoria:
    """Resultados recientes, solo en memoria. La llave es el SHA-256 del texto normalizado, no el texto."""

    def __init__(self, duracion=900, maximo=200, reloj=time.monotonic):
        self.duracion, self.maximo, self.reloj = duracion, maximo, reloj
        self.datos = OrderedDict()
        self.candado = threading.Lock()

    @staticmethod
    def llave(texto):
        return hashlib.sha256(texto.casefold().encode("utf-8")).hexdigest()

    def leer(self, texto):
        llave = self.llave(texto)
        with self.candado:
            entrada = self.datos.get(llave)
            if not entrada or self.reloj() - entrada[0] > self.duracion:
                self.datos.pop(llave, None)
                return None
            return entrada[1]

    def guardar(self, texto, valor):
        with self.candado:
            self.datos[self.llave(texto)] = (self.reloj(), valor)
            self.datos.move_to_end(self.llave(texto))
            while len(self.datos) > self.maximo:
                self.datos.popitem(last=False)          # sale la más antigua


class TurnoGlobal:
    """Una solicitud a Nominatim por segundo para toda la aplicación, en orden de llegada.

    Cada búsqueda reserva el siguiente segundo libre y espera hasta entonces. Si la espera superara
    `espera_maxima`, no se reserva y se avisa (Ocupado) para no dejar a la persona esperando mucho.
    """

    def __init__(self, intervalo=1.0, espera_maxima=6.0, reloj=time.monotonic, dormir=time.sleep):
        self.intervalo, self.espera_maxima = intervalo, espera_maxima
        self.reloj, self.dormir = reloj, dormir
        self.siguiente = 0.0
        self.candado = threading.Lock()

    def esperar(self):
        with self.candado:
            ahora = self.reloj()
            espera = max(0.0, self.siguiente - ahora)
            if espera > self.espera_maxima:
                raise Ocupado()
            self.siguiente = ahora + espera + self.intervalo
        if espera:
            self.dormir(espera)


class ClienteNominatim:
    """GET /search de Nominatim, limitado a Bogotá urbana (recuadro del mapa, config.json)."""

    def __init__(self, url, contacto, limites, espera=8.0):
        self.url = url.rstrip("/") + "/search"
        (sur, oeste), (norte, este) = limites
        self.recuadro = f"{oeste},{norte},{este},{sur}"          # x1,y1,x2,y2 como lo pide Nominatim
        self.agente = "RutaSeguraBogota/1.0 (Universidad Nacional de Colombia" + (f"; {contacto}" if contacto else "") + ")"
        self.espera = espera

    def buscar(self, consulta, cantidad=5):
        parametros = urllib.parse.urlencode({
            "q": consulta, "format": "jsonv2", "addressdetails": 1, "limit": cantidad,
            "countrycodes": "co", "viewbox": self.recuadro, "bounded": 1, "accept-language": "es",
        })
        peticion = urllib.request.Request(f"{self.url}?{parametros}", headers={"User-Agent": self.agente})
        try:
            with urllib.request.urlopen(peticion, timeout=self.espera) as respuesta:
                return json.loads(respuesta.read().decode("utf-8"))
        except urllib.error.HTTPError as error:
            raise ErrorDeBusqueda(f"Nominatim respondió {error.code}") from None
        except (urllib.error.URLError, TimeoutError, OSError, ValueError) as error:
            raise ErrorDeBusqueda(f"Nominatim no responde ({type(error).__name__})") from None


def tipo_de_resultado(r):
    direccion = r.get("address", {})
    if direccion.get("house_number"):
        return "direccion"
    if r.get("category") == "highway" or r.get("addresstype") == "road":
        return "via"
    return "lugar"


def nombre_de_resultado(r):
    direccion = r.get("address", {})
    via, placa = direccion.get("road"), direccion.get("house_number")
    if via and placa:
        return f"{via} # {placa}"
    return r.get("name") or via or r.get("display_name", "").split(",")[0]


class BuscadorDeDirecciones:
    """Orquesta: normalizar -> caché -> turno -> Nominatim -> perímetro -> respuesta para la web."""

    def __init__(self, cliente, perimetro, cache=None, turno=None, cruces=None):
        """cruces: función opcional (vías, cruces) -> [{via, cruce, lat, lon}] que consulta los cruces en la
        base (public.buscar_cruce). Sin ella, una placa que OpenStreetMap no tenga no se encuentra."""
        self.cliente, self.perimetro = cliente, perimetro
        self.cache = cache or CacheEnMemoria()
        self.turno = turno or TurnoGlobal()
        self.cruces = cruces

    def _consultar(self, consulta):
        self.turno.esperar()
        return self.cliente.buscar(consulta)

    def _filtrar(self, crudos, via):
        """Resultados aceptables dentro del perímetro urbano, sin repetidos.

        Si la persona escribió una placa (`via` no es None), solo se acepta un resultado con placa en
        esa misma vía: un tramo de la vía en otra parte de la ciudad o un lugar que solo comparte una
        palabra llevaría a fijar un punto equivocado (prueba con direcciones reales, 2026-12-09).
        Devuelve (resultados, hubo_fuera_del_perimetro).
        """
        resultados, hubo_fuera = [], False
        for r in crudos:
            try:
                lat, lon = float(r["lat"]), float(r["lon"])
            except (KeyError, TypeError, ValueError):
                continue
            if via and not (r.get("address", {}).get("house_number") and misma_via(via, r["address"].get("road"))):
                continue
            sector = self.perimetro.sector_en(lat, lon)
            if sector < 0:
                hubo_fuera = True
                continue
            nombre = nombre_de_resultado(r)
            # Repetido: mismo nombre a menos de 250 m (OpenStreetMap puede tener la misma placa en varios objetos).
            if any(comparable(o["nombre"]) == comparable(nombre) and distancia_m(lat, lon, o["lat"], o["lon"]) < 250
                   for o in resultados):
                continue
            resultados.append({"nombre": nombre, "detalle": self.perimetro.describir(sector),
                               "lat": round(lat, 6), "lon": round(lon, 6), "tipo": tipo_de_resultado(r)})
        return resultados, hubo_fuera

    def _por_cruce(self, normalizada):
        """La placa en la esquina de su cuadra: el cruce de la vía con la vía de la placa («# 68G-64» -> Carrera 68G).

        Muchas placas de Bogotá no están en OpenStreetMap, pero las calles sí. El punto queda a una cuadra o
        menos de la puerta, suficiente para calcular una ruta a pie; la web pide revisarlo en el mapa.
        Devuelve (resultados, hubo_fuera_del_perimetro).
        """
        partes = partes_de_placa(normalizada)
        if not partes or not self.cruces:
            return [], False
        via, cruces = partes
        try:
            filas = self.cruces(con_alias([via]), con_alias(cruces)) or []
        except Exception:                      # la base no responde: se informa como «no encontrada»
            return [], False
        resultados, hubo_fuera = [], False
        for fila in filas:
            try:
                lat, lon = float(fila["lat"]), float(fila["lon"])
            except (KeyError, TypeError, ValueError):
                continue
            sector = self.perimetro.sector_en(lat, lon)
            if sector < 0:
                hubo_fuera = True
                continue
            # Un mismo cruce puede tener varios nodos (calzadas separadas, glorietas): uno por cada 150 m.
            if any(distancia_m(lat, lon, o["lat"], o["lon"]) < 150 for o in resultados):
                continue
            nombre = f"{fila.get('via') or via} con {fila.get('cruce') or cruces[1]}"
            resultados.append({"nombre": nombre, "detalle": self.perimetro.describir(sector),
                               "lat": round(lat, 6), "lon": round(lon, 6), "tipo": "cruce"})
            if len(resultados) == 5:
                break
        return resultados, hubo_fuera

    def buscar(self, texto):
        normalizada = normalizar(texto)
        guardada = self.cache.leer(normalizada)
        if guardada is not None:
            return guardada
        via = via_de(normalizada)
        try:
            crudos, fallo = self._consultar(normalizada), None
        except ErrorDeBusqueda as error:           # sin Nominatim todavía se puede ubicar una placa por su cruce
            crudos, fallo = [], error
        resultados, hubo_fuera = self._filtrar(crudos, via)
        if not resultados and via:
            resultados, fuera_por_cruce = self._por_cruce(normalizada)
            hubo_fuera = hubo_fuera or fuera_por_cruce
        if not resultados and fallo:
            raise fallo
        mensaje = None
        if not resultados:
            if hubo_fuera:
                mensaje = "Esa dirección está fuera del perímetro urbano de Bogotá. Elige un punto dentro de la ciudad."
            elif via:
                mensaje = ("No encontramos esa dirección exacta en Bogotá. Revisa la nomenclatura (por ejemplo, "
                           "Calle 45 # 13-20), busca el lugar por su nombre o marca el punto en el mapa.")
            else:
                mensaje = "No encontramos ese lugar en Bogotá. Prueba con la dirección o marca el punto en el mapa."
        respuesta = {"consulta": normalizada, "resultados": resultados, "mensaje": mensaje, "atribucion": ATRIBUCION}
        self.cache.guardar(normalizada, respuesta)
        return respuesta
