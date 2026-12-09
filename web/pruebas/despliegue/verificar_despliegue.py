"""Verifica el despliegue en Render: API, web, CORS, IP del cliente detrás del proxy y límite por minuto.

Se ejecuta desde tu computador (solo biblioteca estándar), desde la carpeta web/:

    python pruebas/despliegue/verificar_despliegue.py            # revisiones básicas (incluye los datos del mapa)
    python pruebas/despliegue/verificar_despliegue.py --limite   # además prueba el límite de 60/min
                                                                 # (deja tu IP bloqueada 1 minuto)

Las revisiones de IP necesitan DIAGNOSTICO_IP=1 en la API; sin él se omiten. No muestra ninguna IP.
La revisión de la base guarda una consulta de prueba con resultado "prueba_despliegue".
Para comprobar la seguridad por filas desde afuera, define antes en la terminal (PowerShell):
    $env:SUPABASE_URL="https://<proyecto>.supabase.co"
    $env:SUPABASE_CLAVE_PUBLICABLE="sb_publishable_..."      (la clave publicable, nunca la secreta)
"""
import argparse
import json
import os
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
CONFIG = json.loads((RAIZ / "frontend" / "config.json").read_text(encoding="utf-8"))
API = CONFIG["api_publica"].rstrip("/")
WEB = "https://ruta-segura-bogota.onrender.com"
IP_FALSA = "203.0.113.77"          # rango reservado para documentación: nunca es una IP real
resultados = []


def pedir(url, metodo="GET", encabezados=None, espera=100):
    peticion = urllib.request.Request(url, method=metodo, headers={"User-Agent": "verificar-despliegue", **(encabezados or {})})
    inicio = time.perf_counter()
    try:
        with urllib.request.urlopen(peticion, timeout=espera) as r:
            cuerpo = r.read().decode("utf-8", errors="replace")
            return r.status, r.headers, cuerpo, time.perf_counter() - inicio
    except urllib.error.HTTPError as e:
        return e.code, e.headers, e.read().decode("utf-8", errors="replace"), time.perf_counter() - inicio


def revisar(nombre, condicion, detalle=""):
    resultados.append(condicion)
    print(f"  [{'OK' if condicion else 'FALLA'}] {nombre}" + (f"  ({detalle})" if detalle else ""))


def main():
    global API
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    opciones = argparse.ArgumentParser()
    opciones.add_argument("--web", default=WEB)
    opciones.add_argument("--api", default=API, help="por defecto, api_publica de frontend/config.json")
    opciones.add_argument("--limite", action="store_true", help="prueba el límite de solicitudes por minuto")
    args = opciones.parse_args()
    web = args.web.rstrip("/")
    API = args.api.rstrip("/")
    contadas = 0      # solicitudes a /api que cuentan para el límite

    print(f"API: {API}\nWeb: {web}\n\n1. API")
    codigo, enc, cuerpo, t = pedir(f"{API}/api/salud", encabezados={"Origin": web})
    contadas += 1
    revisar("GET /api/salud responde 200", codigo == 200, f"{t:.1f} s; si tardó ~1 min, la API estaba dormida")
    revisar("CORS permite la web", enc.get("Access-Control-Allow-Origin") == web, enc.get("Access-Control-Allow-Origin") or "sin encabezado")
    codigo, enc, _, _ = pedir(f"{API}/api/consultas", "OPTIONS", {"Origin": web, "Access-Control-Request-Method": "POST"})
    revisar("verificación previa de CORS (OPTIONS) responde 204", codigo == 204, str(codigo))
    codigo, _, _, _ = pedir(f"{API}/api/salud", encabezados={"Origin": "https://sitio-ajeno.example"})
    revisar("otro origen recibe 403", codigo == 403, str(codigo))
    codigo, _, _, _ = pedir(f"{API}/index.html")
    revisar("la API no sirve archivos de la web (404)", codigo == 404, str(codigo))

    print("\n2. IP del cliente detrás del proxy de Render")
    codigo, _, cuerpo, _ = pedir(f"{API}/api/diagnostico-ip")
    contadas += 1
    if codigo == 404:
        print("     (omitido: DIAGNOSTICO_IP no está activo en la API)")
    elif codigo != 200:
        revisar("diagnóstico disponible (DIAGNOSTICO_IP=1)", False, f"respondió {codigo}")
    else:
        normal = json.loads(cuerpo)
        print(f"     sin falsificar: {json.dumps(normal, ensure_ascii=False)}")
        revisar("la IP elegida es la que ve Cloudflare", normal["coincide_con_cf_connecting_ip"] is True)
        codigo, _, cuerpo, _ = pedir(f"{API}/api/diagnostico-ip", encabezados={"X-Forwarded-For": IP_FALSA})
        contadas += 1
        falso = json.loads(cuerpo)
        print(f"     falsificado:    {json.dumps(falso, ensure_ascii=False)}")
        revisar("el encabezado falso se agrega a la lista", falso["entradas_x_forwarded_for"] == normal["entradas_x_forwarded_for"] + 1)
        revisar("con encabezado falso se sigue eligiendo la IP real", falso["coincide_con_cf_connecting_ip"] is True)

    print("\n3. Web (sitio estático)")
    codigo, enc, cuerpo, t = pedir(f"{web}/")
    revisar("la página responde 200", codigo == 200 and "Ruta Segura" in cuerpo, f"{t:.1f} s")
    revisar("la página no bloquea el Referer (mapa de OpenStreetMap)", enc.get("Referrer-Policy") not in ("no-referrer", "same-origin"),
            enc.get("Referrer-Policy") or "sin Referrer-Policy")
    codigo, _, cuerpo, _ = pedir(f"{web}/config.json")
    publicada = json.loads(cuerpo).get("api_publica", "").rstrip("/") if codigo == 200 else None
    revisar("config.json publicado apunta a esta API", publicada == API, publicada or str(codigo))
    for ruta in ("/backend/api/servidor.py", "/web/backend/api/servidor.py", "/pruebas/backend/prueba_servidor.py"):
        codigo, _, cuerpo, _ = pedir(f"{web}{ruta}")
        revisar(f"no se publica {ruta}", codigo == 404 or "def " not in cuerpo, str(codigo))

    print("\n4. Base de datos (Supabase)")
    codigo, _, cuerpo, _ = pedir(f"{API}/api/salud")
    contadas += 1
    almacen = json.loads(cuerpo).get("almacen") if codigo == 200 else None
    revisar("la API guarda en Supabase", almacen == "supabase", f"almacen = {almacen}")
    datos = json.dumps({"resultado": "prueba_despliegue"}).encode("utf-8")
    peticion = urllib.request.Request(f"{API}/api/consultas", data=datos, method="POST",
                                      headers={"Content-Type": "application/json", "Origin": web, "User-Agent": "verificar-despliegue"})
    try:
        with urllib.request.urlopen(peticion, timeout=30) as r:
            codigo = r.status
    except urllib.error.HTTPError as e:
        codigo = e.code
    contadas += 1
    revisar("una consulta de prueba se guarda (201)", codigo == 201, str(codigo))
    url_base, publicable = os.environ.get("SUPABASE_URL", "").rstrip("/"), os.environ.get("SUPABASE_CLAVE_PUBLICABLE", "")
    if url_base and publicable:
        clave = {"apikey": publicable}
        codigo, _, cuerpo, _ = pedir(f"{url_base}/rest/v1/consulta?select=id&limit=1", encabezados=clave)
        revisar("la clave publicable no puede leer la tabla", codigo in (401, 403) or cuerpo.strip() == "[]", f"{codigo} {cuerpo[:60]}")
        peticion = urllib.request.Request(f"{url_base}/rest/v1/consulta", data=datos, method="POST",
                                          headers={**clave, "Content-Type": "application/json", "User-Agent": "verificar-despliegue"})
        try:
            with urllib.request.urlopen(peticion, timeout=30) as r:
                codigo = r.status
        except urllib.error.HTTPError as e:
            codigo = e.code
        revisar("la clave publicable no puede escribir en la tabla", codigo in (401, 403), str(codigo))
        for tabla in ("barrio", "nodo_vial", "segmento_vial", "estadistica_hurto_barrio", "fuente_corte"):
            codigo, _, cuerpo, _ = pedir(f"{url_base}/rest/v1/{tabla}?limit=1", encabezados=clave)
            revisar(f"la clave publicable no puede leer {tabla}", codigo in (401, 403) or cuerpo.strip() == "[]", f"{codigo}")
        codigo, _, cuerpo, _ = pedir(f"{url_base}/rest/v1/rpc/red_indice", "POST", {**clave, "Content-Type": "application/json"})
        revisar("la clave publicable no puede ejecutar las funciones de datos", codigo in (401, 403, 404), str(codigo))
    else:
        print("     (seguridad por filas no revisada: faltan SUPABASE_URL y SUPABASE_CLAVE_PUBLICABLE)")

    print("\n4b. Datos del mapa desde la base (tablas barrio, nodo_vial, segmento_vial, estadistica_hurto_barrio)")
    codigo, _, cuerpo, _ = pedir(f"{API}/api/salud")
    contadas += 1
    origen = json.loads(cuerpo).get("datos") if codigo == 200 else None
    revisar("la API lee los datos del mapa de Supabase", origen == "supabase", f"datos = {origen}")
    for ruta, archivo in (("/api/datos/sectores", "sectores.json"), ("/api/datos/hurtos", "hurtos.json"),
                          ("/api/red/indice", "red/indice.json")):
        codigo, enc, cuerpo, segundos = pedir(f"{API}{ruta}", encabezados={"Origin": web})
        contadas += 1
        local = json.loads((RAIZ / "frontend" / "datos" / archivo).read_text(encoding="utf-8"))
        igual = codigo == 200 and json.loads(cuerpo) == local
        revisar(f"{ruta} igual a frontend/datos/{archivo} y desde Supabase", igual and enc.get("X-Origen-Datos") == "supabase",
                f"{codigo}, origen {enc.get('X-Origen-Datos')}, {segundos:.1f} s")
    indice = json.loads((RAIZ / "frontend" / "datos" / "red" / "indice.json").read_text(encoding="utf-8"))
    claves = sorted(indice["celdas"])[:3]
    peticion = urllib.request.Request(f"{API}/api/red/celdas", data=json.dumps({"claves": claves}).encode("utf-8"), method="POST",
                                      headers={"Content-Type": "application/json", "Origin": web, "User-Agent": "verificar-despliegue"})
    try:
        with urllib.request.urlopen(peticion, timeout=60) as r:
            celdas = json.loads(r.read().decode("utf-8"))
            codigo = r.status
    except urllib.error.HTTPError as e:
        celdas, codigo = {}, e.code
    contadas += 1
    iguales = all(celdas.get(c) == json.loads((RAIZ / "frontend" / "datos" / "red" / f"c_{c}.json").read_text(encoding="utf-8"))
                  for c in claves)
    revisar("POST /api/red/celdas devuelve las mismas celdas que los archivos", codigo == 200 and iguales, str(codigo))

    if args.limite:
        print("\n5. Límite de 60 solicitudes por minuto, cambiando el encabezado falso en cada una")
        primera_429 = None
        for i in range(70):
            codigo, enc, _, _ = pedir(f"{API}/api/salud", encabezados={"X-Forwarded-For": f"198.51.100.{i}"})
            contadas += 1
            if codigo == 429:
                primera_429 = contadas
                break
        revisar("aparece 429 en la solicitud 61 aunque cambie el encabezado", primera_429 == 61,
                f"primer 429 en la solicitud {primera_429}" if primera_429 else "nunca apareció 429")
        print("     Tu IP queda bloqueada en la API durante 1 minuto.")

    print(f"\n{sum(resultados)} de {len(resultados)} revisiones correctas.")
    return 0 if all(resultados) else 1


if __name__ == "__main__":
    sys.exit(main())
