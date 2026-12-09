// Geometría plana para la escala de una ciudad. Mismas constantes que scripts/comun.py.

const LAT_REF = 4.65;
export const KX = 111320 * Math.cos((LAT_REF * Math.PI) / 180); // metros por grado de longitud
export const KY = 110574; // metros por grado de latitud

export function distancia(lat1, lon1, lat2, lon2) {
  return Math.hypot((lon2 - lon1) * KX, (lat2 - lat1) * KY);
}

/** Largo en metros de una polilínea plana [lat, lon, lat, lon, ...]. */
export function largoDeLinea(linea) {
  let total = 0;
  for (let i = 2; i < linea.length; i += 2) {
    total += distancia(linea[i - 2], linea[i - 1], linea[i], linea[i + 1]);
  }
  return total;
}

/**
 * Punto de la polilínea más cercano a (lat, lon).
 * Devuelve { dist, recorrido, lat, lon }: distancia al punto y metros desde el inicio de la línea.
 */
export function puntoMasCercano(linea, lat, lon) {
  let mejor = { dist: Infinity, recorrido: 0, lat: linea[0], lon: linea[1] };
  let acumulado = 0;
  const px = lon * KX;
  const py = lat * KY;
  for (let i = 2; i < linea.length; i += 2) {
    const x1 = linea[i - 1] * KX;
    const y1 = linea[i - 2] * KY;
    const dx = linea[i + 1] * KX - x1;
    const dy = linea[i] * KY - y1;
    const largo2 = dx * dx + dy * dy;
    const t = largo2 === 0 ? 0 : Math.max(0, Math.min(1, ((px - x1) * dx + (py - y1) * dy) / largo2));
    const dist = Math.hypot(px - (x1 + t * dx), py - (y1 + t * dy));
    const largo = Math.sqrt(largo2);
    if (dist < mejor.dist) {
      mejor = {
        dist,
        recorrido: acumulado + t * largo,
        lat: linea[i - 2] + t * (linea[i] - linea[i - 2]),
        lon: linea[i - 1] + t * (linea[i + 1] - linea[i - 1]),
      };
    }
    acumulado += largo;
  }
  return mejor;
}

/** Trozo de la polilínea entre los metros `desde` y `hasta` (si desde > hasta, sale invertido). */
export function cortarLinea(linea, desde, hasta) {
  if (desde > hasta) {
    const invertido = cortarLinea(linea, hasta, desde);
    const salida = [];
    for (let i = invertido.length - 2; i >= 0; i -= 2) salida.push(invertido[i], invertido[i + 1]);
    return salida;
  }
  const salida = [];
  let acumulado = 0;
  const interpolar = (i, metros, largo) => {
    const t = largo === 0 ? 0 : (metros - acumulado) / largo;
    return [linea[i - 2] + t * (linea[i] - linea[i - 2]), linea[i - 1] + t * (linea[i + 1] - linea[i - 1])];
  };
  for (let i = 2; i < linea.length; i += 2) {
    const largo = distancia(linea[i - 2], linea[i - 1], linea[i], linea[i + 1]);
    const fin = acumulado + largo;
    if (salida.length === 0 && desde <= fin) salida.push(...interpolar(i, desde, largo));
    if (salida.length > 0) {
      if (hasta <= fin) {
        salida.push(...interpolar(i, hasta, largo));
        return salida;
      }
      salida.push(linea[i], linea[i + 1]);
    }
    acumulado = fin;
  }
  if (salida.length === 0) salida.push(linea[linea.length - 2], linea[linea.length - 1]);
  return salida;
}

/** ¿Está (lon, lat) dentro del anillo plano [lon, lat, lon, lat, ...]? */
export function dentroDeAnillo(lon, lat, anillo) {
  let dentro = false;
  for (let i = 0, j = anillo.length - 2; i < anillo.length; j = i, i += 2) {
    const xi = anillo[i];
    const yi = anillo[i + 1];
    const xj = anillo[j];
    const yj = anillo[j + 1];
    if (yi > lat !== yj > lat && lon < ((xj - xi) * (lat - yi)) / (yj - yi) + xi) dentro = !dentro;
  }
  return dentro;
}

/** ¿Está (lon, lat) dentro de alguno de los polígonos? (regla par-impar: los huecos quedan fuera) */
export function dentroDePoligonos(lon, lat, poligonos) {
  for (const poligono of poligonos) {
    let cruces = false;
    for (const anillo of poligono) if (dentroDeAnillo(lon, lat, anillo)) cruces = !cruces;
    if (cruces) return true;
  }
  return false;
}

/** Índice en rejilla para saber en qué sector cae un punto. */
export class IndiceDeSectores {
  constructor(sectores, paso = 0.005) {
    this.sectores = sectores;
    this.paso = paso;
    this.rejilla = new Map();
    sectores.forEach((sector, i) => {
      let oeste = Infinity;
      let sur = Infinity;
      let este = -Infinity;
      let norte = -Infinity;
      for (const poligono of sector.p) {
        const exterior = poligono[0];
        for (let k = 0; k < exterior.length; k += 2) {
          oeste = Math.min(oeste, exterior[k]);
          este = Math.max(este, exterior[k]);
          sur = Math.min(sur, exterior[k + 1]);
          norte = Math.max(norte, exterior[k + 1]);
        }
      }
      for (let cx = Math.floor(oeste / paso); cx <= Math.floor(este / paso); cx++) {
        for (let cy = Math.floor(sur / paso); cy <= Math.floor(norte / paso); cy++) {
          const clave = cx + ',' + cy;
          if (!this.rejilla.has(clave)) this.rejilla.set(clave, []);
          this.rejilla.get(clave).push(i);
        }
      }
    });
  }

  /** Posición del sector que contiene el punto, o -1 si está fuera del perímetro urbano. */
  sectorEn(lat, lon) {
    const candidatos = this.rejilla.get(Math.floor(lon / this.paso) + ',' + Math.floor(lat / this.paso));
    if (!candidatos) return -1;
    for (const i of candidatos) if (dentroDePoligonos(lon, lat, this.sectores[i].p)) return i;
    return -1;
  }
}
