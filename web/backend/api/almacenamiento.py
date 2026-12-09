"""Dónde se guardan las consultas ya validadas.

Cada almacén tiene un `nombre` y un método `guardar(entrada)`. El manejador HTTP no sabe cuál
se usa: así se cambia el archivo local por Supabase sin tocar el resto del servidor.
"""
import json
import threading
import urllib.error
import urllib.request


class ErrorDeAlmacen(Exception):
    """No se pudo guardar. El mensaje solo dice qué falló (código o tipo), nunca los datos ni la clave."""


class AlmacenArchivo:
    """Una línea JSON por consulta. Para el modo local y las pruebas.

    No sirve en Render: allí el disco se borra cada vez que el servicio se reinicia o se duerme.
    """
    nombre = "archivo"

    def __init__(self, ruta):
        self.ruta = ruta
        self.candado = threading.Lock()

    def guardar(self, entrada):
        try:
            with self.candado:
                self.ruta.parent.mkdir(parents=True, exist_ok=True)
                with open(self.ruta, "a", encoding="utf-8") as archivo:
                    archivo.write(json.dumps(entrada, ensure_ascii=False) + "\n")
        except OSError as error:
            raise ErrorDeAlmacen(f"archivo: {type(error).__name__}") from None


class AlmacenSupabase:
    """Inserta cada consulta en la tabla `consulta` de Supabase con su API REST (PostgREST).

    - La clave secreta va en el encabezado `apikey` (no en Authorization), como indica Supabase.
    - Supabase rechaza la clave secreta si la petición parece de un navegador; por eso el servidor
      se identifica con su propio User-Agent.
    - `Prefer: return=minimal`: Supabase no devuelve la fila; el servidor solo necesita insertar.
    - Tiempo máximo de espera corto: si la base no responde, la API contesta 503 y sigue atendiendo.
    """
    nombre = "supabase"
    AGENTE = "RutaSeguraBogota-API/1.0 (Universidad Nacional de Colombia)"

    def __init__(self, url, clave, tabla="consulta", espera=5.0):
        self.destino = f"{url.rstrip('/')}/rest/v1/{tabla}"
        self.clave = clave
        self.espera = espera

    def guardar(self, entrada):
        peticion = urllib.request.Request(
            self.destino, data=json.dumps(entrada).encode("utf-8"), method="POST",
            headers={"apikey": self.clave, "Content-Type": "application/json",
                     "Prefer": "return=minimal", "User-Agent": self.AGENTE})
        try:
            with urllib.request.urlopen(peticion, timeout=self.espera) as respuesta:
                if respuesta.status not in (200, 201, 204):
                    raise ErrorDeAlmacen(f"Supabase respondió {respuesta.status}")
        except urllib.error.HTTPError as error:
            # No se lee ni se muestra el cuerpo del error: podría repetir los datos enviados.
            raise ErrorDeAlmacen(f"Supabase respondió {error.code}") from None
        except (urllib.error.URLError, TimeoutError, OSError) as error:
            raise ErrorDeAlmacen(f"Supabase no responde ({type(error).__name__})") from None
