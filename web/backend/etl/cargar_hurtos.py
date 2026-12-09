#!/usr/bin/env python3
"""Carga, normaliza y empareja los registros de hurto a personas (enablers HU_02a, HU_02b y HU_02c).

  base DIJIN (.xlsb) o fuente de prueba (.csv)  ->  frontend/datos/hurtos.json + datos/reporte_carga.json

HU_02a  Cada registro pasa a un esquema común: fecha, hora, barrio, cantidad y fuente.
        El sufijo "E-n" del barrio se separa como código de localidad y el nombre se
        normaliza (mayúsculas, sin tildes, sin palabras como SECTOR o ETAPA).
HU_02b  Cada registro se empareja con un sector catastral urbano. Se reporta el porcentaje
        emparejado y los nombres sin cruce con más casos. La carga solo se acepta si alcanza
        la meta de emparejamiento de config.json.
HU_02c  Queda precalculado el total de casos por sector, mes y franja; la aplicación
        calcula R con esos totales sin volver a cargar ni emparejar.

Para agregar otra fuente basta escribir un adaptador de lectura como `leer_csv`.

Uso:
    python backend/etl/cargar_hurtos.py                       # busca la base DIJIN (.xlsb)
    python backend/etl/cargar_hurtos.py ruta/a/la/base.xlsb
    python backend/etl/cargar_hurtos.py pruebas/fuente_prueba.csv
"""
import csv
import re
import sys
from collections import defaultdict
from datetime import date, datetime, timedelta
from pathlib import Path

from comun import DATOS, DATOS_WEB, RAIZ, decir, escribir_json, leer_config, leer_json, preparar_salida, sin_tildes

EPOCA_EXCEL = date(1899, 12, 30)
NOMBRES_DE_FUENTE = {"DIJIN": "DIJIN, Policía Nacional de Colombia (SIEDCO)"}
PALABRAS_VACIAS = {"SECTOR", "SECTORES", "ETAPA", "ETAPAS", "URB", "URBANIZACION", "BARRIO"}
ARTICULOS = {"EL", "LA", "LOS", "LAS"}
ROMANOS = ["I", "II", "III", "IV", "V", "VI", "VII", "VIII", "IX", "X"]
ORDINALES = {"PRIMER": "I", "PRIMERA": "I", "SEGUNDA": "II", "TERCERA": "III", "CUARTA": "IV", "QUINTA": "V"}
# Catastro agrega a algunos nombres el de la localidad o la palabra URBANO ("VERSALLES FONTIBON", "SUBA URBANO").
SUFIJOS_DE_SECTOR = {"URBANO", "BOSA", "FONTIBON", "SUBA", "USME", "USAQUEN", "ENGATIVA", "KENNEDY", "TUNJUELITO"}


# ---------------------------------------------------------------- adaptadores de lectura (HU_02a)

def leer_dijin_xlsb(ruta, hoja="HURTO A PERSONAS"):
    """Adaptador de la base DIJIN. Devuelve (registros en el esquema común, nota de la fuente)."""
    from xlsb import LibroXlsb
    libro = LibroXlsb(ruta)
    if hoja not in libro.hojas:
        raise ValueError(f"El libro no tiene la hoja '{hoja}'. Hojas: {', '.join(libro.hojas)}")
    columnas, registros, nota = None, [], ""
    for fila in libro.filas(hoja):
        textos = [str(v).strip().upper() if isinstance(v, str) else v for v in fila]
        if columnas is None:
            if "BARRIOS" in textos and "FECHA" in textos:
                columnas = {nombre: textos.index(nombre) for nombre in ("BARRIOS", "FECHA", "HORA", "CANTIDAD")}
            continue
        primero = textos[0] if textos else None
        if isinstance(primero, str) and primero.startswith("FUENTE"):
            nota = " ".join(str(fila[0]).split())
        if isinstance(primero, str) and not primero.replace(".", "").isdigit():
            continue      # filas de total, fuente y firmas
        valor = lambda nombre: fila[columnas[nombre]] if columnas[nombre] < len(fila) else None
        fecha, hora, cantidad = valor("FECHA"), valor("HORA"), valor("CANTIDAD")
        registros.append({
            "fecha": EPOCA_EXCEL + timedelta(days=int(fecha)) if isinstance(fecha, float) else None,
            "minutos": int(round((hora % 1) * 1440)) % 1440 if isinstance(hora, float) else None,
            "barrio": valor("BARRIOS") if isinstance(valor("BARRIOS"), str) else None,
            "cantidad": int(cantidad) if isinstance(cantidad, float) else 1,
            "fuente": "DIJIN",
        })
    if columnas is None:
        raise ValueError("No se encontró la fila de encabezados (BARRIOS, FECHA, HORA, CANTIDAD).")
    return registros, nota


def leer_csv(ruta):
    """Adaptador de una fuente de prueba: columnas fecha (AAAA-MM-DD), hora (HH:MM), barrio, cantidad, fuente."""
    registros = []
    with open(ruta, newline="", encoding="utf-8-sig") as archivo:
        for fila in csv.DictReader(archivo):
            try:
                fecha = datetime.strptime(fila.get("fecha", "").strip(), "%Y-%m-%d").date()
            except ValueError:
                fecha = None
            partes = fila.get("hora", "").strip().split(":")
            minutos = int(partes[0]) * 60 + int(partes[1]) if len(partes) >= 2 and partes[0].isdigit() else None
            registros.append({
                "fecha": fecha, "minutos": minutos, "barrio": fila.get("barrio", "").strip() or None,
                "cantidad": int(fila.get("cantidad") or 1), "fuente": fila.get("fuente", "").strip() or "PRUEBA",
            })
    return registros, "Fuente de prueba"


ADAPTADORES = {".xlsb": leer_dijin_xlsb, ".csv": leer_csv}


def buscar_base():
    candidatos = []
    for carpeta in (DATOS / "crudos", RAIZ, RAIZ.parent, RAIZ.parent.parent):
        candidatos.extend(sorted(carpeta.glob("*DELITOS*.xlsb")) + sorted(carpeta.glob("*HURTO*.xlsb")))
    return candidatos[0] if candidatos else None


# ---------------------------------------------------------------- normalización (HU_02a)

def separar_localidad(barrio):
    """'CHAPINERO CENTRAL E-2' -> ('CHAPINERO CENTRAL', '02'). Sin sufijo, la localidad queda vacía."""
    coincidencia = re.search(r"\s+E-\s*(\d{1,2})\b.*$", barrio)
    if not coincidencia:
        return barrio, ""
    return barrio[:coincidencia.start()], coincidencia.group(1).zfill(2)


def normalizar(nombre):
    """Mayúsculas, sin tildes ni puntuación, sin palabras genéricas y con numerales en romanos."""
    texto = sin_tildes(nombre.upper())
    texto = re.sub(r"[^A-Z0-9 ]+", " ", texto)
    fichas = texto.split()
    salida = []
    for i, ficha in enumerate(fichas):
        siguiente = fichas[i + 1] if i + 1 < len(fichas) else ""
        if ficha in PALABRAS_VACIAS:
            continue
        if ficha in ORDINALES and siguiente in ("ETAPA", "SECTOR"):
            ficha = ORDINALES[ficha]
        elif ficha.isdigit() and 1 <= int(ficha) <= 10:
            ficha = ROMANOS[int(ficha) - 1]
        salida.append(ficha)
    return " ".join(salida)


def variantes(clave):
    """Formas más laxas de una clave: sin artículo inicial, sin numeral final, con las palabras
    en otro orden ("FONTIBON CENTRO" = "CENTRO FONTIBON") o escritas juntas ("CASA BLANCA" = "CASABLANCA")."""
    fichas = clave.split()
    formas = []
    sin_articulo = fichas[1:] if len(fichas) > 1 and fichas[0] in ARTICULOS else fichas
    sin_numeral = fichas[:-1] if len(fichas) > 1 and fichas[-1] in ROMANOS else fichas
    ambos = sin_articulo[:-1] if len(sin_articulo) > 1 and sin_articulo[-1] in ROMANOS else sin_articulo
    for forma in (sin_articulo, sin_numeral, ambos):
        texto = " ".join(forma)
        if texto and texto != clave and texto not in formas:
            formas.append(texto)
    if len(sin_articulo) > 1:
        formas.append("#" + " ".join(sorted(sin_articulo)))
        formas.append("~" + "".join(sin_articulo))
    return formas


def variantes_de_sector(clave):
    """Variantes de un nombre de sector: las generales y el nombre sin el sufijo que agrega Catastro."""
    formas = variantes(clave)
    fichas = clave.split()
    if len(fichas) > 1 and fichas[-2:] == ["ZONA", "URBANA"]:
        fichas = fichas[:-2]
    elif len(fichas) > 1 and fichas[-1] in SUFIJOS_DE_SECTOR:
        fichas = fichas[:-2] if len(fichas) > 2 and fichas[-2] == "DE" else fichas[:-1]
    corta = " ".join(fichas)
    if corta and corta != clave:
        formas.extend(f for f in [corta] + variantes(corta) if f not in formas)
    return formas


# ---------------------------------------------------------------- emparejamiento (HU_02b)

class Emparejador:
    """Empareja un barrio (nombre + localidad) con uno o varios sectores catastrales urbanos."""

    def __init__(self, sectores, equivalencias=None):
        self.area = {s["c"]: s["a"] for s in sectores["sectores"]}
        self.estrictos = defaultdict(list)     # clave -> [(código, localidades del sector)]
        self.laxos = defaultdict(list)
        for sector in sectores["sectores"]:
            # Localidad del sector y localidades con las que limita (un barrio de borde puede
            # figurar en la base con la localidad vecina).
            localidades = {sector["l"], *sector.get("v", [])}
            clave = normalizar(sector["n"])
            self.estrictos[clave].append((sector["c"], localidades))
            for forma in variantes_de_sector(clave):
                self.laxos[forma].append((sector["c"], localidades))
            sin_parentesis = normalizar(re.sub(r"\(.*?\)", " ", sector["n"]))
            if sin_parentesis and sin_parentesis != clave:
                self.laxos[sin_parentesis].append((sector["c"], localidades))
        self.rurales = {normalizar(s["n"]) for s in sectores.get("otros", [])}
        self.equivalencias = equivalencias or {}
        self.memoria = {}

    def _repartir(self, codigos):
        """Si varios sectores comparten nombre, los casos se reparten según su área."""
        total = sum(self.area[c] for c in codigos) or 1
        return [(c, self.area[c] / total) for c in codigos]

    def _por_nombre(self, clave, localidad):
        """Reglas automáticas, de la más estricta a la más laxa."""
        candidatos = self.estrictos.get(clave, [])
        if not localidad:
            # Registro que solo nombra una zona: se acepta si el nombre identifica un único sector.
            return ("nombre_unico", self._repartir([candidatos[0][0]])) if len(candidatos) == 1 else ("", [])
        misma = sorted({c for c, locs in candidatos if localidad in locs})
        if misma:
            return ("nombre_y_localidad", self._repartir(misma))
        formas = variantes(clave)
        for forma in formas:               # variante del barrio = nombre exacto de un sector
            misma = sorted({c for c, locs in self.estrictos.get(forma, []) if localidad in locs})
            if misma:
                return ("nombre_aproximado", self._repartir(misma))
        for forma in [clave] + formas:     # variante del barrio = variante de un sector
            misma = sorted({c for c, locs in self.laxos.get(forma, []) if localidad in locs})
            if misma:
                return ("nombre_aproximado", self._repartir(misma))
        return ("", [])

    def emparejar(self, barrio):
        """Devuelve (regla, [(código de sector, fracción)]). Regla vacía si no hay cruce."""
        if barrio in self.memoria:
            return self.memoria[barrio]
        nombre, localidad = separar_localidad(barrio)
        clave = normalizar(nombre)
        resultado = ("", [])
        manual = self.equivalencias.get((clave, localidad)) or self.equivalencias.get((clave, "*"))
        if manual and all(c in self.area for c in manual):
            resultado = ("equivalencia", self._repartir(manual))
        else:
            resultado = self._por_nombre(clave, localidad)
        self.memoria[barrio] = resultado
        return resultado


def leer_equivalencias():
    """datos/equivalencias.csv: barrio;localidad;codigos_sector (varios códigos separados por '|')."""
    ruta = DATOS / "equivalencias.csv"
    tabla = {}
    if not ruta.exists():
        return tabla
    with open(ruta, newline="", encoding="utf-8-sig") as archivo:
        for fila in csv.DictReader((l for l in archivo if not l.startswith("#")), delimiter=";"):
            codigos = [c.strip() for c in (fila.get("codigos_sector") or "").split("|") if c.strip()]
            if fila.get("barrio") and codigos:
                localidad = (fila.get("localidad") or "*").strip()
                tabla[(normalizar(fila["barrio"]), localidad.zfill(2) if localidad.isdigit() else "*")] = codigos
    return tabla


# ---------------------------------------------------------------- franjas y conteo (HU_02c)

def minutos_de(texto):
    horas, minutos = texto.split(":")
    return int(horas) * 60 + int(minutos)


def franja_de(minutos, franjas):
    """Id de la franja que contiene el minuto del día (las franjas pueden cruzar la medianoche)."""
    for franja in franjas:
        desde, hasta = minutos_de(franja["desde"]), minutos_de(franja["hasta"])
        if (desde <= minutos <= hasta) if desde <= hasta else (minutos >= desde or minutos <= hasta):
            return franja["id"]
    return franjas[-1]["id"]


def lista_de_meses(primero, ultimo):
    meses, (anio, mes) = [], primero
    while (anio, mes) <= ultimo:
        meses.append(f"{anio:04d}-{mes:02d}")
        anio, mes = (anio + 1, 1) if mes == 12 else (anio, mes + 1)
    return meses


def procesar(registros, sectores, config, equivalencias=None):
    """Núcleo de la carga: devuelve el contenido de hurtos.json y el reporte de carga."""
    franjas = config["franjas"]
    validos = [r for r in registros if r["fecha"] and r["barrio"] and r["minutos"] is not None]
    excluidos = [r for r in registros if not (r["fecha"] and r["barrio"] and r["minutos"] is not None)]
    if not validos:
        raise ValueError("La fuente no tiene registros con fecha, hora y barrio.")
    primera, ultima = min(r["fecha"] for r in validos), max(r["fecha"] for r in validos)
    meses = lista_de_meses((primera.year, primera.month), (ultima.year, ultima.month))
    posicion = {mes: i for i, mes in enumerate(meses)}

    emparejador = Emparejador(sectores, equivalencias)
    conteos = defaultdict(lambda: {f["id"]: [0.0] * len(meses) for f in franjas})
    totales = {f["id"]: [0] * len(meses) for f in franjas}
    por_regla = defaultdict(int)
    sin_cruce = defaultdict(int)
    medianoche = 0
    for registro in validos:
        mes = posicion[f"{registro['fecha'].year:04d}-{registro['fecha'].month:02d}"]
        franja = franja_de(registro["minutos"], franjas)
        cantidad = registro["cantidad"]
        totales[franja][mes] += cantidad
        medianoche += cantidad if registro["minutos"] == 0 else 0
        regla, destinos = emparejador.emparejar(registro["barrio"])
        if not destinos:
            sin_cruce[" ".join(registro["barrio"].split())] += cantidad
            continue
        por_regla[regla] += cantidad
        for codigo, fraccion in destinos:
            conteos[codigo][franja][mes] += cantidad * fraccion

    casos_validos = sum(r["cantidad"] for r in validos)
    casos_emparejados = sum(por_regla.values())
    porcentaje = casos_emparejados / casos_validos
    limpio = lambda serie: [int(v) if float(v).is_integer() else round(v, 2) for v in serie]
    resumen = {
        "registros_leidos": len(registros),
        "casos_leidos": sum(r["cantidad"] for r in registros),
        "excluidos_sin_fecha_hora_o_barrio": {"registros": len(excluidos), "casos": sum(r["cantidad"] for r in excluidos)},
        "casos_validos": casos_validos,
        "casos_emparejados": casos_emparejados,
        "porcentaje_emparejado": round(100 * porcentaje, 1),
        "casos_sin_emparejar": casos_validos - casos_emparejados,
        "casos_por_regla": dict(sorted(por_regla.items())),
        "barrios_distintos": len(emparejador.memoria),
        "barrios_sin_cruce": len(sin_cruce),
        "sectores_con_casos": len(conteos),
        "casos_a_las_00_00": medianoche,
        "meta_emparejamiento": round(100 * config["meta_emparejamiento"], 1),
        "aceptada": porcentaje >= config["meta_emparejamiento"],
    }
    fuentes = sorted({r["fuente"] for r in validos})
    hurtos = {
        "fuente": " y ".join(NOMBRES_DE_FUENTE.get(f, f"Fuente de prueba ({f})") for f in fuentes),
        "delito": "Hurto a personas",
        "fecha_carga": date.today().isoformat(),
        "primer_mes": meses[0], "ultimo_mes": meses[-1],
        "primera_fecha": primera.isoformat(), "ultima_fecha": ultima.isoformat(),
        "meses": meses,
        "franjas": franjas,
        "resumen": resumen,
        "totales": totales,
        "sectores": {codigo: {f: limpio(serie) for f, serie in por_franja.items()}
                     for codigo, por_franja in sorted(conteos.items())},
    }
    reporte = {
        "resumen": resumen,
        "sin_cruce_con_mas_casos": [{"barrio": b, "casos": c, "zona_sin_localidad": not separar_localidad(b)[1],
                                     "es_sector_rural": normalizar(separar_localidad(b)[0]) in emparejador.rurales}
                                    for b, c in sorted(sin_cruce.items(), key=lambda par: -par[1])[:200]],
    }
    return hurtos, reporte


def main():
    preparar_salida()
    config = leer_config()
    ruta = Path(sys.argv[1]) if len(sys.argv) > 1 else buscar_base()
    if not ruta or not ruta.exists():
        decir("No se encontró la base de hurtos. Indique la ruta: python backend/etl/cargar_hurtos.py ruta/base.xlsb")
        return 1
    if not (DATOS_WEB / "sectores.json").exists():
        decir("Falta frontend/datos/sectores.json. Ejecute primero: python backend/etl/construir_datos.py")
        return 1
    adaptador = ADAPTADORES.get(ruta.suffix.lower())
    if not adaptador:
        decir(f"No hay adaptador de lectura para archivos {ruta.suffix}. Disponibles: {', '.join(ADAPTADORES)}")
        return 1

    decir(f"1/3 Lectura y normalización (HU_02a): {ruta.name}")
    registros, nota = adaptador(ruta)
    decir(f"   {len(registros)} registros leídos")
    decir("2/3 Emparejamiento con sectores catastrales (HU_02b)")
    hurtos, reporte = procesar(registros, leer_json(DATOS_WEB / "sectores.json"), config, leer_equivalencias())
    hurtos["archivo"], hurtos["nota_fuente"] = ruta.name, nota
    resumen = hurtos["resumen"]
    excluidos = resumen["excluidos_sin_fecha_hora_o_barrio"]
    decir(f"   periodo de los datos: {hurtos['primera_fecha']} a {hurtos['ultima_fecha']}")
    decir(f"   excluidos por no tener fecha, hora o barrio: {excluidos['registros']} registros ({excluidos['casos']} casos)")
    decir(f"   casos emparejados: {resumen['casos_emparejados']} de {resumen['casos_validos']} "
          f"({resumen['porcentaje_emparejado']} %); meta {resumen['meta_emparejamiento']} %")
    for regla, casos in resumen["casos_por_regla"].items():
        decir(f"      {regla}: {casos}")
    escribir_json(DATOS / "reporte_carga.json", reporte)
    if not resumen["aceptada"]:
        decir("   La carga NO se acepta: no alcanza la meta de emparejamiento.")
        decir("   Nombres sin cruce con más casos (amplíe datos/equivalencias.csv):")
        for fila in reporte["sin_cruce_con_mas_casos"][:25]:
            decir(f"      {fila['casos']:>7}  {fila['barrio']}")
        return 2
    decir("3/3 Totales por sector, mes y franja (HU_02c)")
    escribir_json(DATOS_WEB / "hurtos.json", hurtos)
    decir(f"   {resumen['sectores_con_casos']} sectores con casos, {len(hurtos['meses'])} meses -> frontend/datos/hurtos.json")
    decir("   reporte completo en datos/reporte_carga.json")
    return 0


if __name__ == "__main__":
    sys.exit(main())
