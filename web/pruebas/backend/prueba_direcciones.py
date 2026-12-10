"""Pruebas de la búsqueda de direcciones (HU_05) con un Nominatim falso local.

    python -m unittest discover -s pruebas/backend -p "prueba_*.py"     (desde la carpeta web/)

No se conecta a Nominatim: un servidor local imita su API y registra lo que recibe.
Las direcciones reales se prueban aparte con pruebas/despliegue/probar_direcciones.py.
"""
import io
import json
import sys
import threading
import time
import unittest
import urllib.error
import urllib.parse
import urllib.request
from contextlib import redirect_stderr
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ))
from backend.api import configuracion, servidor  # noqa: E402
from backend.api.almacenamiento import AlmacenArchivo  # noqa: E402
from backend.api.direcciones import (BuscadorDeDirecciones, CacheEnMemoria, ClienteNominatim, ErrorDeBusqueda,  # noqa: E402
                                     Ocupado, TurnoGlobal, con_alias, misma_via, normalizar, partes_de_placa, via_de,
                                     validar_direccion)
from backend.api.manejador import Manejador  # noqa: E402
from backend.api.perimetro import Perimetro, PerimetroPerezoso  # noqa: E402

Manejador.log_message = lambda *args: None
PLAZA_DE_BOLIVAR = (4.5981, -74.0760)
SOACHA = (4.5794, -74.2168)          # otro municipio: fuera del perímetro urbano de Bogotá
LIMITES = [[4.40, -74.30], [4.90, -73.95]]


def resultado(lat, lon, nombre="Lugar", via=None, placa=None, categoria="place"):
    direccion = {k: v for k, v in (("road", via), ("house_number", placa)) if v}
    return {"lat": str(lat), "lon": str(lon), "name": nombre, "display_name": f"{nombre}, Bogotá, Colombia",
            "category": categoria, "addresstype": "road" if categoria == "highway" else "place", "address": direccion}


class NominatimFalso(BaseHTTPRequestHandler):
    """Responde GET /search según `respuestas` (consulta -> lista); registra cada petición."""
    respuestas = {}
    recibidas = []
    codigo = 200

    def log_message(self, *args):
        pass

    def do_GET(self):
        partes = urllib.parse.urlsplit(self.path)
        parametros = dict(urllib.parse.parse_qsl(partes.query))
        type(self).recibidas.append({"ruta": partes.path, "parametros": parametros, "agente": self.headers.get("User-Agent"),
                                     "momento": time.monotonic()})
        cuerpo = json.dumps(self.respuestas.get(parametros.get("q"), [])).encode() if self.codigo == 200 else b"{}"
        self.send_response(self.codigo)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(cuerpo)))
        self.end_headers()
        self.wfile.write(cuerpo)


class ClienteFalso:
    def __init__(self, respuestas):
        self.respuestas, self.consultas = respuestas, []

    def buscar(self, consulta, cantidad=5):
        self.consultas.append(consulta)
        return self.respuestas.get(consulta, [])


class TurnoSinEspera(TurnoGlobal):
    def esperar(self):
        pass


PERIMETRO = PerimetroPerezoso()


class PruebaNormalizacion(unittest.TestCase):
    def test_abreviaturas_de_bogota(self):
        casos = {
            "Cra 8 # 10-65": "Carrera 8 10-65, Bogotá",
            "Kr 45 26-85": "Carrera 45 26-85, Bogotá",
            "Cl 11 No. 4-14": "Calle 11 4-14, Bogotá",
            "AK 60 # 57-60": "Avenida Carrera 60 57-60, Bogotá",
            "Av Cra 15 # 124-30": "Avenida Carrera 15 124-30, Bogotá",
            "Cra. 1 # 18A-12": "Carrera 1 18A-12, Bogotá",
            "Dg 61C # 26-36": "Diagonal 61C 26-36, Bogotá",
            "Tv 19 # 6 - 10 sur": "Transversal 19 6-10 Sur, Bogotá",
            "calle 45 # 13-20, Bogotá D.C.": "Calle 45 13-20, Bogotá",
            "Plaza de Bolívar": "Plaza de Bolívar, Bogotá",
            "Acacias": "Acacias, Bogotá",                 # «ac» solo es abreviatura como palabra suelta
        }
        for entrada, esperado in casos.items():
            self.assertEqual(normalizar(entrada), esperado, entrada)

    def test_via_de_la_direccion(self):
        self.assertEqual(via_de("Calle 26B 5-93, Bogotá"), "Calle 26B")
        self.assertEqual(via_de("Avenida Carrera 15 124-30, Bogotá"), "Avenida Carrera 15")
        self.assertIsNone(via_de("Plaza de Bolívar, Bogotá"))

    def test_misma_via_con_tildes_y_alias(self):
        self.assertTrue(misma_via("Avenida Carrera 15", "avenida carrera 15"))
        self.assertTrue(misma_via("Avenida Boyacá", "Avenida Carrera 72"))
        self.assertFalse(misma_via("Carrera 7", "Carrera 7A"))
        self.assertFalse(misma_via("Calle 999", None))

    def test_validacion_de_la_entrada(self):
        self.assertEqual(validar_direccion({"direccion": "  Cra 8   # 10-65 "})[0], "Cra 8 # 10-65")
        for malo in ({"direccion": ""}, {"direccion": 45}, {"direccion": "x" * 151}, {"direccion": "<script>"},
                     {"direccion": "Cra 8", "lat": 4.6}, []):
            self.assertIsNone(validar_direccion(malo)[0], malo)


class PruebaPerimetro(unittest.TestCase):
    def test_puntos_reales(self):
        self.assertGreaterEqual(PERIMETRO.sector_en(*PLAZA_DE_BOLIVAR), 0)
        self.assertEqual(PERIMETRO.sector_en(*SOACHA), -1)
        self.assertEqual(PERIMETRO.sector_en(4.0, -74.2), -1)           # Sumapaz rural
        self.assertIn("·", PERIMETRO.describir(PERIMETRO.sector_en(*PLAZA_DE_BOLIVAR)))

    def test_hueco_queda_fuera(self):
        cuadro = [0, 0, 10, 0, 10, 10, 0, 10]
        hueco = [4, 4, 6, 4, 6, 6, 4, 6]
        perimetro = Perimetro([{"n": "PRUEBA", "p": [[cuadro, hueco]]}])
        self.assertEqual(perimetro.sector_en(2, 2), 0)
        self.assertEqual(perimetro.sector_en(5, 5), -1)


class PruebaCacheYTurno(unittest.TestCase):
    def test_cache_por_hash_con_vencimiento(self):
        ahora = [0.0]
        cache = CacheEnMemoria(duracion=10, maximo=2, reloj=lambda: ahora[0])
        cache.guardar("Calle 45 13-20, Bogotá", {"r": 1})
        self.assertEqual(cache.leer("calle 45 13-20, bogotá"), {"r": 1})
        self.assertTrue(all(len(llave) == 64 and "Calle" not in llave for llave in cache.datos))   # no guarda el texto
        ahora[0] = 11
        self.assertIsNone(cache.leer("Calle 45 13-20, Bogotá"))
        for i in range(3):
            cache.guardar(f"x{i}", i)
        self.assertEqual(len(cache.datos), 2)                                             # sale la más antigua

    def test_turno_global_una_por_segundo(self):
        reloj = [100.0]
        esperas = []
        turno = TurnoGlobal(intervalo=1.0, espera_maxima=2.5, reloj=lambda: reloj[0], dormir=esperas.append)
        for _ in range(3):
            turno.esperar()
        self.assertEqual(esperas, [1.0, 2.0])               # la 2.ª espera 1 s y la 3.ª, 2 s
        with self.assertRaises(Ocupado):
            turno.esperar()                                  # la 4.ª tendría que esperar 3 s > 2.5 s

    def test_turno_global_con_hilos_reales(self):
        turno, momentos = TurnoGlobal(intervalo=0.3, espera_maxima=5), []
        hilos = [threading.Thread(target=lambda: (turno.esperar(), momentos.append(time.monotonic()))) for _ in range(4)]
        for h in hilos:
            h.start()
        for h in hilos:
            h.join()
        momentos.sort()
        self.assertTrue(all(b - a >= 0.28 for a, b in zip(momentos, momentos[1:])), momentos)


class PruebaBuscador(unittest.TestCase):
    def buscador(self, respuestas):
        cliente = ClienteFalso(respuestas)
        return BuscadorDeDirecciones(cliente, PERIMETRO, turno=TurnoSinEspera()), cliente

    def test_varias_opciones_dentro_del_perimetro_sin_repetidos(self):
        b, _ = self.buscador({"Carrera 7 40-62, Bogotá": [
            resultado(4.6286, -74.0646, "Edificio", "Carrera 7", "40-62"),
            resultado(4.6286, -74.0646, "Edificio", "Carrera 7", "40-62"),       # repetido
            resultado(4.6100, -74.0700, "Otra", "Carrera 7", "40-62"),
            resultado(*SOACHA, "En Soacha", "Carrera 7", "40-62"),                # fuera del perímetro
        ]})
        respuesta = b.buscar("Cra 7 # 40-62")
        self.assertEqual(len(respuesta["resultados"]), 2)
        primero = respuesta["resultados"][0]
        self.assertEqual(primero["nombre"], "Carrera 7 # 40-62")
        self.assertEqual(primero["tipo"], "direccion")
        self.assertIn("·", primero["detalle"])
        self.assertIsNone(respuesta["mensaje"])
        self.assertIn("OpenStreetMap", respuesta["atribucion"])

    def test_con_placa_no_acepta_tramos_de_la_via_en_otra_parte(self):
        # Caso real (Javeriana, Carrera 7 # 40-62): Nominatim devolvió la Carrera 7 en Usme y San Cristóbal.
        b, cliente = self.buscador({"Carrera 7 40-62, Bogotá": [
            resultado(4.505401, -74.10919, "Carrera 7", categoria="highway"),
            resultado(4.569574, -74.095538, "Carrera 7", categoria="highway")]})
        respuesta = b.buscar("Carrera 7 No 40-62")
        self.assertEqual(respuesta["resultados"], [])
        self.assertIn("dirección exacta", respuesta["mensaje"])
        self.assertIn("por su nombre", respuesta["mensaje"])
        self.assertEqual(len(cliente.consultas), 1)               # una sola consulta a Nominatim

    def test_con_placa_no_acepta_lugares_sin_relacion(self):
        # Caso real (Calle 999 # 999-99): aparecieron lugares que solo comparten la palabra «Bogotá».
        b, _ = self.buscador({"Calle 999 999-99, Bogotá": [
            resultado(4.610017, -74.069303, "Museo de Arte Moderno de Bogotá"),
            resultado(4.612058, -74.068822, "Edificio", "Calle 26B", "5-93")]})
        self.assertEqual(b.buscar("Calle 999 # 999-99")["resultados"], [])

    def test_repetidos_cercanos_se_unen(self):
        # Caso real (Universidad Nacional): la misma placa en tres objetos a menos de 150 m.
        b, _ = self.buscador({"Carrera 45 26-85, Bogotá": [
            resultado(4.638743, -74.085238, "A", "Carrera 45", "26-85"),
            resultado(4.638422, -74.084711, "B", "Carrera 45", "26-85"),
            resultado(4.638076, -74.083645, "C", "Carrera 45", "26-85")]})
        self.assertEqual(len(b.buscar("Kr 45 26-85")["resultados"]), 1)

    def test_alias_de_avenida(self):
        b, _ = self.buscador({"Avenida Boyacá 80-94, Bogotá": [resultado(4.6940, -74.1110, "Titán", "Avenida Carrera 72", "80-94")]})
        self.assertEqual(len(b.buscar("Avenida Boyacá # 80-94")["resultados"]), 1)

    def test_por_nombre_acepta_lugares_y_vias(self):
        b, _ = self.buscador({"Museo del Oro, Bogotá": [resultado(4.6018, -74.0720, "Museo del Oro")]})
        respuesta = b.buscar("Museo del Oro")
        self.assertEqual(respuesta["resultados"][0]["tipo"], "lugar")
        self.assertIsNone(respuesta["mensaje"])

    def test_no_encontrada_y_fuera_del_perimetro(self):
        b, _ = self.buscador({"Parque de Soacha, Bogotá": [resultado(*SOACHA, "Parque de Soacha")]})
        self.assertIn("fuera del perímetro", b.buscar("Parque de Soacha")["mensaje"])
        vacia = b.buscar("Calle 999 # 999-99")
        self.assertEqual(vacia["resultados"], [])
        self.assertIn("No encontramos esa dirección exacta", vacia["mensaje"])
        self.assertIn("marca el punto en el mapa", vacia["mensaje"])

    def test_la_segunda_busqueda_igual_sale_de_la_cache(self):
        b, cliente = self.buscador({"Plaza de Bolívar, Bogotá": [resultado(*PLAZA_DE_BOLIVAR, "Plaza de Bolívar")]})
        b.buscar("Plaza de Bolívar")
        b.buscar("plaza de bolívar")
        self.assertEqual(cliente.consultas, ["Plaza de Bolívar, Bogotá"])


class CrucesFalsos:
    """Imita public.buscar_cruce: devuelve los nodos donde se cruzan las vías pedidas."""

    def __init__(self, cruces, falla=False):
        self.cruces, self.falla, self.llamadas = cruces, falla, []

    def __call__(self, vias, otras):
        self.llamadas.append((vias, otras))
        if self.falla:
            raise OSError("sin base")
        return [c for c in self.cruces if c["clave_via"] in vias and c["clave_cruce"] in otras]


# Caso real (2026-12-10): «Cl. 39g Sur # 68G-64» existe, pero OpenStreetMap no tiene esa placa; solo la vía.
CALLE_39G_SUR = {"clave_via": "calle39gsur", "clave_cruce": "carrera68g", "via": "Calle 39G Sur",
                 "cruce": "Carrera 68G", "lat": 4.60231, "lon": -74.14122}


class PruebaCruces(unittest.TestCase):
    def test_partes_de_la_placa(self):
        self.assertEqual(partes_de_placa(normalizar("Cl. 39g Sur # 68G-64")),
                         ("Calle 39g Sur", ["Avenida Carrera 68G", "Carrera 68G", "Transversal 68G"]))
        self.assertEqual(partes_de_placa(normalizar("Calle 39 G Sur # 68 G - 64"))[0], "Calle 39 G Sur")
        self.assertEqual(partes_de_placa(normalizar("Cra 72 # 40-20 Sur")),
                         ("Carrera 72", ["Avenida Calle 40 Sur", "Calle 40 Sur", "Diagonal 40 Sur"]))
        self.assertEqual(partes_de_placa(normalizar("Calle 26 Bis A # 4-15"))[0], "Calle 26 Bis A")
        self.assertIsNone(partes_de_placa(normalizar("Plaza de Bolívar")))
        self.assertEqual(con_alias(["Carrera 72"]), ["avenidaboyaca", "avenidacarrera72", "carrera72"])
        self.assertEqual(con_alias(["Calle 39 G Sur"]), ["avenidacalle39gsur", "calle39gsur"])

    def buscador(self, respuestas, cruces):
        return BuscadorDeDirecciones(ClienteFalso(respuestas), PERIMETRO, turno=TurnoSinEspera(), cruces=cruces)

    def test_placa_sin_numero_en_osm_se_ubica_en_su_cruce(self):
        cruces = CrucesFalsos([CALLE_39G_SUR, dict(CALLE_39G_SUR, lat=4.60240, lon=-74.14130)])   # otro nodo del cruce
        b = self.buscador({"Calle 39g Sur 68G-64, Bogotá": [
            resultado(4.561968, -74.10621, "Calle 39G Sur", categoria="highway")]}, cruces)
        respuesta = b.buscar("Cl. 39g Sur # 68G-64")
        self.assertEqual(len(respuesta["resultados"]), 1)                 # dos nodos a 15 m: un solo resultado
        punto = respuesta["resultados"][0]
        self.assertEqual(punto["nombre"], "Calle 39G Sur con Carrera 68G")
        self.assertEqual(punto["tipo"], "cruce")
        self.assertIn("Kennedy", punto["detalle"])
        self.assertIsNone(respuesta["mensaje"])
        self.assertIn("calle39gsur", cruces.llamadas[0][0])

    def test_la_placa_exacta_de_osm_gana_y_no_consulta_cruces(self):
        cruces = CrucesFalsos([CALLE_39G_SUR])
        b = self.buscador({"Calle 39g Sur 68G-64, Bogotá": [
            resultado(4.6024, -74.1411, "Casa", "Calle 39G Sur", "68G-64")]}, cruces)
        self.assertEqual(b.buscar("Cl. 39g Sur # 68G-64")["resultados"][0]["tipo"], "direccion")
        self.assertEqual(cruces.llamadas, [])

    def test_sin_cruce_ni_base_sigue_el_mensaje_de_no_encontrada(self):
        for cruces in (CrucesFalsos([]), CrucesFalsos([], falla=True), None):
            respuesta = self.buscador({}, cruces).buscar("Cl. 39g Sur # 68G-64")
            self.assertEqual(respuesta["resultados"], [])
            self.assertIn("dirección exacta", respuesta["mensaje"])

    def test_cruce_fuera_del_perimetro(self):
        b = self.buscador({}, CrucesFalsos([dict(CALLE_39G_SUR, lat=SOACHA[0], lon=SOACHA[1])]))
        self.assertIn("fuera del perímetro", b.buscar("Cl. 39g Sur # 68G-64")["mensaje"])

    def test_si_nominatim_falla_la_placa_se_busca_igual_por_cruce(self):
        class ClienteCaido:
            def buscar(self, consulta, cantidad=5):
                raise ErrorDeBusqueda("Nominatim no responde (URLError)")
        b = BuscadorDeDirecciones(ClienteCaido(), PERIMETRO, turno=TurnoSinEspera(), cruces=CrucesFalsos([CALLE_39G_SUR]))
        self.assertEqual(b.buscar("Cl. 39g Sur # 68G-64")["resultados"][0]["tipo"], "cruce")
        with self.assertRaises(ErrorDeBusqueda):
            b.buscar("Plaza de Bolívar")                                   # un lugar no tiene cruce: sigue el error


class PruebaApiDirecciones(unittest.TestCase):
    """De punta a punta: navegador -> API -> Nominatim falso."""

    @classmethod
    def setUpClass(cls):
        NominatimFalso.respuestas = {"Carrera 8 10-65, Bogotá": [resultado(4.5977, -74.0763, "Palacio Liévano", "Carrera 8", "10-65")]}
        cls.nominatim = ThreadingHTTPServer(("127.0.0.1", 0), NominatimFalso)
        threading.Thread(target=cls.nominatim.serve_forever, daemon=True).start()
        url = f"http://127.0.0.1:{cls.nominatim.server_address[1]}"
        cls.buscador = BuscadorDeDirecciones(ClienteNominatim(url, "contacto@ejemplo.edu.co", LIMITES, espera=3), PERIMETRO,
                                             turno=TurnoGlobal(intervalo=0.2))
        cls.http = servidor.crear_servidor(0, ajustes=configuracion.leer_ajustes({}), limite=100,
                                           almacen=AlmacenArchivo(Path("/nonexistent/x")), buscador=cls.buscador)
        threading.Thread(target=cls.http.serve_forever, daemon=True).start()
        cls.url = f"http://127.0.0.1:{cls.http.server_address[1]}"

    @classmethod
    def tearDownClass(cls):
        for s in (cls.http, cls.nominatim):
            s.shutdown()
            s.server_close()

    def setUp(self):
        NominatimFalso.recibidas = []
        NominatimFalso.codigo = 200
        self.buscador.cache = CacheEnMemoria()

    def post(self, cuerpo):
        peticion = urllib.request.Request(self.url + "/api/direcciones", data=json.dumps(cuerpo).encode(),
                                          headers={"Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(peticion) as r:
                return r.status, json.loads(r.read())
        except urllib.error.HTTPError as e:
            with e:
                return e.code, json.loads(e.read())

    def test_busca_y_cumple_la_politica_de_nominatim(self):
        consola = io.StringIO()
        with redirect_stderr(consola):
            codigo, cuerpo = self.post({"direccion": "Cra 8 # 10-65"})
        self.assertEqual(codigo, 200)
        self.assertEqual(cuerpo["resultados"][0]["nombre"], "Carrera 8 # 10-65")
        peticion = NominatimFalso.recibidas[0]
        self.assertEqual(peticion["ruta"], "/search")
        self.assertIn("RutaSeguraBogota", peticion["agente"])                 # aplicación identificada
        self.assertIn("contacto@ejemplo.edu.co", peticion["agente"])
        p = peticion["parametros"]
        self.assertEqual((p["countrycodes"], p["bounded"], p["viewbox"]), ("co", "1", "-74.3,4.9,-73.95,4.4"))
        self.assertNotIn("10-65", consola.getvalue())                         # la dirección no va a la consola

    def test_la_direccion_no_puede_ir_en_la_url(self):
        with self.assertRaises(urllib.error.HTTPError) as error:
            urllib.request.urlopen(self.url + "/api/direcciones?direccion=Cra%208%20%23%2010-65")
        self.assertEqual(error.exception.code, 404)
        error.exception.close()
        self.assertEqual(NominatimFalso.recibidas, [])

    def test_entrada_invalida(self):
        self.assertEqual(self.post({"direccion": ""})[0], 400)
        self.assertEqual(self.post({"direccion": "Cra 8", "lat": 4.6})[0], 400)

    def test_nominatim_caido_responde_503_con_mensaje_claro(self):
        NominatimFalso.codigo = 503
        consola = io.StringIO()
        with redirect_stderr(consola):
            codigo, cuerpo = self.post({"direccion": "Calle 72 # 10-07"})
        self.assertEqual(codigo, 503)
        self.assertIn("Marca el punto en el mapa", cuerpo["error"])
        self.assertIn("Nominatim respondió 503", consola.getvalue())
        self.assertNotIn("72", consola.getvalue())

    def test_busquedas_simultaneas_respetan_el_turno(self):
        hilos = [threading.Thread(target=self.post, args=({"direccion": f"Calle {i} # 1-1"},)) for i in range(3)]
        for h in hilos:
            h.start()
        for h in hilos:
            h.join()
        momentos = sorted(r["momento"] for r in NominatimFalso.recibidas)
        self.assertGreaterEqual(len(momentos), 3)
        self.assertTrue(all(b - a >= 0.18 for a, b in zip(momentos, momentos[1:])), momentos)


class PruebaCliente(unittest.TestCase):
    def test_error_sin_la_direccion_en_el_mensaje(self):
        with self.assertRaises(ErrorDeBusqueda) as error:
            ClienteNominatim("http://127.0.0.1:9", "", LIMITES, espera=1).buscar("Calle 45 13-20, Bogotá")
        self.assertNotIn("45", str(error.exception))


if __name__ == "__main__":
    unittest.main()
