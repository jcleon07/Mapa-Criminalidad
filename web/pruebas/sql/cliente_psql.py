"""Cliente que imita las llamadas RPC de Supabase ejecutando las funciones con psql, como service_role.

Lo usan las pruebas de la carga y de la API contra un PostgreSQL local (pruebas/sql/preparar_local.sh).
"""
import json
import os
import subprocess
import tempfile


class ClientePsql:
    def __init__(self, base="ruta_segura_prueba"):
        self.base = base

    def ejecutar(self, sql):
        with tempfile.NamedTemporaryFile("w", suffix=".sql", delete=False, encoding="utf-8") as archivo:
            archivo.write(sql)
        try:
            return subprocess.run(["psql", "-X", "-q", "-At", "-v", "ON_ERROR_STOP=1", "-d", self.base, "-f", archivo.name],
                                  capture_output=True, text=True, check=True, env=os.environ).stdout
        except subprocess.CalledProcessError as error:
            raise RuntimeError(error.stderr.strip()[:500]) from None
        finally:
            os.unlink(archivo.name)

    def insertar_consulta(self, fila):
        texto = json.dumps(fila, ensure_ascii=False)
        self.ejecutar("set role service_role;\ninsert into public.consulta (fecha, periodo_desde, periodo_hasta, franja, nivel, "
                      "distancia_corta_m, riesgo_corta, distancia_alternativa_m, riesgo_alternativa, tiempo_calculo_ms, "
                      "resultado, fuente_datos) select fecha, periodo_desde, periodo_hasta, franja, nivel, distancia_corta_m, "
                      "riesgo_corta, distancia_alternativa_m, riesgo_alternativa, tiempo_calculo_ms, resultado, fuente_datos "
                      f"from json_populate_record(null::public.consulta, $j${texto}$j$::json);\n")

    def rpc(self, nombre, argumentos=None):
        partes = []
        for clave, valor in (argumentos or {}).items():
            texto = json.dumps(valor, ensure_ascii=False)
            tipo = "text[]" if isinstance(valor, list) and all(isinstance(v, str) for v in valor) and nombre == "red_celdas" else "json"
            if tipo == "text[]":
                partes.append(f"{clave} => (select array_agg(x) from json_array_elements_text($j${texto}$j$) x)")
            else:
                partes.append(f"{clave} => $j${texto}$j$::json")
        salida = self.ejecutar(f"set role service_role;\nselect public.{nombre}({', '.join(partes)});\n")
        texto = salida.strip().splitlines()[-1] if salida.strip() else ""
        return json.loads(texto) if texto else None
