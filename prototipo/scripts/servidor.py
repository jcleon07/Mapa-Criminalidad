#!/usr/bin/env python3
"""Servidor local de Ruta Segura Bogotá. Solo usa la biblioteca estándar.

  - Sirve la aplicación (archivos estáticos).
  - POST /api/consultas guarda el registro anónimo de cada consulta (HU_02e) en
    registros/consultas.jsonl. Solo acepta los campos previstos: nunca coordenadas,
    direcciones ni IP.
  - Protección contra abuso (RNF_02): revisa lo que recibe y acepta como máximo
    `limite_solicitudes_por_minuto` (config.json) solicitudes a /api por IP y por minuto.
  - Privacidad (RNF_02): la IP solo se usa en memoria para ese conteo, durante un minuto;
    no se escribe en el registro de consultas ni en la consola.

Uso:
    python scripts/servidor.py                  # http://localhost:8000
    python scripts/servidor.py --puerto 8080
    python scripts/servidor.py --publico        # también desde otros equipos de la red (pruebas en celular)
"""
import argparse
import json
import sys
import threading
import time
from collections import defaultdict, deque
from datetime import datetime, timezone
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
REGISTRO = RAIZ / "registros" / "consultas.jsonl"
PROHIBIDO = ("/registros", "/datos/crudos", "/scripts", "/.git")
TAMANO_MAXIMO = 2000   # bytes de una solicitud a /api

TEXTO = lambda maximo: {"tipo": str, "maximo": maximo}
ENTERO = {"tipo": (int, float), "minimo": 0, "maximo": 10_000_000}
CAMPOS = {
    "periodo_desde": TEXTO(7), "periodo_hasta": TEXTO(7), "franja": TEXTO(20), "nivel": TEXTO(20),
    "distancia_corta_m": ENTERO, "riesgo_corta": ENTERO,
    "distancia_alternativa_m": ENTERO, "riesgo_alternativa": ENTERO,
    "tiempo_calculo_ms": ENTERO, "resultado": TEXTO(40),
}


def leer_limite():
    try:
        config = json.loads((RAIZ / "config.json").read_text(encoding="utf-8"))
        return int(config.get("limite_solicitudes_por_minuto", 60))
    except (OSError, ValueError):
        return 60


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


def validar(datos):
    """Deja pasar solo los campos previstos y con el tipo esperado. Devuelve (entrada, error)."""
    if not isinstance(datos, dict):
        return None, "Se esperaba un objeto JSON."
    desconocidos = set(datos) - set(CAMPOS)
    if desconocidos:
        return None, "Campos no permitidos: " + ", ".join(sorted(desconocidos))
    entrada = {}
    for campo, regla in CAMPOS.items():
        valor = datos.get(campo)
        if valor is None:
            entrada[campo] = None
            continue
        if isinstance(valor, bool) or not isinstance(valor, regla["tipo"]):
            return None, f"El campo {campo} no tiene el tipo esperado."
        if isinstance(valor, str):
            if len(valor) > regla["maximo"] or not all(c.isalnum() or c in "-_" for c in valor):
                return None, f"El campo {campo} no es válido."
        elif not regla["minimo"] <= valor <= regla["maximo"]:
            return None, f"El campo {campo} está fuera de rango."
        entrada[campo] = valor
    if not entrada["resultado"]:
        return None, "Falta el campo resultado."
    return entrada, None


class Manejador(SimpleHTTPRequestHandler):
    limitador = None
    candado_archivo = threading.Lock()
    # En Windows el registro del sistema puede asociar .js con text/plain y el navegador rechaza los módulos.
    extensions_map = {
        **SimpleHTTPRequestHandler.extensions_map,
        ".js": "text/javascript", ".mjs": "text/javascript", ".json": "application/json",
        ".css": "text/css", ".html": "text/html", ".svg": "image/svg+xml", ".png": "image/png",
    }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(RAIZ), **kwargs)

    def log_message(self, formato, *args):
        # Sin dirección IP: solo la petición y el código de respuesta.
        sys.stderr.write("%s %s\n" % (datetime.now().strftime("%H:%M:%S"), formato % args))

    def end_headers(self):
        if self.path.split("?")[0].endswith((".json", ".js", ".css", ".html", "/")):
            self.send_header("Cache-Control", "no-cache")
        super().end_headers()

    def responder(self, codigo, cuerpo, extra=None):
        datos = json.dumps(cuerpo, ensure_ascii=False).encode("utf-8")
        self.send_response(codigo)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(datos)))
        for nombre, valor in (extra or {}).items():
            self.send_header(nombre, valor)
        self.end_headers()
        self.wfile.write(datos)

    def do_GET(self):
        ruta = self.path.split("?")[0]
        if any(ruta == p or ruta.startswith(p + "/") for p in PROHIBIDO):
            self.send_error(403, "Ruta no disponible")
            return
        super().do_GET()

    def do_POST(self):
        if self.path.split("?")[0] != "/api/consultas":
            self.responder(404, {"error": "No existe ese recurso."})
            return
        if not self.limitador.permitir(self.client_address[0]):
            self.responder(429, {"error": "Demasiadas solicitudes. Espere un minuto e intente de nuevo."},
                           {"Retry-After": "60"})
            return
        try:
            largo = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            largo = -1
        if not 0 < largo <= TAMANO_MAXIMO:
            self.responder(413, {"error": "Solicitud vacía o demasiado grande."})
            return
        try:
            datos = json.loads(self.rfile.read(largo).decode("utf-8"))
        except (ValueError, UnicodeDecodeError):
            self.responder(400, {"error": "El cuerpo no es JSON válido."})
            return
        entrada, error = validar(datos)
        if error:
            self.responder(400, {"error": error})
            return
        entrada = {"fecha": datetime.now(timezone.utc).isoformat(timespec="minutes"), **entrada}
        with self.candado_archivo:
            REGISTRO.parent.mkdir(parents=True, exist_ok=True)
            with open(REGISTRO, "a", encoding="utf-8") as archivo:
                archivo.write(json.dumps(entrada, ensure_ascii=False) + "\n")
        self.responder(201, {"ok": True})


def crear_servidor(puerto, publico=False):
    Manejador.limitador = Limitador(leer_limite())
    return ThreadingHTTPServer(("0.0.0.0" if publico else "127.0.0.1", puerto), Manejador)


def main():
    opciones = argparse.ArgumentParser(description="Servidor local de Ruta Segura Bogotá")
    opciones.add_argument("--puerto", type=int, default=8000)
    opciones.add_argument("--publico", action="store_true", help="acepta conexiones de otros equipos de la red")
    args = opciones.parse_args()
    servidor = crear_servidor(args.puerto, args.publico)
    print(f"Ruta Segura Bogotá en http://localhost:{args.puerto}  (Ctrl+C para detener)", flush=True)
    try:
        servidor.serve_forever()
    except KeyboardInterrupt:
        print("\nServidor detenido.")


if __name__ == "__main__":
    main()
