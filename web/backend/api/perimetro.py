"""Perímetro urbano de Bogotá: en qué sector catastral urbano cae un punto (HU_05, HU_09).

Usa los mismos polígonos que la web (frontend/datos/sectores.json) y la misma regla que
frontend/js/dominio/geo.js (IndiceDeSectores y dentroDePoligonos), para que el servidor y el
navegador estén siempre de acuerdo sobre qué está dentro de la ciudad.
"""
import json
import math
import threading

from .configuracion import FRONTEND


def dentro_de_anillo(lon, lat, anillo):
    """Regla par-impar sobre un anillo plano [lon, lat, lon, lat, ...]."""
    dentro = False
    j = len(anillo) - 2
    for i in range(0, len(anillo), 2):
        xi, yi, xj, yj = anillo[i], anillo[i + 1], anillo[j], anillo[j + 1]
        if (yi > lat) != (yj > lat) and lon < (xj - xi) * (lat - yi) / (yj - yi) + xi:
            dentro = not dentro
        j = i
    return dentro


def dentro_de_poligonos(lon, lat, poligonos):
    """¿Está (lon, lat) dentro de alguno de los polígonos? Los huecos quedan fuera."""
    for poligono in poligonos:
        cruces = False
        for anillo in poligono:
            if dentro_de_anillo(lon, lat, anillo):
                cruces = not cruces
        if cruces:
            return True
    return False


class Perimetro:
    """Índice en rejilla de los sectores urbanos para responder rápido «¿en qué sector cae?»."""

    def __init__(self, sectores, localidades=None, paso=0.005):
        self.sectores = sectores
        self.localidades = localidades or {}
        self.paso = paso
        self.rejilla = {}
        for i, sector in enumerate(sectores):
            xs = [p[0][k] for p in sector["p"] for k in range(0, len(p[0]), 2)]
            ys = [p[0][k] for p in sector["p"] for k in range(1, len(p[0]), 2)]
            for cx in range(math.floor(min(xs) / paso), math.floor(max(xs) / paso) + 1):
                for cy in range(math.floor(min(ys) / paso), math.floor(max(ys) / paso) + 1):
                    self.rejilla.setdefault((cx, cy), []).append(i)

    @classmethod
    def desde_archivo(cls, ruta=FRONTEND / "datos" / "sectores.json"):
        datos = json.loads(ruta.read_text(encoding="utf-8"))
        return cls(datos["sectores"], datos.get("localidades"))

    def sector_en(self, lat, lon):
        """Posición del sector que contiene el punto, o -1 si está fuera del perímetro urbano."""
        for i in self.rejilla.get((math.floor(lon / self.paso), math.floor(lat / self.paso)), []):
            if dentro_de_poligonos(lon, lat, self.sectores[i]["p"]):
                return i
        return -1

    def describir(self, posicion):
        """«Galerías · Teusaquillo»: barrio catastral y localidad, para distinguir opciones parecidas."""
        sector = self.sectores[posicion]
        barrio = sector["n"].title()
        localidad = self.localidades.get(sector.get("l"), "").title()
        return f"{barrio} · {localidad}" if localidad else barrio


class PerimetroPerezoso:
    """Carga sectores.json la primera vez que se necesita (no retrasa el arranque del servicio)."""

    def __init__(self, ruta=None):
        self.ruta = ruta
        self.perimetro = None
        self.candado = threading.Lock()

    def _cargar(self):
        with self.candado:
            if self.perimetro is None:
                self.perimetro = Perimetro.desde_archivo(self.ruta) if self.ruta else Perimetro.desde_archivo()
        return self.perimetro

    def sector_en(self, lat, lon):
        return self._cargar().sector_en(lat, lon)

    def describir(self, posicion):
        return self._cargar().describir(posicion)
