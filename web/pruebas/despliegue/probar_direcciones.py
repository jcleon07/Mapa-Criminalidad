"""Prueba la búsqueda de direcciones (HU_05) con direcciones reales de Bogotá a través de la API.

Solo usa lugares públicos (entidades, universidades, museos): la política de Nominatim pide no enviar
datos personales. Las búsquedas pasan por nuestra API, que respeta 1 solicitud por segundo a Nominatim.

    python pruebas/despliegue/probar_direcciones.py                         # contra la API publicada (Render)
    python pruebas/despliegue/probar_direcciones.py --api http://localhost:8000   # contra python iniciar.py

Escribe los resultados en docs/evidencias/direcciones_<fecha>.md para el dossier.
"""
import argparse
import json
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
API = json.loads((RAIZ / "frontend" / "config.json").read_text(encoding="utf-8"))["api_publica"].rstrip("/")

# (texto como lo escribiría una persona, qué debería encontrar, ¿debe haber resultados dentro de Bogotá?)
CASOS = [
    ("Cra 8 # 10-65", "Palacio Liévano (Alcaldía Mayor), La Candelaria", True),
    ("Kr 45 26-85", "Universidad Nacional, Ciudad Universitaria, Teusaquillo", True),
    ("Cl 11 No. 4-14", "Biblioteca Luis Ángel Arango, La Candelaria", True),
    ("Carrera 6 #15-88", "Museo del Oro, Santa Fe", True),
    ("Cra. 1 # 18A-12", "Universidad de los Andes, Santa Fe", True),
    ("Carrera 7 No 40-62", "Pontificia Universidad Javeriana, Chapinero", True),
    ("Kra 11 # 82-71", "Centro Comercial Andino, Chapinero", True),
    ("Av Cra 15 # 124-30", "Centro Comercial Unicentro, Usaquén", True),
    ("AK 60 # 57-60", "Biblioteca Virgilio Barco, Teusaquillo", True),
    ("Avenida Boyacá # 80-94", "Centro Comercial Titán Plaza, Engativá", True),
    ("Cl 26B # 5-93", "Planetario de Bogotá, Santa Fe", True),
    ("Plaza de Bolívar", "Plaza de Bolívar, La Candelaria (nombre de lugar, sin placa)", True),
    ("Calle 999 # 999-99", "No existe: debe responder con el mensaje de no encontrada", False),
    ("Parque Principal de Soacha", "Otro municipio: sin resultados dentro del perímetro urbano", False),
]


def buscar(api, texto):
    datos = json.dumps({"direccion": texto}).encode("utf-8")
    peticion = urllib.request.Request(f"{api}/api/direcciones", data=datos, method="POST",
                                      headers={"Content-Type": "application/json", "User-Agent": "probar-direcciones"})
    inicio = time.perf_counter()
    try:
        with urllib.request.urlopen(peticion, timeout=120) as r:
            return r.status, json.loads(r.read()), time.perf_counter() - inicio
    except urllib.error.HTTPError as e:
        with e:
            return e.code, json.loads(e.read() or b"{}"), time.perf_counter() - inicio


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    opciones = argparse.ArgumentParser()
    opciones.add_argument("--api", default=API)
    api = opciones.parse_args().api.rstrip("/")
    print(f"API: {api}\n")
    filas, correctas = [], 0
    for texto, esperado, debe_haber in CASOS:
        codigo, cuerpo, segundos = buscar(api, texto)
        resultados = cuerpo.get("resultados", []) if codigo == 200 else []
        ok = codigo == 200 and (bool(resultados) == debe_haber)
        correctas += ok
        primero = resultados[0] if resultados else {}
        print(f"[{'OK' if ok else 'REVISAR'}] {texto}  ({codigo}, {segundos:.1f} s)")
        print(f"     esperado:   {esperado}")
        if resultados:
            for r in resultados[:3]:
                print(f"     encontrado: {r['nombre']} · {r['detalle']} · {r['tipo']} · {r['lat']}, {r['lon']}")
        print(f"     mensaje:    {cuerpo.get('mensaje') or cuerpo.get('error') or '-'}")
        filas.append(f"| {texto} | {esperado} | {codigo} | {len(resultados)} | "
                     f"{primero.get('nombre', '-')} ({primero.get('detalle', '-')}, {primero.get('tipo', '-')}) | "
                     f"{cuerpo.get('mensaje') or cuerpo.get('error') or '-'} | {segundos:.1f} | {'sí' if ok else 'revisar'} |")
        time.sleep(1.1)        # no hace falta (la API ya espera su turno), pero evita depender de la caché
    print(f"\n{correctas} de {len(CASOS)} casos con el comportamiento esperado (hay o no hay resultados).")
    print("Revisa a mano que lo encontrado corresponda al lugar esperado (barrio y localidad).")

    carpeta = RAIZ / "docs" / "evidencias"
    carpeta.mkdir(parents=True, exist_ok=True)
    archivo = carpeta / f"direcciones_{datetime.now():%Y-%m-%d}.md"
    archivo.write_text(
        f"# Prueba de búsqueda de direcciones (HU_05)\n\nFecha: {datetime.now():%Y-%m-%d %H:%M}. API: {api}.\n"
        "Búsqueda: Nominatim. Datos © OpenStreetMap contributors, licencia ODbL.\n\n"
        "| Texto buscado | Esperado | Código | Resultados | Primer resultado | Mensaje | Segundos | Comportamiento esperado |\n"
        "|---|---|---|---|---|---|---|---|\n" + "\n".join(filas) +
        f"\n\n{correctas} de {len(CASOS)} casos con el comportamiento esperado. "
        "La columna «Primer resultado» se revisa a mano contra «Esperado».\n", encoding="utf-8")
    print(f"Resultados guardados en {archivo.relative_to(RAIZ)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
