"""Tiempos reales en Render: arranque en frío y latencia de la API, y descarga de datos del sitio estático.

Se ejecuta desde tu computador, en la carpeta web/ (antes, node pruebas/carga/banco_rutas.mjs):

    python pruebas/carga/latencia_render.py --frio     # SOLO si nadie usó la API en los últimos 16 min
    python pruebas/carga/latencia_render.py            # API despierta

Partes:
  1. Arranque en frío (con --frio): cuánto tarda la primera respuesta de la API dormida.
  2. API: 50 solicitudes en ~1 minuto desde 5 usuarios (dentro del límite de 60/min por IP).
     Las consultas de prueba se guardan con resultado = 'prueba_carga'. Las búsquedas usan 3 direcciones
     que quedan en la caché, para no cargar a Nominatim.
  3. Web: descarga de los archivos de arranque y de las celdas de un viaje real de cada tramo de distancia
     (los del último banco_rutas), con 6 descargas en paralelo como un navegador. Se repite 3 veces.
  4. 20 usuarios simultáneos descargando los archivos de arranque (comprueba que el sitio no falla).
     Comparten tu conexión, así que el tiempo por usuario no representa 20 celulares independientes.
  5. Los mismos datos desde la base (Supabase) por la API: arranque (sectores, hurtos, índice) y las celdas
     de cada viaje en una sola solicitud POST /api/red/celdas. Espera un minuto antes, por el límite por IP.
  6. RNF_01 de punta a punta: descarga medida + cálculo (p95 del banco), y estimación a 5, 10 y 20 Mbps,
     con los archivos del sitio estático y con la base.
"""
import argparse
import glob
import json
import sys
import threading
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
API = json.loads((RAIZ / "frontend" / "config.json").read_text(encoding="utf-8"))["api_publica"].rstrip("/")
WEB = "https://ruta-segura-bogota.onrender.com"
ARRANQUE = ["/", "/config.json", "/css/estilos.css", "/js/app.js", "/vendor/leaflet/leaflet.js",
            "/datos/sectores.json", "/datos/hurtos.json", "/datos/red/indice.json"]
CONSULTA = {"periodo_desde": "2021-01", "periodo_hasta": "2021-12", "franja": "noche", "nivel": "medio",
            "distancia_corta_m": 1200, "riesgo_corta": 2340, "distancia_alternativa_m": 1380,
            "riesgo_alternativa": 1610, "tiempo_calculo_ms": 85, "resultado": "prueba_carga"}
DIRECCIONES = ["Cra 8 # 10-65", "Kr 45 26-85", "Plaza de Bolívar"]
salida = []


def decir(texto=""):
    print(texto, flush=True)
    salida.append(texto)


def percentil(valores, q):
    v = sorted(valores)
    if not v:
        return float("nan")
    pos = (len(v) - 1) * q
    return v[int(pos)] + (v[min(int(pos) + 1, len(v) - 1)] - v[int(pos)]) * (pos - int(pos))


def pedir(url, cuerpo=None, comprimido=False, espera=120):
    """Devuelve (código, bytes transferidos, segundos)."""
    encabezados = {"User-Agent": "latencia-render", "Origin": WEB}
    if cuerpo is not None:
        encabezados["Content-Type"] = "application/json"
    if comprimido:
        encabezados["Accept-Encoding"] = "gzip, br"
    peticion = urllib.request.Request(url, data=None if cuerpo is None else json.dumps(cuerpo).encode(), headers=encabezados)
    inicio = time.perf_counter()
    try:
        with urllib.request.urlopen(peticion, timeout=espera) as r:
            datos = r.read()
            return r.status, len(datos), time.perf_counter() - inicio
    except urllib.error.HTTPError as e:
        with e:
            return e.code, 0, time.perf_counter() - inicio
    except OSError:
        return 0, 0, time.perf_counter() - inicio


def descargar(rutas, paralelas=6):
    """Descarga en paralelo como un navegador. Devuelve (segundos, bytes, errores)."""
    inicio = time.perf_counter()
    with ThreadPoolExecutor(paralelas) as grupo:
        resultados = list(grupo.map(lambda ruta: pedir(WEB + ruta, comprimido=True), rutas))
    return time.perf_counter() - inicio, sum(r[1] for r in resultados), sum(1 for r in resultados if r[0] != 200)


def main():
    global API, WEB
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    opciones = argparse.ArgumentParser()
    opciones.add_argument("--frio", action="store_true", help="mide el arranque en frío (API sin uso en 16 min)")
    opciones.add_argument("--api", default=API)
    opciones.add_argument("--web", default=WEB)
    args = opciones.parse_args()
    API, WEB = args.api.rstrip("/"), args.web.rstrip("/")
    banco = sorted(glob.glob(str(RAIZ / "docs" / "evidencias" / "banco_rutas_*.json")))
    if not banco:
        print("Falta el banco de rutas: ejecuta antes  node pruebas/carga/banco_rutas.mjs")
        return 1
    banco = json.loads(Path(banco[-1]).read_text(encoding="utf-8"))
    decir(f"# Tiempos en Render ({datetime.now():%Y-%m-%d %H:%M})\n\nAPI: {API} · Web: {WEB}\n")

    decir("## 1. Arranque en frío de la API")
    if args.frio:
        codigo, _, segundos = pedir(f"{API}/api/salud", espera=180)
        decir(f"Primera respuesta: {segundos:.1f} s (código {codigo}).")
    else:
        decir("No medido en esta corrida (usa --frio con la API sin uso en los últimos 16 min).")
    pedir(f"{API}/api/salud", espera=180)        # asegura que esté despierta para lo demás

    decir("\n## 2. API en producción: 5 usuarios, 50 solicitudes en ~1 minuto")
    for direccion in DIRECCIONES:
        pedir(f"{API}/api/direcciones", {"direccion": direccion})          # deja las 3 en la caché
    registros, candado = [], threading.Lock()

    def usuario(n):
        for i in range(10):
            tipo = ("GET /api/salud", "POST /api/consultas", "POST /api/consultas", "POST /api/direcciones", "POST /api/consultas")[(n + i) % 5]
            if tipo == "GET /api/salud":
                resultado = pedir(f"{API}/api/salud")
            elif tipo == "POST /api/consultas":
                resultado = pedir(f"{API}/api/consultas", CONSULTA)
            else:
                resultado = pedir(f"{API}/api/direcciones", {"direccion": DIRECCIONES[(n + i) % 3]})
            with candado:
                registros.append((tipo, resultado[0], resultado[2] * 1000))
            time.sleep(5.5)
    hilos = [threading.Thread(target=usuario, args=(n,)) for n in range(5)]
    for h in hilos:
        h.start()
    for h in hilos:
        h.join()
    decir("| Solicitud | Cantidad | Errores | Mediana (ms) | p95 (ms) | Máximo (ms) |\n|---|---|---|---|---|---|")
    for tipo in sorted({r[0] for r in registros}):
        ok = [r[2] for r in registros if r[0] == tipo and r[1] in (200, 201)]
        errores = sum(1 for r in registros if r[0] == tipo and r[1] not in (200, 201))
        decir(f"| {tipo} | {len(ok) + errores} | {errores} | {percentil(ok, .5):.0f} | {percentil(ok, .95):.0f} | {max(ok) if ok else float('nan'):.0f} |")
    codigos = sorted({r[1] for r in registros if r[1] not in (200, 201)})
    if codigos:
        decir(f"Códigos de error vistos: {codigos}")

    decir("\n## 3. Descarga desde el sitio estático (6 en paralelo, comprimido, 3 repeticiones)")
    decir("| Qué | Archivos | KB transferidos | Mejor (s) | Peor (s) | Errores |\n|---|---|---|---|---|---|")
    medidas = {}
    conjuntos = [("Arranque de la app", ARRANQUE)]
    for tramo, datos in banco["por_tramo"].items():
        pares = [p for p in banco["pares"] if p["tramo"] == tramo]
        objetivo = datos["kb_celdas_p95"]
        par = min(pares, key=lambda p: abs(p["kb_celdas"] - objetivo))       # un viaje real cerca del p95 de su tramo
        conjuntos.append((f"Celdas, viaje de {tramo} (p95)", [f"/datos/red/c_{c}.json" for c in par["claves"]]))
    for nombre, rutas in conjuntos:
        tiempos, kb, errores = [], 0, 0
        for _ in range(3):
            segundos, transferidos, fallidos = descargar(rutas)
            tiempos.append(segundos)
            kb, errores = transferidos / 1024, errores + fallidos
        medidas[nombre] = (min(tiempos), max(tiempos), kb)
        decir(f"| {nombre} | {len(rutas)} | {kb:.0f} | {min(tiempos):.2f} | {max(tiempos):.2f} | {errores} |")
    nombre_mayor = conjuntos[-1][0]
    mejor, _, kb_mayor = medidas[nombre_mayor]
    mbps = kb_mayor * 1024 * 8 / mejor / 1e6
    decir(f"Velocidad de descarga observada en tu conexión: ~{mbps:.0f} Mbps.")

    decir("\n## 4. 20 usuarios simultáneos descargando el arranque")
    resultados = []
    hilos = [threading.Thread(target=lambda: resultados.append(descargar(ARRANQUE))) for _ in range(20)]
    for h in hilos:
        h.start()
    for h in hilos:
        h.join()
    decir(f"Errores: {sum(r[2] for r in resultados)} · tiempo por usuario: mediana {percentil([r[0] for r in resultados], .5):.1f} s, "
          f"peor {max(r[0] for r in resultados):.1f} s (los 20 comparten tu conexión).")

    decir("\n## 5. Los mismos datos desde la base (API → Supabase), 3 repeticiones")
    decir("Espera de 61 s para no superar el límite de 60 solicitudes por minuto por IP…")
    time.sleep(61)
    pedir(f"{API}/api/salud", espera=180)
    decir("| Qué | Solicitudes | KB transferidos | Mejor (s) | Peor (s) | Errores |\n|---|---|---|---|---|---|")
    desde_base = {}
    rutas_base = ["/api/datos/sectores", "/api/datos/hurtos", "/api/red/indice"]
    for nombre, rutas in conjuntos:
        tiempos, kb, errores = [], 0, 0
        for _ in range(3):
            inicio = time.perf_counter()
            if nombre == "Arranque de la app":
                with ThreadPoolExecutor(3) as grupo:
                    resultados = list(grupo.map(lambda ruta: pedir(API + ruta, comprimido=True), rutas_base))
            else:
                claves = [r.split("c_")[1].removesuffix(".json") for r in rutas]
                resultados = [pedir(f"{API}/api/red/celdas", {"claves": claves}, comprimido=True)]
            tiempos.append(time.perf_counter() - inicio)
            kb = sum(r[1] for r in resultados) / 1024
            errores += sum(1 for r in resultados if r[0] != 200)
        desde_base[nombre] = (min(tiempos), max(tiempos), kb)
        cuantas = 3 if nombre == "Arranque de la app" else 1
        decir(f"| {nombre} | {cuantas} | {kb:.0f} | {min(tiempos):.2f} | {max(tiempos):.2f} | {errores} |")
    decir("El arranque desde la base solo trae los datos (sectores, hurtos e índice); el código sigue saliendo del sitio estático.")

    decir("\n## 6. RNF_01 de punta a punta (≤ 5 s): descarga de celdas + cálculo")
    decir("| Tramo | Cálculo p95 (s) | Descarga archivos (s) | Total archivos (s) | Descarga base (s) | Total base (s) | A 5 Mbps (s) | A 10 Mbps (s) | A 20 Mbps (s) |\n|---|---|---|---|---|---|---|---|---|")
    for nombre, _ in conjuntos[1:]:
        tramo = nombre.split("de ")[1].split(" (")[0]
        calculo = banco["por_tramo"][tramo]["frio"]["p95"] / 1000
        mejor, peor, kb = medidas[nombre]
        peor_base = desde_base[nombre][1]
        estimar = lambda velocidad: kb * 1024 * 8 / (velocidad * 1e6) + calculo
        decir(f"| {tramo} | {calculo:.2f} | {peor:.2f} | {peor + calculo:.2f} | {peor_base:.2f} | {peor_base + calculo:.2f} | "
              f"{estimar(5):.1f} | {estimar(10):.1f} | {estimar(20):.1f} |")
    decir("\nCálculo: banco_rutas en " + banco["equipo"]["cpu"] + ". Descarga: tu conexión (peor de 3). "
          "Las celdas ya descargadas quedan en memoria durante la sesión: solo la primera consulta de una zona paga la descarga.")

    carpeta = RAIZ / "docs" / "evidencias"
    archivo = carpeta / f"latencia_render_{datetime.now():%Y-%m-%d_%H%M}.md"
    archivo.write_text("\n".join(salida) + "\n", encoding="utf-8")
    print(f"\nResultado guardado en {archivo.relative_to(RAIZ)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
