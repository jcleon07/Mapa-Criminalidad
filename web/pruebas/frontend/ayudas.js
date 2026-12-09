// Utilidades para armar redes pequeñas en las pruebas.
import { distancia } from '../../frontend/js/dominio/geo.js';

/**
 * Crea una celda de red como las de datos/red a partir de nodos [lat, lon] y
 * tramos { u, v, sector, vecino }. El largo de cada tramo se mide sobre sus puntos.
 */
export function celdaDePrueba(nodos, tramos, base = 0) {
  const lat0 = 4600000;
  const lon0 = -74100000;
  const celda = {
    b: base, lat0, lon0,
    y: nodos.map((n) => Math.round(n[0] * 1e6) - lat0),
    x: nodos.map((n) => Math.round(n[1] * 1e6) - lon0),
    u: [], v: [], l: [], s: [], t: [], g: [],
  };
  for (const tramo of tramos) {
    const a = nodos[tramo.u];
    const b = nodos[tramo.v];
    celda.u.push(tramo.u);
    celda.v.push(base + tramo.v);
    celda.l.push(Math.round(distancia(a[0], a[1], b[0], b[1]) * 10));
    celda.s.push(tramo.sector ?? -1);
    celda.t.push(tramo.vecino ?? -1);
    celda.g.push(0);
  }
  return celda;
}

/** Desplaza un punto `norte` y `este` metros. */
export function mover([lat, lon], norte, este) {
  return [lat + norte / 110574, lon + este / (111320 * Math.cos((4.65 * Math.PI) / 180))];
}
