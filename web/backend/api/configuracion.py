"""Configuración del servicio: rutas del proyecto, config.json y variables de entorno.

Variables de entorno (todas opcionales; en Render se ponen en Environment):
  PORT                  puerto que asigna Render. Si existe, el servidor escucha en 0.0.0.0.
  MODO                  "api" para no servir archivos estáticos (el frontend se publica aparte).
  ORIGENES_PERMITIDOS   orígenes que pueden llamar a la API desde el navegador, separados por coma.
  POSICION_IP_CLIENTE   posición, contada desde la derecha, de la IP del cliente en X-Forwarded-For.
                        0 (por defecto) = usar la IP de la conexión. Ver seguridad.ip_del_cliente().
  DIAGNOSTICO_IP        "1" activa GET /api/diagnostico-ip para comprobar POSICION_IP_CLIENTE.
  SUPABASE_URL          dirección del proyecto de Supabase (https://<proyecto>.supabase.co).
  SUPABASE_CLAVE_SECRETA  clave secreta (sb_secret_...). Solo en Render, nunca en el repositorio.
                        Sin estas dos variables, las consultas se guardan en registros/consultas.jsonl.
  DATOS_MAPA            "supabase" (por defecto, si están las variables de Supabase) o "archivos": de dónde
                        entrega la API los sectores, los hurtos y la red. Con "archivos" usa frontend/datos/.
  NOMINATIM_URL         buscador de direcciones (por defecto, el servidor público de OpenStreetMap).
  NOMINATIM_CONTACTO    correo que identifica la aplicación ante Nominatim (lo pide su política de uso).
"""
import json
import os
from pathlib import Path
from urllib.parse import urlparse

RAIZ = Path(__file__).resolve().parents[2]          # carpeta web/
FRONTEND = RAIZ / "frontend"                        # lo que se publica como sitio estático
CONFIG_PUBLICA = FRONTEND / "config.json"           # la misma configuración que lee la web
REGISTRO_LOCAL = RAIZ / "registros" / "consultas.jsonl"
ORIGENES_LOCALES = "http://localhost:8000,http://127.0.0.1:8000"


def leer_limite():
    """Solicitudes por minuto por IP (RNF_02). Se comparte con la web, por eso está en config.json."""
    try:
        config = json.loads(CONFIG_PUBLICA.read_text(encoding="utf-8"))
        return int(config.get("limite_solicitudes_por_minuto", 60))
    except (OSError, ValueError):
        return 60


def leer_ajustes(entorno=None):
    """Lee las variables de entorno una sola vez, al arrancar."""
    entorno = os.environ if entorno is None else entorno
    try:
        posicion = max(0, int(entorno.get("POSICION_IP_CLIENTE", "0")))
    except ValueError:
        posicion = 0
    origenes = entorno.get("ORIGENES_PERMITIDOS") or ORIGENES_LOCALES
    return {
        "modo_api": entorno.get("MODO", "").strip().lower() == "api",
        "origenes": {o.strip().rstrip("/") for o in origenes.split(",") if o.strip()},
        "posicion_ip": posicion,
        "diagnostico_ip": entorno.get("DIAGNOSTICO_IP") == "1",
    }


def leer_supabase(entorno=None):
    """(url, clave) de Supabase, o None si no están las dos variables.

    La URL debe ser https (salvo localhost, para las pruebas): la clave no puede viajar sin cifrar.
    """
    entorno = os.environ if entorno is None else entorno
    url = (entorno.get("SUPABASE_URL") or "").strip().rstrip("/")
    clave = (entorno.get("SUPABASE_CLAVE_SECRETA") or "").strip()
    if not url or not clave:
        return None
    partes = urlparse(url)
    if partes.scheme != "https" and partes.hostname not in ("localhost", "127.0.0.1"):
        raise ValueError("SUPABASE_URL debe empezar por https://")
    return url, clave


def leer_datos_mapa(entorno=None):
    entorno = os.environ if entorno is None else entorno
    return "archivos" if (entorno.get("DATOS_MAPA") or "").strip().lower() == "archivos" else "supabase"


NOMINATIM_PUBLICO = "https://nominatim.openstreetmap.org"


def leer_nominatim(entorno=None):
    """URL del buscador, contacto y recuadro de Bogotá (mapa.limites de config.json)."""
    entorno = os.environ if entorno is None else entorno
    try:
        limites = json.loads(CONFIG_PUBLICA.read_text(encoding="utf-8"))["mapa"]["limites"]
    except (OSError, ValueError, KeyError):
        limites = [[4.40, -74.30], [4.90, -73.95]]
    return {
        "url": (entorno.get("NOMINATIM_URL") or NOMINATIM_PUBLICO).strip(),
        "contacto": (entorno.get("NOMINATIM_CONTACTO") or "").strip(),
        "limites": limites,
    }
