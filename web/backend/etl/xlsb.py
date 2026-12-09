"""Lector mínimo de libros Excel binarios (.xlsb) con la biblioteca estándar.

La base de la DIJIN se entrega como .xlsb. Este módulo evita depender de
paquetes externos (pyxlsb): lee el ZIP, las cadenas compartidas y las celdas de
cada hoja en formato BIFF12.

Uso:
    libro = LibroXlsb(ruta)
    libro.hojas                     -> ["Hoja1", ...]
    for fila in libro.filas("Hoja1"):   # lista de valores por fila
        ...
"""
import struct
import zipfile
import xml.etree.ElementTree as ET

# Identificadores de registro BIFF12 (bytes crudos en little endian).
_FILA = 0x0000
_VACIA = 0x0001
_RK = 0x0002
_ERROR = 0x0003
_BOOL = 0x0004
_REAL = 0x0005
_CADENA = 0x0006
_CADENA_SST = 0x0007
_F_CADENA = 0x0008
_F_REAL = 0x0009
_F_BOOL = 0x000A
_F_ERROR = 0x000B
_SST_ITEM = 0x0013
_HOJA = 0x019C


def _registros(datos):
    """Itera (id, carga) sobre un flujo BIFF12 ya cargado en memoria."""
    pos = 0
    n = len(datos)
    while pos < n:
        # id: 1 o 2 bytes; el bit alto del primero indica que hay un segundo.
        rid = datos[pos]
        pos += 1
        if rid & 0x80:
            rid |= datos[pos] << 8
            pos += 1
        # longitud: entero de 7 bits por byte, hasta 4 bytes.
        largo = 0
        for i in range(4):
            b = datos[pos]
            pos += 1
            largo |= (b & 0x7F) << (7 * i)
            if not b & 0x80:
                break
        yield rid, datos[pos:pos + largo]
        pos += largo


def _cadena(carga, pos):
    """Lee una cadena (uint32 de longitud + UTF-16LE). Devuelve (texto, nueva_pos)."""
    (largo,) = struct.unpack_from("<I", carga, pos)
    pos += 4
    if largo == 0xFFFFFFFF:
        return None, pos
    fin = pos + 2 * largo
    return carga[pos:fin].decode("utf-16-le", errors="replace"), fin


def _rk(valor):
    """Decodifica un número RK (entero o real comprimido en 4 bytes)."""
    if valor & 0x02:
        num = valor >> 2
        if num & 0x20000000:  # signo de un entero de 30 bits
            num -= 0x40000000
        num = float(num)
    else:
        num = struct.unpack("<d", struct.pack("<Q", (valor & 0xFFFFFFFC) << 32))[0]
    if valor & 0x01:
        num /= 100.0
    return num


class LibroXlsb:
    def __init__(self, ruta):
        self._zip = zipfile.ZipFile(ruta)
        self._cadenas = None
        self._rutas = self._leer_indice()

    @property
    def hojas(self):
        return list(self._rutas)

    def _leer_indice(self):
        rels = ET.fromstring(self._zip.read("xl/_rels/workbook.bin.rels"))
        destino = {r.get("Id"): r.get("Target") for r in rels}
        rutas = {}
        for rid, carga in _registros(self._zip.read("xl/workbook.bin")):
            if rid != _HOJA:
                continue
            rel, pos = _cadena(carga, 8)
            nombre, _ = _cadena(carga, pos)
            rutas[nombre] = "xl/" + destino[rel].lstrip("/")
        return rutas

    def _leer_cadenas(self):
        cadenas = []
        try:
            datos = self._zip.read("xl/sharedStrings.bin")
        except KeyError:
            return cadenas
        for rid, carga in _registros(datos):
            if rid == _SST_ITEM:
                texto, _ = _cadena(carga, 1)
                cadenas.append(texto or "")
        return cadenas

    def filas(self, hoja):
        """Genera las filas de la hoja como listas (None en celdas vacías)."""
        if self._cadenas is None:
            self._cadenas = self._leer_cadenas()
        cadenas = self._cadenas
        fila = None
        for rid, carga in _registros(self._zip.read(self._rutas[hoja])):
            if rid == _FILA:
                if fila is not None:
                    yield fila
                fila = []
                continue
            if fila is None or rid > _F_ERROR or rid == _VACIA:
                continue
            (col,) = struct.unpack_from("<I", carga, 0)
            if rid == _CADENA_SST:
                valor = cadenas[struct.unpack_from("<I", carga, 8)[0]]
            elif rid == _RK:
                valor = _rk(struct.unpack_from("<I", carga, 8)[0])
            elif rid in (_REAL, _F_REAL):
                valor = struct.unpack_from("<d", carga, 8)[0]
            elif rid in (_CADENA, _F_CADENA):
                valor, _ = _cadena(carga, 8)
            elif rid in (_BOOL, _F_BOOL):
                valor = bool(carga[8])
            else:
                valor = None
            if col >= len(fila):
                fila.extend([None] * (col + 1 - len(fila)))
            fila[col] = valor
        if fila is not None:
            yield fila
