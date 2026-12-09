"""Rutas HTTP del servicio: qué responde cada petición.

  GET     /api/salud           responde si el servicio está vivo; la web lo llama al abrir para despertarlo
  POST    /api/consultas       guarda el registro anónimo de una consulta (HU_02e)
  POST    /api/direcciones     busca una dirección de Bogotá (HU_05); la dirección va en el cuerpo, nunca en la URL
  OPTIONS /api/*               verificación previa de CORS
  GET     /api/diagnostico-ip  solo con DIAGNOSTICO_IP=1; comprueba POSICION_IP_CLIENTE sin mostrar IPs
  GET     /<archivo>           solo en modo local: la carpeta frontend/ (nada del backend es alcanzable)

La configuración (ajustes, limitador, almacén) la pone servidor.crear_servidor() en una subclase.
"""
import json
import sys
from datetime import datetime, timezone
from http.server import SimpleHTTPRequestHandler

from .almacenamiento import ErrorDeAlmacen
from .direcciones import ErrorDeBusqueda, Ocupado, validar_direccion
from .configuracion import FRONTEND, leer_ajustes
from .seguridad import ip_del_cliente, ip_valida, origen_permitido
from .validacion import validar

TAMANO_MAXIMO = 2000   # bytes del cuerpo de una solicitud a /api


class Manejador(SimpleHTTPRequestHandler):
    ajustes = leer_ajustes({})
    limitador = None
    almacen = None
    buscador = None
    timeout = 15        # segundos: una conexión que no termina de enviar se cierra
    # En Windows el registro del sistema puede asociar .js con text/plain y el navegador rechaza los módulos.
    extensions_map = {
        **SimpleHTTPRequestHandler.extensions_map,
        ".js": "text/javascript", ".mjs": "text/javascript", ".json": "application/json",
        ".css": "text/css", ".html": "text/html", ".svg": "image/svg+xml", ".png": "image/png",
    }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(FRONTEND), **kwargs)

    # --- utilidades -------------------------------------------------------------------------

    def log_message(self, formato, *args):
        # Sin dirección IP ni cuerpo: solo la línea de la petición (método y ruta) y el código.
        sys.stderr.write("%s %s\n" % (datetime.now().strftime("%H:%M:%S"), formato % args))

    def ruta(self):
        return self.path.split("?")[0]

    def es_api(self):
        return self.ruta() == "/api" or self.ruta().startswith("/api/")

    def origen(self):
        return origen_permitido(self.headers.get("Origin"), self.ajustes["origenes"])

    def ip(self):
        return ip_del_cliente(self.client_address[0], self.headers.get("X-Forwarded-For"), self.ajustes["posicion_ip"])

    def end_headers(self):
        self.send_header("X-Content-Type-Options", "nosniff")
        if self.ajustes["modo_api"]:
            self.send_header("Strict-Transport-Security", "max-age=31536000")
        if self.es_api():
            # Solo en la API. En la página no: el navegador debe enviar el Referer al pedir las teselas
            # a tile.openstreetmap.org, que bloquea las solicitudes sin él (política de uso de teselas).
            self.send_header("Referrer-Policy", "no-referrer")
            self.send_header("Cache-Control", "no-store")
            origen = self.origen()
            if origen:
                self.send_header("Access-Control-Allow-Origin", origen)
                self.send_header("Access-Control-Expose-Headers", "Retry-After")
            self.send_header("Vary", "Origin")
        elif self.ruta().endswith((".json", ".js", ".css", ".html", "/")):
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

    def controles_api(self):
        """Origen y límite por IP. Devuelve True si la solicitud puede seguir."""
        if self.headers.get("Origin") and not self.origen():
            # CORS lo hace cumplir el navegador; esto además corta la solicitud en el servidor.
            self.responder(403, {"error": "Origen no permitido."})
            return False
        if not self.limitador.permitir(self.ip()):
            self.responder(429, {"error": "Demasiadas solicitudes. Espere un minuto e intente de nuevo."},
                           {"Retry-After": "60"})
            return False
        return True

    def leer_json(self):
        """Devuelve (datos, False), o (None, True) si ya respondió con un error."""
        try:
            largo = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            largo = -1
        if not 0 < largo <= TAMANO_MAXIMO:
            self.responder(413, {"error": "Solicitud vacía o demasiado grande."})
            return None, True
        try:
            return json.loads(self.rfile.read(largo).decode("utf-8")), False
        except (ValueError, UnicodeDecodeError):
            self.responder(400, {"error": "El cuerpo no es JSON válido."})
            return None, True

    # --- métodos HTTP -----------------------------------------------------------------------

    def do_OPTIONS(self):
        """Verificación previa de CORS: el navegador pregunta antes de enviar un POST con JSON."""
        if not self.es_api() or not self.origen():
            self.responder(403, {"error": "Origen no permitido."})
            return
        self.send_response(204)
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.send_header("Access-Control-Max-Age", "600")
        self.send_header("Content-Length", "0")
        self.end_headers()

    def do_HEAD(self):
        if self.es_api() or self.ajustes["modo_api"]:
            self.send_error(404)
            return
        super().do_HEAD()

    def do_GET(self):
        if not self.es_api():
            if self.ajustes["modo_api"]:
                self.responder(404, {"error": "Este servicio solo ofrece la API."})
            else:
                super().do_GET()          # archivos de frontend/
            return
        if not self.controles_api():
            return
        ruta = self.ruta()
        if ruta == "/api/salud":
            self.responder(200, {"ok": True, "servicio": "ruta-segura-api", "almacen": self.almacen.nombre})
        elif ruta == "/api/diagnostico-ip" and self.ajustes["diagnostico_ip"]:
            self.responder(200, self.diagnostico_ip())
        else:
            self.responder(404, {"error": "No existe ese recurso."})

    def do_POST(self):
        if self.ruta() not in ("/api/consultas", "/api/direcciones"):
            self.responder(404, {"error": "No existe ese recurso."})
            return
        if not self.controles_api():
            return
        datos, respondido = self.leer_json()
        if respondido:
            return
        if self.ruta() == "/api/direcciones":
            self.buscar_direccion(datos)
            return
        entrada, error = validar(datos)
        if error:
            self.responder(400, {"error": error})
            return
        entrada = {"fecha": datetime.now(timezone.utc).isoformat(timespec="minutes"), **entrada}
        try:
            self.almacen.guardar(entrada)
        except Exception as error:      # noqa: BLE001
            # Solo el motivo (código o tipo de error): nunca los datos de la consulta ni la clave.
            motivo = str(error) if isinstance(error, ErrorDeAlmacen) else type(error).__name__
            sys.stderr.write(f"No se pudo guardar una consulta: {motivo}\n")
            self.responder(503, {"error": "No se pudo guardar la consulta. Intente más tarde."})
            return
        self.responder(201, {"ok": True})

    def buscar_direccion(self, datos):
        """HU_05. Nunca se escribe la dirección en la consola: solo el motivo si algo falla."""
        texto, error = validar_direccion(datos)
        if error:
            self.responder(400, {"error": error})
            return
        try:
            self.responder(200, self.buscador.buscar(texto))
        except Ocupado:
            self.responder(503, {"error": "Hay muchas búsquedas en este momento. Intenta de nuevo en unos segundos "
                                          "o marca el punto en el mapa."}, {"Retry-After": "3"})
        except ErrorDeBusqueda as fallo:
            sys.stderr.write(f"No se pudo buscar una dirección: {fallo}\n")
            self.responder(503, {"error": "El buscador de direcciones no está disponible ahora. Marca el punto en el mapa."})

    def diagnostico_ip(self):
        """Para comprobar POSICION_IP_CLIENTE en Render sin mostrar ninguna IP.

        Compara la IP elegida con CF-Connecting-IP, que pone Cloudflare (delante de Render).
        """
        xff = [e for e in (self.headers.get("X-Forwarded-For") or "").split(",") if e.strip()]
        cloudflare = ip_valida(self.headers.get("CF-Connecting-IP") or "")
        elegida = self.ip()
        return {
            "entradas_x_forwarded_for": len(xff),
            "posicion_configurada": self.ajustes["posicion_ip"],
            "usa_ip_de_la_conexion": elegida == self.client_address[0],
            "coincide_con_cf_connecting_ip": None if cloudflare is None else elegida == cloudflare,
            "posicion_que_coincide": next((len(xff) - i for i, e in enumerate(xff) if ip_valida(e) == cloudflare), None)
            if cloudflare else None,
        }
