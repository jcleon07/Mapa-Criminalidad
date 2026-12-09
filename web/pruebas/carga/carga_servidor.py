"""Prueba de carga del servidor en local: 20 usuarios simultáneos sin pausa (peor caso).

    python pruebas/carga/carga_servidor.py                  # 20 usuarios, 60 s
    python pruebas/carga/carga_servidor.py --usuarios 40 --segundos 30

Levanta en otro proceso el MISMO código de la API con:
  - el límite por IP subido (aquí todas las solicitudes salen de 127.0.0.1; con el límite real se medirían 429),
  - las consultas guardadas en un archivo temporal (no en Supabase),
  - un Nominatim falso (una prueba de carga contra el Nominatim real está prohibida por su política).
Mide lo que hace nuestro código en este equipo. No mide la red, Supabase ni la CPU de Render (eso lo hace
latencia_render.py). Cada usuario repite: 70 % POST /api/consultas, 20 % GET /api/salud, 10 % POST /api/direcciones.
"""
import argparse
import json
import os
import random
import subprocess
import sys
import tempfile
import threading
import time
import urllib.error
import urllib.request
from datetime import datetime
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
CONSULTA = {"periodo_desde": "2021-01", "periodo_hasta": "2021-12", "franja": "noche", "nivel": "medio",
            "distancia_corta_m": 1200, "riesgo_corta": 2340, "distancia_alternativa_m": 1380,
            "riesgo_alternativa": 1610, "tiempo_calculo_ms": 85, "resultado": "prueba_carga"}
DIRECCIONES = ["Cra 8 # 10-65", "Kr 45 26-85", "Plaza de Bolívar"]

# Proceso servidor: API real + Nominatim falso, ambos en puertos libres. Imprime los dos puertos.
SERVIDOR = r'''
import json, sys, threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
sys.path.insert(0, sys.argv[1])
from backend.api import configuracion, servidor
from backend.api.almacenamiento import AlmacenArchivo
from backend.api.direcciones import BuscadorDeDirecciones, ClienteNominatim, TurnoGlobal
from backend.api.manejador import Manejador
from backend.api.perimetro import PerimetroPerezoso

class Nominatim(BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def do_GET(self):
        cuerpo = json.dumps([{"lat": "4.5981", "lon": "-74.0760", "name": "Plaza de Bolívar", "category": "place", "address": {}}]).encode()
        self.send_response(200); self.send_header("Content-Length", str(len(cuerpo))); self.end_headers(); self.wfile.write(cuerpo)

Manejador.log_message = lambda *a: None
nominatim = ThreadingHTTPServer(("127.0.0.1", 0), Nominatim)
threading.Thread(target=nominatim.serve_forever, daemon=True).start()
buscador = BuscadorDeDirecciones(ClienteNominatim(f"http://127.0.0.1:{nominatim.server_address[1]}", "", [[4.40, -74.30], [4.90, -73.95]]),
                                 PerimetroPerezoso(), turno=TurnoGlobal())
api = servidor.crear_servidor(0, ajustes=configuracion.leer_ajustes({}), limite=10_000_000,
                              almacen=AlmacenArchivo(Path(sys.argv[2])), buscador=buscador)
print(api.server_address[1], flush=True)
api.serve_forever()
'''


def percentil(valores, q):
    v = sorted(valores)
    if not v:
        return None
    pos = (len(v) - 1) * q
    return v[int(pos)] + (v[min(int(pos) + 1, len(v) - 1)] - v[int(pos)]) * (pos - int(pos))


def pedir(url, ruta, cuerpo=None):
    datos = None if cuerpo is None else json.dumps(cuerpo).encode()
    peticion = urllib.request.Request(url + ruta, data=datos, headers={"Content-Type": "application/json"})
    inicio = time.perf_counter()
    try:
        with urllib.request.urlopen(peticion, timeout=30) as r:
            r.read()
            codigo = r.status
    except urllib.error.HTTPError as e:
        e.close()
        codigo = e.code
    except OSError:
        codigo = 0
    return codigo, (time.perf_counter() - inicio) * 1000


def usuario(url, fin, semilla, registros):
    azar = random.Random(semilla)
    while time.perf_counter() < fin:
        tirada = azar.random()
        if tirada < 0.7:
            nombre, codigo, ms = "POST /api/consultas", *pedir(url, "/api/consultas", CONSULTA)
        elif tirada < 0.9:
            nombre, codigo, ms = "GET /api/salud", *pedir(url, "/api/salud")
        else:
            nombre, codigo, ms = "POST /api/direcciones", *pedir(url, "/api/direcciones", {"direccion": azar.choice(DIRECCIONES)})
        registros.append((nombre, codigo, ms))


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    opciones = argparse.ArgumentParser()
    opciones.add_argument("--usuarios", type=int, default=20)
    opciones.add_argument("--segundos", type=int, default=60)
    args = opciones.parse_args()

    archivo = Path(tempfile.mkdtemp(prefix="carga_")) / "consultas.jsonl"
    proceso = subprocess.Popen([sys.executable, "-c", SERVIDOR, str(RAIZ), str(archivo)], stdout=subprocess.PIPE, text=True,
                               env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1"})
    try:
        url = f"http://127.0.0.1:{proceso.stdout.readline().strip()}"
        for direccion in DIRECCIONES:                       # calienta la caché y el perímetro antes de medir
            pedir(url, "/api/direcciones", {"direccion": direccion})
        registros = []
        fin = time.perf_counter() + args.segundos
        hilos = [threading.Thread(target=usuario, args=(url, fin, i, registros)) for i in range(args.usuarios)]
        print(f"{args.usuarios} usuarios simultáneos, sin pausa, durante {args.segundos} s…")
        for h in hilos:
            h.start()
        for h in hilos:
            h.join()
    finally:
        proceso.terminate()
        proceso.wait()

    lineas = [f"Prueba de carga local: {args.usuarios} usuarios simultáneos sin pausa durante {args.segundos} s "
              f"({datetime.now():%Y-%m-%d %H:%M}).", "",
              "| Solicitud | Cantidad | Errores | Mediana (ms) | p95 (ms) | Máximo (ms) |", "|---|---|---|---|---|---|"]
    for nombre in sorted({r[0] for r in registros}):
        del_tipo = [r for r in registros if r[0] == nombre]
        ok = [r[2] for r in del_tipo if r[1] in (200, 201)]
        errores = len(del_tipo) - len(ok)
        lineas.append(f"| {nombre} | {len(del_tipo)} | {errores} | {percentil(ok, 0.5):.0f} | {percentil(ok, 0.95):.0f} | {max(ok):.0f} |")
    todos = [r[2] for r in registros if r[1] in (200, 201)]
    errores = sum(1 for r in registros if r[1] not in (200, 201))
    lineas += ["", f"Total: {len(registros)} solicitudes ({len(registros) / args.segundos:.0f} por segundo), {errores} errores; "
               f"mediana {percentil(todos, 0.5):.0f} ms, p95 {percentil(todos, 0.95):.0f} ms."]
    print("\n".join(lineas))
    carpeta = RAIZ / "docs" / "evidencias"
    carpeta.mkdir(parents=True, exist_ok=True)
    salida = carpeta / f"carga_local_{datetime.now():%Y-%m-%d_%H%M}.md"
    salida.write_text("# " + lineas[0] + "\n\n" + "\n".join(lineas[2:]) + "\n\nMismo código de la API con el límite por IP subido, "
                      "consultas en archivo temporal y Nominatim falso. Mide nuestro código en este equipo, no Render.\n",
                      encoding="utf-8")
    print(f"Resultado guardado en {salida.relative_to(RAIZ)}")
    return 0 if errores == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
