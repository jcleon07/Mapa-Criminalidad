"""Pruebas del almacenamiento en Supabase (fase 2) con un Supabase falso local.

    python -m unittest discover -s pruebas/backend -p "prueba_*.py"     (desde la carpeta web/)

No se conecta a Supabase: un servidor local imita su API REST y registra lo que recibe.
"""
import io
import json
import sys
import threading
import unittest
import urllib.error
import urllib.request
from contextlib import redirect_stderr
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ))
from backend.api import configuracion, servidor  # noqa: E402
from backend.api.almacenamiento import AlmacenArchivo, AlmacenSupabase, ErrorDeAlmacen  # noqa: E402
from backend.api.manejador import Manejador  # noqa: E402
from backend.api.validacion import validar  # noqa: E402

CLAVE = "sb_secret_clave_de_prueba_no_real"
ENTRADA = {"fecha": "2026-12-09T15:30+00:00", "periodo_desde": "2021-01", "periodo_hasta": "2021-12",
           "franja": "noche", "nivel": "medio", "distancia_corta_m": 1200, "riesgo_corta": 2340,
           "distancia_alternativa_m": 1380, "riesgo_alternativa": 1610, "tiempo_calculo_ms": 85, "resultado": "ok",
           "fuente_datos": "archivos"}


class SupabaseFalso(BaseHTTPRequestHandler):
    """Imita POST /rest/v1/<tabla>. `codigo` decide qué responde; `recibidas` guarda cada petición."""
    codigo = 201
    recibidas = []

    def log_message(self, *args):
        pass

    def do_POST(self):
        largo = int(self.headers.get("Content-Length", 0))
        type(self).recibidas.append({"ruta": self.path, "encabezados": dict(self.headers),
                                     "cuerpo": json.loads(self.rfile.read(largo))})
        self.send_response(self.codigo)
        cuerpo = b"" if self.codigo < 300 else json.dumps({"message": "detalle con datos: Calle 45"}).encode()
        self.send_header("Content-Length", str(len(cuerpo)))
        self.end_headers()
        self.wfile.write(cuerpo)


def levantar(manejador):
    http = ThreadingHTTPServer(("127.0.0.1", 0), manejador)
    threading.Thread(target=http.serve_forever, daemon=True).start()
    return http, f"http://127.0.0.1:{http.server_address[1]}"


class PruebaAlmacenSupabase(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.falso, cls.url = levantar(SupabaseFalso)

    @classmethod
    def tearDownClass(cls):
        cls.falso.shutdown()
        cls.falso.server_close()

    def setUp(self):
        SupabaseFalso.codigo = 201
        SupabaseFalso.recibidas = []

    def test_inserta_en_la_tabla_con_la_clave_en_apikey(self):
        AlmacenSupabase(self.url, CLAVE).guardar(ENTRADA)
        peticion = SupabaseFalso.recibidas[0]
        self.assertEqual(peticion["ruta"], "/rest/v1/consulta")
        self.assertEqual(peticion["cuerpo"], ENTRADA)
        encabezados = {k.lower(): v for k, v in peticion["encabezados"].items()}
        self.assertEqual(encabezados["apikey"], CLAVE)
        self.assertNotIn("authorization", encabezados)          # Supabase: la clave va en apikey
        self.assertEqual(encabezados["prefer"], "return=minimal")
        self.assertNotIn("Mozilla", encabezados["user-agent"])  # Supabase rechaza la clave secreta desde navegadores

    def test_error_de_supabase_sin_datos_ni_clave_en_el_mensaje(self):
        SupabaseFalso.codigo = 401
        with self.assertRaises(ErrorDeAlmacen) as error:
            AlmacenSupabase(self.url, CLAVE).guardar(ENTRADA)
        mensaje = str(error.exception)
        self.assertIn("401", mensaje)
        self.assertNotIn(CLAVE, mensaje)
        self.assertNotIn("Calle 45", mensaje)

    def test_supabase_caido(self):
        with self.assertRaises(ErrorDeAlmacen) as error:
            AlmacenSupabase("http://127.0.0.1:9", CLAVE, espera=2).guardar(ENTRADA)     # puerto cerrado
        self.assertIn("no responde", str(error.exception))

    def test_la_api_guarda_en_supabase_y_responde_201(self):
        http, url_api = levantar_api(AlmacenSupabase(self.url, CLAVE))
        try:
            consulta = {k: v for k, v in ENTRADA.items() if k != "fecha"}
            self.assertEqual(enviar(url_api, consulta), 201)
            fila = SupabaseFalso.recibidas[-1]["cuerpo"]
            self.assertEqual({k: v for k, v in fila.items() if k != "fecha"}, consulta)
            self.assertRegex(fila["fecha"], r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}\+00:00$")   # al minuto
            with urllib.request.urlopen(url_api + "/api/salud") as respuesta:
                self.assertEqual(json.loads(respuesta.read())["almacen"], "supabase")
        finally:
            http.shutdown()
            http.server_close()

    def test_si_supabase_falla_la_api_responde_503_sin_datos_en_la_consola(self):
        SupabaseFalso.codigo = 500
        http, url_api = levantar_api(AlmacenSupabase(self.url, CLAVE))
        consola = io.StringIO()
        try:
            with redirect_stderr(consola):
                codigo = enviar(url_api, {**{k: v for k, v in ENTRADA.items() if k != "fecha"}, "distancia_corta_m": 98765})
        finally:
            http.shutdown()
            http.server_close()
        self.assertEqual(codigo, 503)
        texto = consola.getvalue()
        self.assertIn("No se pudo guardar una consulta: Supabase respondió 500", texto)
        for prohibido in (CLAVE, "98765", "Calle 45", "127.0.0.1"):
            self.assertNotIn(prohibido, texto)


class PruebaEleccionDelAlmacen(unittest.TestCase):
    def test_con_las_dos_variables_usa_supabase(self):
        almacen = servidor.crear_almacen({"SUPABASE_URL": "https://abc.supabase.co/", "SUPABASE_CLAVE_SECRETA": CLAVE})
        self.assertIsInstance(almacen, AlmacenSupabase)
        self.assertEqual(almacen.destino, "https://abc.supabase.co/rest/v1/consulta")

    def test_sin_variables_usa_el_archivo_y_avisa_en_modo_api(self):
        consola = io.StringIO()
        with redirect_stderr(consola):
            self.assertIsInstance(servidor.crear_almacen({}, modo_api=True), AlmacenArchivo)
        self.assertIn("AVISO", consola.getvalue())
        self.assertIsInstance(servidor.crear_almacen({"SUPABASE_URL": "https://abc.supabase.co"}), AlmacenArchivo)

    def test_rechaza_una_url_sin_https(self):
        with self.assertRaises(ValueError):
            configuracion.leer_supabase({"SUPABASE_URL": "http://abc.supabase.co", "SUPABASE_CLAVE_SECRETA": CLAVE})


class PruebaValidacionIgualALaTabla(unittest.TestCase):
    def test_periodo_con_forma_de_mes(self):
        self.assertIsNone(validar({"resultado": "ok", "periodo_desde": "2021-13"})[0])
        self.assertIsNone(validar({"resultado": "ok", "periodo_hasta": "abcdefg"})[0])
        self.assertIsNotNone(validar({"resultado": "ok", "periodo_desde": "2021-01"})[0])

    def test_numeros_decimales_se_redondean_a_entero(self):
        entrada, _ = validar({"resultado": "ok", "tiempo_calculo_ms": 85.6})
        self.assertEqual(entrada["tiempo_calculo_ms"], 86)
        self.assertIsInstance(entrada["tiempo_calculo_ms"], int)


Manejador.log_message = lambda *args: None


def levantar_api(almacen):
    http = servidor.crear_servidor(0, ajustes=configuracion.leer_ajustes({}), limite=100, almacen=almacen)
    threading.Thread(target=http.serve_forever, daemon=True).start()
    return http, f"http://127.0.0.1:{http.server_address[1]}"


def enviar(url_api, consulta):
    peticion = urllib.request.Request(url_api + "/api/consultas", data=json.dumps(consulta).encode(),
                                      headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(peticion) as respuesta:
            return respuesta.status
    except urllib.error.HTTPError as error:
        error.close()
        return error.code


if __name__ == "__main__":
    unittest.main()
