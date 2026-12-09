"""Dónde se guardan las consultas ya validadas.

Cada almacén tiene un `nombre` y un método `guardar(entrada)`. El manejador HTTP no sabe cuál
se usa: así se cambia el archivo local por Supabase sin tocar el resto del servidor.
"""
import json
import threading


class AlmacenArchivo:
    """Una línea JSON por consulta. Para el modo local y las pruebas.

    No sirve en Render: allí el disco se borra cada vez que el servicio se reinicia o se duerme.
    """
    nombre = "archivo"

    def __init__(self, ruta):
        self.ruta = ruta
        self.candado = threading.Lock()

    def guardar(self, entrada):
        with self.candado:
            self.ruta.parent.mkdir(parents=True, exist_ok=True)
            with open(self.ruta, "a", encoding="utf-8") as archivo:
                archivo.write(json.dumps(entrada, ensure_ascii=False) + "\n")
