"""Arma el servidor HTTP con su configuración, su límite y su almacén."""
from http.server import ThreadingHTTPServer

from .almacenamiento import AlmacenArchivo
from .configuracion import REGISTRO_LOCAL, leer_ajustes, leer_limite
from .manejador import Manejador
from .seguridad import Limitador


def crear_almacen():
    return AlmacenArchivo(REGISTRO_LOCAL)


def crear_servidor(puerto, publico=False, ajustes=None, limite=None, almacen=None):
    """Cada servidor recibe su propia subclase del manejador con su configuración.

    publico=False escucha solo en 127.0.0.1 (este computador); True en 0.0.0.0 (la red o Render).
    """
    clase = type("ManejadorActivo", (Manejador,), {
        "ajustes": leer_ajustes() if ajustes is None else ajustes,
        "limitador": Limitador(limite or leer_limite()),
        "almacen": almacen or crear_almacen(),
    })
    return ThreadingHTTPServer(("0.0.0.0" if publico else "127.0.0.1", puerto), clase)
