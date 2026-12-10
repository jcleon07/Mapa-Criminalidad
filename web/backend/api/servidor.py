"""Arma el servidor HTTP con su configuración, su límite y su almacén."""
import sys
from http.server import ThreadingHTTPServer

from .almacenamiento import AlmacenArchivo, AlmacenSupabase
from .configuracion import REGISTRO_LOCAL, leer_ajustes, leer_datos_mapa, leer_limite, leer_nominatim, leer_supabase
from .datos import DatosEnCache, FuenteArchivos, FuenteSupabase, calentar_en_segundo_plano
from .direcciones import BuscadorDeDirecciones, ClienteNominatim
from .manejador import Manejador
from .perimetro import PerimetroPerezoso
from .seguridad import Limitador


class ServidorHTTP(ThreadingHTTPServer):
    """Un hilo por solicitud. La cola de conexiones pendientes por defecto es de solo 5: con 20 usuarios
    llegando a la vez se llenaba y el sistema operativo rechazaba conexiones, que el cliente reintentaba
    1 o 3 s después (picos de ~3 s en la prueba de carga del 2026-12-09). Se sube a 128."""
    request_queue_size = 128
    daemon_threads = True


def crear_almacen(entorno=None, modo_api=False):
    """Supabase si están SUPABASE_URL y SUPABASE_CLAVE_SECRETA; si no, el archivo local."""
    supabase = leer_supabase(entorno)
    if supabase:
        return AlmacenSupabase(*supabase)
    if modo_api:
        sys.stderr.write("AVISO: sin SUPABASE_URL ni SUPABASE_CLAVE_SECRETA; las consultas se guardan en un "
                         "archivo que Render borra al reiniciar.\n")
    return AlmacenArchivo(REGISTRO_LOCAL)


def crear_datos(entorno=None, precargar=False):
    """Datos del mapa desde Supabase (tablas del Hito 2) o desde los archivos del ETL (DATOS_MAPA).

    precargar=True lee toda la red de la base en segundo plano al arrancar (unos segundos).
    """
    supabase = leer_supabase(entorno)
    if supabase and leer_datos_mapa(entorno) == "supabase":
        datos = DatosEnCache(FuenteSupabase(*supabase))
        if precargar:
            calentar_en_segundo_plano(datos)
        return datos
    return DatosEnCache(FuenteArchivos())


def crear_buscador(entorno=None):
    """Nominatim y, si hay Supabase, los cruces de calles de la base para las placas que OpenStreetMap no tiene."""
    nominatim = leer_nominatim(entorno)
    supabase = leer_supabase(entorno)
    cruces = None
    if supabase:
        base = FuenteSupabase(*supabase, espera=5.0)
        cruces = lambda vias, otras: base.rpc("buscar_cruce", {"vias": vias, "cruces": otras})  # noqa: E731
    return BuscadorDeDirecciones(ClienteNominatim(nominatim["url"], nominatim["contacto"], nominatim["limites"]),
                                 PerimetroPerezoso(), cruces=cruces)


def crear_servidor(puerto, publico=False, ajustes=None, limite=None, almacen=None, buscador=None, datos=None):
    """Cada servidor recibe su propia subclase del manejador con su configuración.

    publico=False escucha solo en 127.0.0.1 (este computador); True en 0.0.0.0 (la red o Render).
    """
    ajustes = leer_ajustes() if ajustes is None else ajustes
    clase = type("ManejadorActivo", (Manejador,), {
        "ajustes": ajustes,
        "limitador": Limitador(limite or leer_limite()),
        "almacen": almacen or crear_almacen(modo_api=ajustes["modo_api"]),
        "buscador": buscador or crear_buscador(),
        "datos": datos or crear_datos(precargar=True),
    })
    return ServidorHTTP(("0.0.0.0" if publico else "127.0.0.1", puerto), clase)
