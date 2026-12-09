"""Prueba la búsqueda de direcciones (HU_05) con direcciones reales de Bogotá a través de la API.

Solo usa lugares públicos (entidades, universidades, museos): la política de Nominatim pide no enviar
datos personales. Las búsquedas pasan por nuestra API, que respeta 1 solicitud por segundo a Nominatim.

    python pruebas/despliegue/probar_direcciones.py                               # contra la API publicada (Render)
    python pruebas/despliegue/probar_direcciones.py --api http://localhost:8000   # contra python iniciar.py

Cada caso queda como:
  correcto      el primer resultado está en la localidad esperada
  sin resultado no hubo resultados y la respuesta trae un mensaje claro (aceptable: no lleva a un punto falso)
  INCORRECTO    hubo resultados en otra localidad (lleva a un punto equivocado), o el código no fue 200
Escribe la tabla en docs/evidencias/direcciones_<fecha>_<hora>.md para el dossier.
"""
import argparse
import json
import sys
import time
import unicodedata
import urllib.error
import urllib.request
from datetime import datetime
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
API = json.loads((RAIZ / "frontend" / "config.json").read_text(encoding="utf-8"))["api_publica"].rstrip("/")

# (texto como lo escribiría una persona, lugar esperado, localidades aceptables; None = no debe haber resultados)
CASOS = [
    ("Cra 8 # 10-65", "Palacio Liévano (Alcaldía Mayor)", {"Candelaria", "Santa Fe"}),
    ("Kr 45 26-85", "Universidad Nacional, Ciudad Universitaria", {"Teusaquillo"}),
    ("Cl 11 No. 4-14", "Biblioteca Luis Ángel Arango", {"Candelaria"}),
    ("Carrera 6 #15-88", "Museo del Oro", {"Santa Fe", "Candelaria"}),
    ("Cra. 1 # 18A-12", "Universidad de los Andes", {"Candelaria", "Santa Fe"}),
    ("Carrera 7 No 40-62", "Pontificia Universidad Javeriana", {"Chapinero", "Teusaquillo"}),
    ("Kra 11 # 82-71", "Centro Comercial Andino", {"Chapinero"}),
    ("Av Cra 15 # 124-30", "Centro Comercial Unicentro", {"Usaquén"}),
    ("AK 60 # 57-60", "Biblioteca Virgilio Barco", {"Teusaquillo"}),
    ("Avenida Boyacá # 80-94", "Centro Comercial Titán Plaza", {"Engativá"}),
    ("Cl 26B # 5-93", "Planetario de Bogotá", {"Santa Fe"}),
    ("Plaza de Bolívar", "Plaza de Bolívar (nombre de lugar)", {"Candelaria"}),
    ("Museo del Oro", "Museo del Oro (nombre de lugar)", {"Santa Fe", "Candelaria"}),
    ("Centro Comercial Andino", "Centro Comercial Andino (nombre de lugar)", {"Chapinero"}),
    ("Calle 999 # 999-99", "No existe: mensaje de no encontrada", None),
    ("Parque Principal de Soacha", "Otro municipio: sin resultados en Bogotá urbana", None),
]


def comparable(texto):
    return " ".join(unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode().casefold().split())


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


def clasificar(codigo, cuerpo, localidades):
    resultados = cuerpo.get("resultados", []) if codigo == 200 else []
    if codigo != 200:
        return "INCORRECTO"
    if not resultados:
        return "sin resultado" if cuerpo.get("mensaje") else "INCORRECTO"
    if localidades is None:
        return "INCORRECTO"
    localidad = resultados[0]["detalle"].split("·")[-1]
    return "correcto" if comparable(localidad) in {comparable(x) for x in localidades} else "INCORRECTO"


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    opciones = argparse.ArgumentParser()
    opciones.add_argument("--api", default=API)
    api = opciones.parse_args().api.rstrip("/")
    print(f"API: {api}\n")
    filas, cuenta = [], {"correcto": 0, "sin resultado": 0, "INCORRECTO": 0}
    for texto, esperado, localidades in CASOS:
        codigo, cuerpo, segundos = buscar(api, texto)
        resultados = cuerpo.get("resultados", []) if codigo == 200 else []
        clase = clasificar(codigo, cuerpo, localidades)
        cuenta[clase] += 1
        print(f"[{clase}] {texto}  ({codigo}, {segundos:.1f} s)")
        print(f"     esperado:   {esperado}" + (f" · {', '.join(sorted(localidades))}" if localidades else ""))
        for r in resultados[:3]:
            print(f"     encontrado: {r['nombre']} · {r['detalle']} · {r['tipo']} · {r['lat']}, {r['lon']}")
        print(f"     mensaje:    {cuerpo.get('mensaje') or cuerpo.get('error') or '-'}")
        primero = resultados[0] if resultados else {}
        filas.append(f"| {texto} | {esperado} | {codigo} | {len(resultados)} | "
                     f"{primero.get('nombre', '-')} ({primero.get('detalle', '-')}, {primero.get('tipo', '-')}) | "
                     f"{cuerpo.get('mensaje') or cuerpo.get('error') or '-'} | {segundos:.1f} | {clase} |")
        time.sleep(1.1)        # no hace falta (la API ya espera su turno), pero reparte la carga
    resumen = (f"{cuenta['correcto']} correctos, {cuenta['sin resultado']} sin resultado con mensaje claro y "
               f"{cuenta['INCORRECTO']} incorrectos, de {len(CASOS)} casos.")
    print(f"\n{resumen}")

    carpeta = RAIZ / "docs" / "evidencias"
    carpeta.mkdir(parents=True, exist_ok=True)
    archivo = carpeta / f"direcciones_{datetime.now():%Y-%m-%d_%H%M}.md"      # una por corrida, no se sobrescriben
    archivo.write_text(
        f"# Prueba de búsqueda de direcciones (HU_05)\n\nFecha: {datetime.now():%Y-%m-%d %H:%M}. API: {api}.\n"
        "Búsqueda: Nominatim. Datos © OpenStreetMap contributors, licencia ODbL.\n"
        "«correcto»: el primer resultado está en la localidad esperada. «sin resultado»: no hubo resultados y se mostró "
        "un mensaje claro. «INCORRECTO»: resultado en otra localidad o error.\n\n"
        "| Texto buscado | Esperado | Código | Resultados | Primer resultado | Mensaje | Segundos | Clasificación |\n"
        "|---|---|---|---|---|---|---|---|\n" + "\n".join(filas) + f"\n\n{resumen}\n", encoding="utf-8")
    print(f"Resultados guardados en {archivo.relative_to(RAIZ)}")
    return 0 if cuenta["INCORRECTO"] == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
