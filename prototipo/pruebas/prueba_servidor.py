"""Pruebas del servidor local: registro anónimo (HU_02e) y protección contra abuso (RNF_02).

    python -m unittest pruebas/prueba_servidor.py     (desde la carpeta del prototipo)
"""
import json
import sys
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "scripts"))
import servidor  # noqa: E402

CONSULTA = {"periodo_desde": "2021-01", "periodo_hasta": "2021-12", "franja": "noche", "nivel": "medio",
            "distancia_corta_m": 1200, "riesgo_corta": 2340, "distancia_alternativa_m": 1380,
            "riesgo_alternativa": 1610, "tiempo_calculo_ms": 85, "resultado": "ok"}


class PruebaDelServidor(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.carpeta = Path(tempfile.mkdtemp(prefix="ruta_segura_srv_"))
        servidor.REGISTRO = cls.carpeta / "consultas.jsonl"
        cls.http = servidor.crear_servidor(0)
        servidor.Manejador.limitador = servidor.Limitador(5)       # límite pequeño para la prueba
        servidor.Manejador.log_message = lambda *args: None
        cls.url = f"http://127.0.0.1:{cls.http.server_address[1]}"
        threading.Thread(target=cls.http.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.http.shutdown()

    def enviar(self, cuerpo, crudo=None):
        datos = crudo if crudo is not None else json.dumps(cuerpo).encode("utf-8")
        peticion = urllib.request.Request(self.url + "/api/consultas", data=datos, headers={"Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(peticion) as respuesta:
                return respuesta.status
        except urllib.error.HTTPError as error:
            return error.code

    def test_1_guarda_solo_los_campos_previstos_y_sin_ip(self):
        self.assertEqual(self.enviar(CONSULTA), 201)
        entrada = json.loads(servidor.REGISTRO.read_text(encoding="utf-8").splitlines()[-1])
        self.assertEqual(set(entrada), {"fecha", *CONSULTA})
        self.assertNotIn("127.0.0.1", json.dumps(entrada))

    def test_2_rechaza_coordenadas_y_datos_mal_formados(self):
        self.assertEqual(self.enviar({**CONSULTA, "origen_lat": 4.63}), 400)          # campo no permitido
        self.assertEqual(self.enviar({**CONSULTA, "franja": "4.63,-74.08"}), 400)     # texto con forma de coordenada
        self.assertEqual(self.enviar({**CONSULTA, "distancia_corta_m": "mil"}), 400)  # tipo equivocado
        self.assertEqual(self.enviar(None, crudo=b"esto no es json"), 400)
        self.assertEqual(len(servidor.REGISTRO.read_text(encoding="utf-8").splitlines()), 1)

    def test_3_limite_de_solicitudes_por_minuto(self):
        codigos = [self.enviar(CONSULTA) for _ in range(4)]     # ya van 5 solicitudes de las pruebas anteriores
        self.assertEqual(codigos, [429, 429, 429, 429])

    def test_4_el_limite_es_por_ip_y_se_renueva_al_minuto(self):
        limitador = servidor.Limitador(2)
        self.assertEqual([limitador.permitir("a", 0), limitador.permitir("a", 1), limitador.permitir("a", 2)], [True, True, False])
        self.assertTrue(limitador.permitir("b", 2))
        self.assertTrue(limitador.permitir("a", 61.5))
        self.assertNotIn("b", [ip for ip in limitador.marcas if limitador.marcas[ip]] if limitador.permitir("c", 200) else [])

    def test_5_no_sirve_los_registros_ni_los_datos_crudos(self):
        for ruta in ("/registros/consultas.jsonl", "/datos/crudos/sectores.geojson", "/scripts/servidor.py"):
            with self.assertRaises(urllib.error.HTTPError) as error:
                urllib.request.urlopen(self.url + ruta)
            self.assertEqual(error.exception.code, 403)
        with urllib.request.urlopen(self.url + "/js/app.js") as respuesta:
            self.assertEqual(respuesta.headers.get_content_type(), "text/javascript")


if __name__ == "__main__":
    unittest.main()
