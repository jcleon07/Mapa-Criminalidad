"""Pruebas de los datos del mapa en la base (tablas del Hito 2): API, caché y script de carga.

    python -m unittest discover -s pruebas/backend -p "prueba_*.py"     (desde la carpeta web/)

No se conecta a Supabase: un servidor local imita su API REST (POST /rest/v1/rpc/<función>).
La prueba completa del SQL contra PostgreSQL corre solo si existe RUTA_SEGURA_PG=1 y la base local de
pruebas/sql/preparar_local.sh (ver docs/API.md); en Supabase la hace `cargar_supabase.py --verificar`.
"""
import gzip
import json
import os
import sys
import threading
import unittest
import urllib.error
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ))
sys.path.insert(0, str(RAIZ / "backend" / "etl"))
sys.path.insert(0, str(RAIZ / "pruebas" / "sql"))
from backend.api import configuracion, servidor  # noqa: E402
from backend.api.almacenamiento import AlmacenArchivo  # noqa: E402
from backend.api.datos import DatosEnCache, ErrorDeDatos, FuenteArchivos, FuenteSupabase, validar_claves  # noqa: E402
from backend.api.manejador import Manejador  # noqa: E402

import cargar_supabase  # noqa: E402

DATOS = RAIZ / "frontend" / "datos"
WEB = "https://web-de-prueba.onrender.com"
CLAVE = "sb_secret_clave_de_prueba_no_real"
INDICE = json.loads((DATOS / "red" / "indice.json").read_text(encoding="utf-8"))
DOS_CELDAS = sorted(INDICE["celdas"])[:2]
Manejador.log_message = lambda *args: None


def pedir(url, metodo="GET", cuerpo=None, encabezados=None):
    """(código, encabezados, cuerpo en bytes ya descomprimido)."""
    datos = None if cuerpo is None else json.dumps(cuerpo).encode("utf-8")
    peticion = urllib.request.Request(url, data=datos, method=metodo,
                                      headers={"Content-Type": "application/json", **(encabezados or {})})
    try:
        with urllib.request.urlopen(peticion) as respuesta:
            crudo = respuesta.read()
            if respuesta.headers.get("Content-Encoding") == "gzip":
                crudo = gzip.decompress(crudo)
            return respuesta.status, respuesta.headers, crudo
    except urllib.error.HTTPError as error:
        with error:
            return error.code, error.headers, error.read()


class SupabaseFalso(BaseHTTPRequestHandler):
    """Imita las funciones RPC de la base devolviendo el contenido de los archivos del ETL."""
    codigo = 200
    llamadas = []

    def log_message(self, *args):
        pass

    def do_POST(self):
        cuerpo = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))) or b"{}")
        funcion = self.path.rsplit("/", 1)[-1]
        SupabaseFalso.llamadas.append({"funcion": funcion, "cuerpo": cuerpo, "apikey": self.headers.get("apikey"),
                                       "agente": self.headers.get("User-Agent"), "ruta": self.path})
        if self.codigo != 200:
            self.send_response(self.codigo)
            self.end_headers()
            return
        archivos = {"datos_sectores": "sectores.json", "datos_hurtos": "hurtos.json", "red_indice": "red/indice.json"}
        if funcion in archivos:
            datos = (DATOS / archivos[funcion]).read_bytes()
        elif funcion == "red_celdas":
            datos = json.dumps({c: json.loads((DATOS / "red" / f"c_{c}.json").read_text(encoding="utf-8"))
                                for c in cuerpo["claves"] if (DATOS / "red" / f"c_{c}.json").exists()}).encode("utf-8")
        else:
            datos = b"null"
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(datos)))
        self.end_headers()
        self.wfile.write(datos)


def levantar(http):
    threading.Thread(target=http.serve_forever, daemon=True).start()
    return f"http://127.0.0.1:{http.server_address[1]}"


class PruebaDeLaApiDeDatos(unittest.TestCase):
    """La API entrega los datos con el mismo formato que los archivos de frontend/datos/."""

    @classmethod
    def setUpClass(cls):
        cls.supabase = ThreadingHTTPServer(("127.0.0.1", 0), SupabaseFalso)
        url_supabase = levantar(cls.supabase)
        cls.datos = DatosEnCache(FuenteSupabase(url_supabase, CLAVE))
        cls.http = servidor.crear_servidor(
            0, ajustes=configuracion.leer_ajustes({"MODO": "api", "ORIGENES_PERMITIDOS": WEB}), limite=1000,
            almacen=AlmacenArchivo(Path("/nonexistent/x")), datos=cls.datos)
        cls.url = levantar(cls.http)

    @classmethod
    def tearDownClass(cls):
        for http in (cls.http, cls.supabase):
            http.shutdown()
            http.server_close()

    def setUp(self):
        SupabaseFalso.codigo = 200
        SupabaseFalso.llamadas = []
        self.datos.documentos.clear()
        self.datos.cache_celdas.clear()

    def test_1_documentos_iguales_a_los_archivos(self):
        for ruta, archivo in (("/api/datos/sectores", "sectores.json"), ("/api/datos/hurtos", "hurtos.json"),
                              ("/api/red/indice", "red/indice.json")):
            codigo, encabezados, cuerpo = pedir(self.url + ruta, encabezados={"Origin": WEB})
            self.assertEqual(codigo, 200, ruta)
            self.assertEqual(json.loads(cuerpo), json.loads((DATOS / archivo).read_text(encoding="utf-8")), ruta)
            self.assertEqual(encabezados["X-Origen-Datos"], "supabase")
            self.assertEqual(encabezados["Access-Control-Allow-Origin"], WEB)
            self.assertIn("X-Origen-Datos", encabezados["Access-Control-Expose-Headers"])
            self.assertEqual(encabezados["Cache-Control"], "private, max-age=3600")
        # La clave va en apikey y el servidor se identifica (Supabase rechaza la clave secreta desde navegadores).
        self.assertTrue(all(ll["apikey"] == CLAVE and "RutaSeguraBogota" in ll["agente"] for ll in SupabaseFalso.llamadas))
        self.assertEqual(SupabaseFalso.llamadas[0]["ruta"], "/rest/v1/rpc/datos_sectores")

    def test_2_comprime_con_gzip_y_guarda_en_cache(self):
        peticion = urllib.request.Request(self.url + "/api/datos/sectores", headers={"Accept-Encoding": "gzip"})
        for _ in range(3):
            with urllib.request.urlopen(peticion) as respuesta:
                self.assertEqual(respuesta.headers["Content-Encoding"], "gzip")
                comprimido = respuesta.read()
        self.assertLess(len(comprimido), (DATOS / "sectores.json").stat().st_size / 3)
        self.assertEqual(json.loads(gzip.decompress(comprimido))["sectores"][0]["c"],
                         json.loads((DATOS / "sectores.json").read_text(encoding="utf-8"))["sectores"][0]["c"])
        self.assertEqual(len(SupabaseFalso.llamadas), 1)          # las otras dos salieron de la caché

    def test_3_celdas_en_un_solo_lote_y_solo_las_que_faltan(self):
        codigo, encabezados, cuerpo = pedir(self.url + "/api/red/celdas", "POST", {"claves": DOS_CELDAS},
                                            {"Origin": WEB, "Accept-Encoding": "gzip"})
        self.assertEqual(codigo, 200)
        celdas = json.loads(cuerpo)
        self.assertEqual(sorted(celdas), DOS_CELDAS)
        for clave in DOS_CELDAS:
            self.assertEqual(celdas[clave], json.loads((DATOS / "red" / f"c_{clave}.json").read_text(encoding="utf-8")))
        tercera = sorted(INDICE["celdas"])[2]
        pedir(self.url + "/api/red/celdas", "POST", {"claves": [DOS_CELDAS[0], tercera, "1_1"]})
        pedidas = [ll["cuerpo"]["claves"] for ll in SupabaseFalso.llamadas]
        self.assertEqual(pedidas, [DOS_CELDAS, [tercera, "1_1"]])   # la primera celda ya estaba en caché

    def test_4_celdas_rechaza_entradas_no_validas(self):
        for cuerpo in ({}, {"claves": []}, {"claves": "221_-3704"}, {"claves": ["221_-3704", "x; drop"]},
                       {"claves": [f"{i}_{i}" for i in range(251)]}):
            codigo, _, _ = pedir(self.url + "/api/red/celdas", "POST", cuerpo)
            self.assertIn(codigo, (400, 413), cuerpo if len(str(cuerpo)) < 80 else "251 claves")
        self.assertEqual(SupabaseFalso.llamadas, [])
        self.assertEqual(validar_claves({"claves": ["1_2", "1_2", "-3_4"]}), (["1_2", "-3_4"], None))

    def test_5_si_la_base_falla_responde_503_sin_detalles(self):
        SupabaseFalso.codigo = 500
        for ruta, metodo, cuerpo in (("/api/datos/hurtos", "GET", None), ("/api/red/celdas", "POST", {"claves": DOS_CELDAS})):
            codigo, _, respuesta = pedir(self.url + ruta, metodo, cuerpo)
            self.assertEqual(codigo, 503)
            self.assertNotIn(CLAVE, respuesta.decode("utf-8"))

    def test_6_salud_dice_de_donde_salen_los_datos(self):
        codigo, _, cuerpo = pedir(self.url + "/api/salud")
        self.assertEqual((codigo, json.loads(cuerpo)["datos"]), (200, "supabase"))

    def test_7_las_claves_de_celda_no_van_en_la_url(self):
        codigo, _, _ = pedir(self.url + "/api/red/celdas?claves=221_-3704")
        self.assertEqual(codigo, 404)


class PruebaDeLaConfiguracion(unittest.TestCase):
    def test_elige_la_fuente_de_datos(self):
        supabase = {"SUPABASE_URL": "https://abc.supabase.co", "SUPABASE_CLAVE_SECRETA": CLAVE}
        self.assertEqual(servidor.crear_datos(supabase).nombre, "supabase")
        self.assertEqual(servidor.crear_datos({**supabase, "DATOS_MAPA": "archivos"}).nombre, "archivos")
        self.assertEqual(servidor.crear_datos({}).nombre, "archivos")

    def test_fuente_archivos_igual_a_los_archivos(self):
        fuente = DatosEnCache(FuenteArchivos())
        self.assertEqual(json.loads(fuente.documento("indice")), INDICE)
        self.assertEqual(sorted(json.loads(fuente.celdas(DOS_CELDAS + ["1_1"]))), DOS_CELDAS)

    def test_base_vacia_es_un_error_claro(self):
        class Vacia(FuenteSupabase):
            def rpc(self, funcion, argumentos=None):
                return None
        with self.assertRaises(ErrorDeDatos):
            Vacia("https://abc.supabase.co", CLAVE).documento("sectores")


class PruebaDelRegistro(unittest.TestCase):
    def test_fuente_datos_solo_supabase_o_archivos(self):
        from backend.api.validacion import validar
        self.assertEqual(validar({"resultado": "ok", "fuente_datos": "supabase"})[0]["fuente_datos"], "supabase")
        self.assertEqual(validar({"resultado": "ok"})[0]["fuente_datos"], None)
        self.assertIsNotNone(validar({"resultado": "ok", "fuente_datos": "otra"})[1])


class PruebaDelScriptDeCarga(unittest.TestCase):
    """Las filas que se suben representan exactamente los archivos del ETL."""

    @classmethod
    def setUpClass(cls):
        cls.sectores, cls.hurtos, cls.indice, cls.celdas, _ = cargar_supabase.leer_datos()

    def test_filas_de_barrios_y_estadisticas(self):
        barrios = cargar_supabase.filas_barrios(self.sectores)
        self.assertEqual(len(barrios), len(self.sectores["sectores"]) + len(self.sectores["otros"]))
        self.assertEqual(sum(b["urbano"] for b in barrios), len(self.sectores["sectores"]))
        primero, s0 = barrios[0], self.sectores["sectores"][0]
        anillo = primero["poligono"]["coordinates"][0][0]
        self.assertEqual([c for punto in anillo for c in punto], s0["p"][0][0])
        estadisticas = list(cargar_supabase.filas_estadisticas(self.sectores, self.hurtos))
        total = sum(x for serie in self.hurtos["sectores"].values() for f in serie.values() for x in f)
        self.assertAlmostEqual(sum(e["conteo_hechos"] for e in estadisticas), total, places=6)
        self.assertTrue(all(e["conteo_hechos"] > 0 for e in estadisticas))

    def test_filas_de_la_red(self):
        lat, lon = cargar_supabase.coordenadas_globales(self.indice, self.celdas)
        nodos = list(cargar_supabase.filas_nodos(self.celdas, lat, lon, None))
        self.assertEqual(len(nodos), self.indice["nodos"])
        self.assertEqual([n["id_nodo"] for n in nodos], list(range(self.indice["nodos"])))
        segmentos = cargar_supabase.filas_segmentos(self.celdas, lat, lon, None, 5)
        primero = next(segmentos)
        celda = next(iter(self.celdas.values()))
        self.assertEqual(primero["longitud_metros"], str(celda["l"][0] / 10))
        self.assertEqual(primero["linea"]["coordinates"][0], [nodos[primero["id_nodo_origen"]]["lon"],
                                                              nodos[primero["id_nodo_origen"]]["lat"]])
        self.assertEqual(sum(1 for _ in segmentos) + 1, self.indice["tramos"])

    def test_diferencia_encuentra_el_primer_cambio(self):
        self.assertIsNone(cargar_supabase.diferencia("x", {"a": [1, 2.5]}, {"a": [1, 2.5]}))
        self.assertIn("x.a[1]", cargar_supabase.diferencia("x", {"a": [1, 2]}, {"a": [1, 3]}))
        self.assertIn("claves distintas", cargar_supabase.diferencia("x", {"a": 1}, {"b": 1}))


@unittest.skipUnless(os.environ.get("RUTA_SEGURA_PG") == "1", "sin PostgreSQL local (RUTA_SEGURA_PG=1)")
class PruebaContraPostgres(unittest.TestCase):
    """Carga todos los datos reales en un PostgreSQL local con la imitación de PostGIS y verifica."""

    def test_carga_completa_y_verificacion(self):
        from cliente_psql import ClientePsql
        from comun import leer_config
        cliente = ClientePsql()
        sectores, hurtos, indice, celdas, osm = cargar_supabase.leer_datos()
        cargar_supabase.cargar(cliente, sectores, hurtos, indice, celdas, osm, leer_config())
        self.assertTrue(cargar_supabase.verificar(cliente, sectores, hurtos, indice, celdas))


if __name__ == "__main__":
    unittest.main()
