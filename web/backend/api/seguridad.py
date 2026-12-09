"""Protección contra abuso (RNF_02): IP del cliente, límite por minuto y orígenes permitidos.

Privacidad (RNF_02): la IP solo se usa en memoria para el conteo, durante un minuto;
no se escribe en el registro de consultas ni en la consola.
"""
import ipaddress
import threading
import time
from collections import defaultdict, deque


def ip_valida(texto):
    try:
        return str(ipaddress.ip_address(texto.strip()))
    except ValueError:
        return None


def ip_del_cliente(ip_conexion, x_forwarded_for, posicion):
    """IP que se usa para el límite de solicitudes.

    Detrás de Render la conexión llega desde un proxy, no desde el cliente. Cada proxy AGREGA a la
    derecha de X-Forwarded-For la IP de quien le habló, pero Render no borra lo que el cliente haya
    escrito antes. Por eso la primera IP de la lista se puede falsificar y no se usa: se cuenta desde
    la derecha, donde escribieron los proxies en los que confiamos. `posicion` dice cuántos lugares
    contar (se comprueba en el despliegue con /api/diagnostico-ip).
    Si algo no cuadra (sin encabezado, lista más corta, valor inválido) se usa la IP de la conexión:
    así nadie puede elegir con qué IP se le cuenta.
    """
    if posicion <= 0 or not x_forwarded_for:
        return ip_conexion
    entradas = [e for e in x_forwarded_for.split(",") if e.strip()]
    if len(entradas) < posicion:
        return ip_conexion
    return ip_valida(entradas[-posicion]) or ip_conexion


def origen_permitido(origen, permitidos):
    """El origen (sin barra final) si está en la lista; None si no hay o no está permitido."""
    origen = (origen or "").rstrip("/")
    return origen if origen in permitidos else None


class Limitador:
    """Cuenta en memoria las solicitudes del último minuto por IP. No guarda nada en disco."""

    def __init__(self, maximo, ventana=60.0):
        self.maximo, self.ventana = maximo, ventana
        self.marcas = defaultdict(deque)
        self.candado = threading.Lock()

    def permitir(self, ip, ahora=None):
        ahora = time.monotonic() if ahora is None else ahora
        with self.candado:
            for clave in [c for c, cola in self.marcas.items() if not cola or ahora - cola[-1] > self.ventana]:
                del self.marcas[clave]            # las IP inactivas se olvidan al minuto
            cola = self.marcas[ip]
            while cola and ahora - cola[0] > self.ventana:
                cola.popleft()
            if len(cola) >= self.maximo:
                return False
            cola.append(ahora)
            return True
