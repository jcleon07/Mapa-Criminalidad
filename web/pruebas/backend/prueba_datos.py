"""Pruebas de los scripts de datos (enablers HU_02a a HU_02d) sobre una ciudad de mentira.

    python -m unittest discover -s pruebas/backend -p "prueba_*.py"     (desde la carpeta web/)
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
ETL = RAIZ / "backend" / "etl"
sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(ETL))
import datos_de_prueba  # noqa: E402


class PruebaDeDatos(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.carpeta = Path(tempfile.mkdtemp(prefix="ruta_segura_"))
        (cls.carpeta / "frontend").mkdir()
        shutil.copy(RAIZ / "frontend" / "config.json", cls.carpeta / "frontend" / "config.json")
        datos_de_prueba.crear(cls.carpeta)
        cls.casos = datos_de_prueba.crear_fuente_csv(cls.carpeta / "fuente.csv")
        entorno = {**os.environ, "RUTA_SEGURA_RAIZ": str(cls.carpeta), "PYTHONIOENCODING": "utf-8"}
        ejecutar = lambda *args: subprocess.run([sys.executable, *args], env=entorno, capture_output=True, text=True, encoding="utf-8")
        cls.construir = ejecutar(str(ETL / "construir_datos.py"))
        cls.cargar = ejecutar(str(ETL / "cargar_hurtos.py"), str(cls.carpeta / "fuente.csv"))
        web = cls.carpeta / "frontend" / "datos"      # lo que lee la aplicación
        leer = lambda nombre, carpeta=web: json.loads((carpeta / nombre).read_text(encoding="utf-8"))
        cls.sectores = leer("sectores.json")
        cls.indice = leer("red/indice.json")
        cls.reporte = leer("reporte_carga.json", cls.carpeta / "datos")   # reporte interno del ETL
        cls.hurtos = leer("hurtos.json") if (web / "hurtos.json").exists() else None

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.carpeta, ignore_errors=True)

    def test_sectores_urbanos_con_area_localidad_y_vecinas(self):
        self.assertEqual(self.construir.returncode, 0, self.construir.stdout + self.construir.stderr)
        sectores = self.sectores["sectores"]
        self.assertEqual(len(sectores), 120)
        self.assertEqual([s["n"] for s in self.sectores["otros"]], ["VEREDA DE PRUEBA"])
        uno = next(s for s in sectores if s["n"] == "BARRIO 1 A")
        self.assertAlmostEqual(uno["a"], 0.008 * 110574 * 0.008 * 111320 * 0.99671, delta=uno["a"] * 0.001)
        self.assertEqual(uno["l"], "01")
        self.assertNotIn("v", uno)                       # sector interior: no limita con otra localidad
        borde = next(s for s in sectores if s["n"] == "BARRIO 6 E")
        self.assertEqual(borde["l"], "01")
        self.assertEqual(borde["v"], ["02", "03", "04"])   # esquina donde se tocan las cuatro localidades
        self.assertAlmostEqual(self.sectores["area_ciudad_m2"], sum(s["a"] for s in sectores))

    def test_red_peatonal_y_sector_de_cada_tramo(self):
        indice = self.indice
        self.assertGreater(indice["tramos"], 15000)
        self.assertEqual(indice["tramos_sin_sector"], 0)   # ningún tramo queda sin R (HU_02d)
        self.assertGreater(indice["tramos_en_limite"], 1000)
        celdas = [json.loads(p.read_text(encoding="utf-8")) for p in (self.carpeta / "frontend" / "datos" / "red").glob("c_*.json")]
        self.assertEqual(sum(len(c["y"]) for c in celdas), indice["nodos"])
        self.assertEqual(sum(len(c["u"]) for c in celdas), indice["tramos"])
        self.assertTrue(all(s >= 0 for c in celdas for s in c["s"]))
        # La autopista y la vía privada no son transitables; la isla sin conexión se descarta.
        self.assertIn("187 vías en 1 celdas descargadas; 185 transitables a pie", self.construir.stdout)
        self.assertIn("(1 descartados por estar en islas sin conexión)", self.construir.stdout)

    def test_ids_de_openstreetmap_para_la_base(self):
        """datos/red_osm.json: un id de OSM por nodo y una vía (con su nombre) por tramo, en el orden de la red."""
        osm = json.loads((self.carpeta / "datos" / "red_osm.json").read_text(encoding="utf-8"))
        self.assertEqual(len(osm["nodos"]), self.indice["nodos"])
        self.assertEqual(len(osm["tramos"]), self.indice["tramos"])
        self.assertEqual(len(set(osm["nodos"])), len(osm["nodos"]))
        self.assertTrue(all(len(tramo) == 2 and isinstance(tramo[0], int) for tramo in osm["tramos"]))

    def test_carga_normalizacion_y_emparejamiento(self):
        self.assertIsNotNone(self.hurtos, self.cargar.stdout + self.cargar.stderr)
        resumen = self.hurtos["resumen"]
        self.assertEqual(resumen["casos_leidos"], self.casos)
        self.assertEqual(resumen["excluidos_sin_fecha_hora_o_barrio"], {"registros": 2, "casos": 3})
        self.assertEqual(resumen["casos_validos"], 93)
        # Sin cruce: BARRIO 1 A en una localidad lejana (5), ZONA INEXISTENTE (7) y CENTRO (3).
        self.assertEqual(resumen["casos_sin_emparejar"], 15)
        self.assertEqual(resumen["casos_emparejados"], 78)
        self.assertEqual(resumen["porcentaje_emparejado"], round(100 * 78 / 93, 1))
        self.assertEqual(resumen["casos_por_regla"], {"nombre_aproximado": 20, "nombre_y_localidad": 58})
        self.assertTrue(resumen["aceptada"])
        sin_cruce = {f["barrio"]: f["casos"] for f in self.reporte["sin_cruce_con_mas_casos"]}
        self.assertEqual(sin_cruce, {"ZONA INEXISTENTE E-2": 7, "BARRIO 1 A E-4": 5, "CENTRO": 3})
        self.assertEqual((self.hurtos["primer_mes"], self.hurtos["ultimo_mes"]), ("2021-01", "2021-03"))

    def test_totales_por_sector_mes_y_franja(self):
        codigo = {s["n"]: s["c"] for s in self.sectores["sectores"]}
        series = self.hurtos["sectores"]
        self.assertEqual(series[codigo["BARRIO 6 E"]], {"dia": [30, 0, 0], "noche": [0, 10, 0]})
        self.assertEqual(series[codigo["BARRIO 6 F"]], {"dia": [0, 0, 0], "noche": [0, 20, 0]})
        self.assertEqual(series[codigo["BARRIO 7 E"]], {"dia": [0, 0, 4], "noche": [0, 0, 8]})   # 05:59 es noche, 06:00 es día
        self.assertEqual(self.hurtos["totales"], {"dia": [30, 0, 25], "noche": [0, 30, 8]})

    def test_la_carga_se_rechaza_si_no_alcanza_la_meta(self):
        import cargar_hurtos
        from comun import leer_config
        config = {**leer_config(), "meta_emparejamiento": 0.95}
        registros, _ = cargar_hurtos.leer_csv(self.carpeta / "fuente.csv")
        hurtos, reporte = cargar_hurtos.procesar(registros, self.sectores, config)
        self.assertFalse(hurtos["resumen"]["aceptada"])
        self.assertEqual(reporte["sin_cruce_con_mas_casos"][0]["barrio"], "ZONA INEXISTENTE E-2")

    def test_normalizacion_de_nombres(self):
        import cargar_hurtos as ch
        self.assertEqual(ch.separar_localidad("CHAPINERO CENTRAL E-2"), ("CHAPINERO CENTRAL", "02"))
        self.assertEqual(ch.separar_localidad("AEROPUERTO EL DORADO"), ("AEROPUERTO EL DORADO", ""))
        self.assertEqual(ch.normalizar("Quiroga II Sector"), "QUIROGA II")
        self.assertEqual(ch.normalizar("ESPAÑOLA TERCERA ETAPA"), "ESPANOLA III")
        self.assertEqual(ch.normalizar("LOS OLIVOS 1 SECTOR"), "LOS OLIVOS I")
        self.assertEqual(ch.normalizar("URB. TOBERÍN"), "TOBERIN")
        self.assertEqual(ch.normalizar("QUINTA CAMACHO"), "QUINTA CAMACHO")


if __name__ == "__main__":
    unittest.main()
