"""Pruebas de la API: registro anónimo (HU_02e), protección contra abuso (RNF_02) y modo API (Render).

    python -m unittest discover -s pruebas/backend -p "prueba_*.py"     (desde la carpeta web/)
"""
import json
import sys
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ))
from backend.api import configuracion, seguridad, servidor  # noqa: E402
from backend.api.almacenamiento import AlmacenArchivo  # noqa: E402
from backend.api.manejador import Manejador  # noqa: E402

CONSULTA = {"periodo_desde": "2021-01", "periodo_hasta": "2021-12", "franja": "noche", "nivel": "medio",
            "distancia_corta_m": 1200, "riesgo_corta": 2340, "distancia_alternativa_m": 1380,
            "riesgo_alternativa": 1610, "tiempo_calculo_ms": 85, "resultado": "ok", "fuente_datos": "supabase"}
WEB = "https://web-de-prueba.onrender.com"
Manejador.log_message = lambda *args: None


def pedir(url, metodo="GET", cuerpo=None, encabezados=None):
    """Devuelve (código, encabezados, cuerpo como dict o None)."""
    datos = None if cuerpo is None else (cuerpo if isinstance(cuerpo, bytes) else json.dumps(cuerpo).encode("utf-8"))
    peticion = urllib.request.Request(url, data=datos, method=metodo,
                                      headers={"Content-Type": "application/json", **(encabezados or {})})
    try:
        with urllib.request.urlopen(peticion) as respuesta:
            texto = respuesta.read().decode("utf-8", errors="replace")
            return respuesta.status, respuesta.headers, json.loads(texto) if texto.startswith("{") else None
    except urllib.error.HTTPError as error:
        with error:
            texto = error.read().decode("utf-8", errors="replace")
        return error.code, error.headers, json.loads(texto) if texto.startswith("{") else None


def levantar(prefijo, **opciones):
    """Servidor en un puerto libre, con su propio archivo de registro temporal."""
    registro = Path(tempfile.mkdtemp(prefix=prefijo)) / "consultas.jsonl"
    http = servidor.crear_servidor(0, almacen=AlmacenArchivo(registro), **opciones)
    threading.Thread(target=http.serve_forever, daemon=True).start()
    return http, f"http://127.0.0.1:{http.server_address[1]}", registro


class PruebaDelServidor(unittest.TestCase):
    """Modo local: el de `python iniciar.py`."""

    @classmethod
    def setUpClass(cls):
        cls.http, cls.url, cls.registro = levantar("ruta_segura_srv_", ajustes=configuracion.leer_ajustes({}),
                                                   limite=5)   # límite pequeño para la prueba

    @classmethod
    def tearDownClass(cls):
        cls.http.shutdown()
        cls.http.server_close()

    def enviar(self, cuerpo, crudo=None):
        return pedir(self.url + "/api/consultas", "POST", crudo if crudo is not None else cuerpo)[0]

    def test_1_guarda_solo_los_campos_previstos_y_sin_ip(self):
        self.assertEqual(self.enviar(CONSULTA), 201)
        entrada = json.loads(self.registro.read_text(encoding="utf-8").splitlines()[-1])
        self.assertEqual(set(entrada), {"fecha", *CONSULTA})
        self.assertNotIn("127.0.0.1", json.dumps(entrada))

    def test_2_rechaza_coordenadas_y_datos_mal_formados(self):
        self.assertEqual(self.enviar({**CONSULTA, "origen_lat": 4.63}), 400)          # campo no permitido
        self.assertEqual(self.enviar({**CONSULTA, "franja": "4.63,-74.08"}), 400)     # texto con forma de coordenada
        self.assertEqual(self.enviar({**CONSULTA, "distancia_corta_m": "mil"}), 400)  # tipo equivocado
        self.assertEqual(self.enviar(None, crudo=b"esto no es json"), 400)
        self.assertEqual(len(self.registro.read_text(encoding="utf-8").splitlines()), 1)

    def test_3_limite_de_solicitudes_por_minuto(self):
        codigos = [self.enviar(CONSULTA) for _ in range(4)]     # ya van 5 solicitudes de las pruebas anteriores
        self.assertEqual(codigos, [429, 429, 429, 429])

    def test_4_el_limite_es_por_ip_y_se_renueva_al_minuto(self):
        limitador = seguridad.Limitador(2)
        self.assertEqual([limitador.permitir("a", 0), limitador.permitir("a", 1), limitador.permitir("a", 2)], [True, True, False])
        self.assertTrue(limitador.permitir("b", 2))
        self.assertTrue(limitador.permitir("a", 61.5))
        self.assertNotIn("b", [ip for ip in limitador.marcas if limitador.marcas[ip]] if limitador.permitir("c", 200) else [])

    def test_6_la_pagina_permite_enviar_el_referer_a_openstreetmap(self):
        # OpenStreetMap bloquea las teselas pedidas sin Referer; la página no puede prohibirlo.
        with urllib.request.urlopen(self.url + "/") as respuesta:
            self.assertNotIn(respuesta.headers.get("Referrer-Policy"), ("no-referrer", "same-origin"))

    def test_5_solo_sirve_el_frontend(self):
        # El servidor local sirve únicamente la carpeta frontend/: nada del backend es alcanzable.
        for ruta in ("/registros/consultas.jsonl", "/datos/crudos/sectores.geojson", "/backend/api/servidor.py",
                     "/pruebas/backend/prueba_servidor.py", "/../backend/api/servidor.py", "/iniciar.py"):
            self.assertEqual(pedir(self.url + ruta)[0], 404, ruta)
        with urllib.request.urlopen(self.url + "/js/app.js") as respuesta:
            self.assertEqual(respuesta.headers.get_content_type(), "text/javascript")
        with urllib.request.urlopen(self.url + "/config.json") as respuesta:
            self.assertIn("limite_solicitudes_por_minuto", json.loads(respuesta.read()))


class PruebaDelModoApi(unittest.TestCase):
    """Modo api: el que corre en Render detrás de su proxy."""

    @classmethod
    def setUpClass(cls):
        ajustes = configuracion.leer_ajustes({"MODO": "api", "ORIGENES_PERMITIDOS": WEB + "/",
                                              "POSICION_IP_CLIENTE": "2", "DIAGNOSTICO_IP": "1"})
        cls.http, cls.url, cls.registro = levantar("ruta_segura_api_", ajustes=ajustes, limite=3)

    @classmethod
    def tearDownClass(cls):
        cls.http.shutdown()
        cls.http.server_close()

    def test_salud_responde_con_cors_para_la_web(self):
        codigo, encabezados, cuerpo = pedir(self.url + "/api/salud", encabezados={
            "Origin": WEB, "X-Forwarded-For": "203.0.113.50, 10.0.0.1"})
        self.assertEqual(codigo, 200)
        self.assertTrue(cuerpo["ok"])
        self.assertEqual(encabezados["Access-Control-Allow-Origin"], WEB)
        self.assertEqual(encabezados["Access-Control-Expose-Headers"], "Retry-After, X-Origen-Datos")
        self.assertEqual(encabezados["Cache-Control"], "no-store")
        self.assertIn("max-age", encabezados["Strict-Transport-Security"])

    def test_no_sirve_archivos_estaticos(self):
        for ruta in ("/", "/index.html", "/config.json", "/js/app.js"):
            self.assertEqual(pedir(self.url + ruta)[0], 404, ruta)

    def test_verificacion_previa_de_cors(self):
        codigo, encabezados, _ = pedir(self.url + "/api/consultas", "OPTIONS", encabezados={
            "Origin": WEB, "Access-Control-Request-Method": "POST"})
        self.assertEqual(codigo, 204)
        self.assertEqual(encabezados["Access-Control-Allow-Origin"], WEB)
        self.assertIn("POST", encabezados["Access-Control-Allow-Methods"])
        self.assertEqual(pedir(self.url + "/api/consultas", "OPTIONS", encabezados={"Origin": "https://otro.sitio"})[0], 403)

    def test_rechaza_otros_origenes(self):
        codigo, encabezados, _ = pedir(self.url + "/api/consultas", "POST", CONSULTA, {
            "Origin": "https://sitio-ajeno.com", "X-Forwarded-For": "203.0.113.60, 10.0.0.1"})
        self.assertEqual(codigo, 403)
        self.assertIsNone(encabezados.get("Access-Control-Allow-Origin"))

    def test_x_forwarded_for_falsificado_no_evade_el_limite(self):
        # Misma IP real (la que escribió el proxy, 2.ª desde la derecha); el cliente cambia la primera cada vez.
        codigos = [pedir(self.url + "/api/consultas", "POST", CONSULTA, {
            "Origin": WEB, "X-Forwarded-For": f"1.2.3.{i}, 198.51.100.7, 10.0.0.1"})[0] for i in range(4)]
        self.assertEqual(codigos, [201, 201, 201, 429])
        otra = pedir(self.url + "/api/consultas", "POST", CONSULTA, {
            "Origin": WEB, "X-Forwarded-For": "1.2.3.4, 198.51.100.8, 10.0.0.1"})[0]
        self.assertEqual(otra, 201)
        self.assertNotIn("198.51.100", self.registro.read_text(encoding="utf-8"))

    def test_diagnostico_no_muestra_ips(self):
        _, _, cuerpo = pedir(self.url + "/api/diagnostico-ip", encabezados={
            "X-Forwarded-For": "1.1.1.1, 203.0.113.9, 10.0.0.2", "CF-Connecting-IP": "203.0.113.9"})
        self.assertEqual(cuerpo["entradas_x_forwarded_for"], 3)
        self.assertTrue(cuerpo["coincide_con_cf_connecting_ip"])
        self.assertEqual(cuerpo["posicion_que_coincide"], 2)
        self.assertNotIn("203.0.113", json.dumps(cuerpo))


class PruebaDeLaIpDelCliente(unittest.TestCase):
    def test_cuenta_desde_la_derecha(self):
        self.assertEqual(seguridad.ip_del_cliente("10.0.0.9", "9.9.9.9, 203.0.113.1, 10.0.0.1", 2), "203.0.113.1")
        self.assertEqual(seguridad.ip_del_cliente("10.0.0.9", "203.0.113.1, 104.16.0.1, 10.0.0.1", 3), "203.0.113.1")

    def test_sin_configurar_usa_la_conexion(self):
        self.assertEqual(seguridad.ip_del_cliente("10.0.0.9", "9.9.9.9", 0), "10.0.0.9")

    def test_casos_raros_usan_la_conexion(self):
        self.assertEqual(seguridad.ip_del_cliente("10.0.0.9", None, 2), "10.0.0.9")
        self.assertEqual(seguridad.ip_del_cliente("10.0.0.9", "203.0.113.1", 2), "10.0.0.9")          # lista corta
        self.assertEqual(seguridad.ip_del_cliente("10.0.0.9", "no-es-ip, 10.0.0.1", 2), "10.0.0.9")   # valor inválido

    def test_ajustes_por_defecto(self):
        ajustes = configuracion.leer_ajustes({})
        self.assertFalse(ajustes["modo_api"])
        self.assertEqual(ajustes["posicion_ip"], 0)
        self.assertEqual(ajustes["origenes"], {"http://localhost:8000", "http://127.0.0.1:8000"})
        self.assertEqual(configuracion.leer_ajustes({"POSICION_IP_CLIENTE": "x"})["posicion_ip"], 0)

    def test_el_limite_sale_del_config_del_frontend(self):
        self.assertEqual(configuracion.CONFIG_PUBLICA, RAIZ / "frontend" / "config.json")
        self.assertEqual(configuracion.leer_limite(), 60)


if __name__ == "__main__":
    unittest.main()
