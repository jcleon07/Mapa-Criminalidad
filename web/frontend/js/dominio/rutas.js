// Red peatonal y cálculo de rutas (HU_04, HU_06, HU_07, HU_08). Funciones puras, sin interfaz.
//
//   costo de un tramo:  costo(e) = ℓ(e) · (1 + α · R(e))
//   riesgo de una ruta: R(P) = Σ ℓ(e) · R(e)
//
// La ruta más corta usa α = 0 y la alternativa de menor exposición usa el α por defecto.

import { KX, KY, cortarLinea, distancia, puntoMasCercano } from './geo.js';
import { riesgoDeTramo } from './riesgo.js';

/** Celdas del índice de la red que tocan la caja de los puntos ampliada `margen` metros. */
export function celdasDelCorredor(indice, puntos, margen) {
  const paso = indice.celda_grados;
  const lats = puntos.map((p) => p.lat);
  const lons = puntos.map((p) => p.lon);
  const f0 = Math.floor((Math.min(...lats) - margen / KY) / paso);
  const f1 = Math.floor((Math.max(...lats) + margen / KY) / paso);
  const c0 = Math.floor((Math.min(...lons) - margen / KX) / paso);
  const c1 = Math.floor((Math.max(...lons) + margen / KX) / paso);
  const claves = [];
  for (let f = f0; f <= f1; f++) {
    for (let c = c0; c <= c1; c++) {
      const clave = f + '_' + c;
      if (indice.celdas[clave]) claves.push(clave);
    }
  }
  return claves;
}

/**
 * Borde exterior de la zona cubierta por las celdas de la red: lista de segmentos [[lat, lon], [lat, lon]].
 * Un lado de celda es borde si pertenece a una sola celda.
 */
export function bordeDeCobertura(indice) {
  const paso = indice.celda_grados;
  const lados = new Map();
  const anotar = (f1, c1, f2, c2) => {
    const clave = `${f1},${c1},${f2},${c2}`;
    lados.set(clave, (lados.get(clave) || 0) + 1);
  };
  for (const clave of Object.keys(indice.celdas)) {
    const [f, c] = clave.split('_').map(Number);
    anotar(f, c, f, c + 1);
    anotar(f + 1, c, f + 1, c + 1);
    anotar(f, c, f + 1, c);
    anotar(f, c + 1, f + 1, c + 1);
  }
  const segmentos = [];
  for (const [clave, veces] of lados) {
    if (veces !== 1) continue;
    const [f1, c1, f2, c2] = clave.split(',').map(Number);
    segmentos.push([[f1 * paso, c1 * paso], [f2 * paso, c2 * paso]]);
  }
  return segmentos;
}

/**
 * Une varias celdas de la red en un grafo. Cada celda trae sus nodos (numeración global
 * consecutiva a partir de `b`) y los tramos que salen de ellos; un tramo cuyo otro extremo
 * está en una celda que no se cargó se ignora.
 */
export function construirGrafo(celdas) {
  const orden = [...celdas].sort((a, b) => a.b - b.b);
  const bases = orden.map((c) => c.b);
  const desplazamientos = [];
  let n = 0;
  for (const celda of orden) {
    desplazamientos.push(n);
    n += celda.y.length;
  }
  const lat = new Float64Array(n);
  const lon = new Float64Array(n);
  orden.forEach((celda, k) => {
    for (let i = 0; i < celda.y.length; i++) {
      lat[desplazamientos[k] + i] = (celda.lat0 + celda.y[i]) / 1e6;
      lon[desplazamientos[k] + i] = (celda.lon0 + celda.x[i]) / 1e6;
    }
  });
  const local = (global) => {
    let a = 0;
    let b = bases.length - 1;
    while (a < b) {
      const medio = (a + b + 1) >> 1;
      if (bases[medio] <= global) a = medio;
      else b = medio - 1;
    }
    const i = global - bases[a];
    return i >= 0 && i < orden[a].y.length ? desplazamientos[a] + i : -1;
  };

  const eu = [];
  const ev = [];
  const largo = [];
  const sector = [];
  const vecino = [];
  const linea = [];
  orden.forEach((celda, k) => {
    for (let j = 0; j < celda.u.length; j++) {
      const u = desplazamientos[k] + celda.u[j];
      const v = local(celda.v[j]);
      if (v < 0) continue;
      const puntos = [lat[u], lon[u]];
      const intermedios = celda.g[j];
      if (intermedios) {
        for (let i = 0; i < intermedios.length; i += 2) {
          puntos.push((celda.lat0 + intermedios[i]) / 1e6, (celda.lon0 + intermedios[i + 1]) / 1e6);
        }
      }
      puntos.push(lat[v], lon[v]);
      eu.push(u);
      ev.push(v);
      largo.push(celda.l[j] / 10);
      sector.push(celda.s[j]);
      vecino.push(celda.t[j]);
      linea.push(puntos);
    }
  });

  // Lista de adyacencia compacta (los tramos se recorren en ambos sentidos).
  const m = eu.length;
  const inicio = new Int32Array(n + 1);
  for (let e = 0; e < m; e++) {
    inicio[eu[e] + 1]++;
    inicio[ev[e] + 1]++;
  }
  for (let i = 0; i < n; i++) inicio[i + 1] += inicio[i];
  const cursor = inicio.slice(0, n);
  const destino = new Int32Array(2 * m);
  const tramo = new Int32Array(2 * m);
  for (let e = 0; e < m; e++) {
    destino[cursor[eu[e]]] = ev[e];
    tramo[cursor[eu[e]]++] = e;
    destino[cursor[ev[e]]] = eu[e];
    tramo[cursor[ev[e]]++] = e;
  }
  return { n, m, lat, lon, eu, ev, largo, sector, vecino, linea, inicio, destino, tramo };
}

/** R(e) y factor de costo (1 + α·R(e)) de cada tramo para los R del periodo y la franja elegidos (HU_02d). */
export function pesosDeTramos(grafo, R, alfa) {
  const riesgo = new Float64Array(grafo.m);
  const factor = new Float64Array(grafo.m);
  for (let e = 0; e < grafo.m; e++) {
    riesgo[e] = riesgoDeTramo(R, grafo.sector[e], grafo.vecino[e]);
    factor[e] = 1 + alfa * riesgo[e];
  }
  return { riesgo, factor };
}

/**
 * Ajusta un punto al tramo peatonal más cercano (HU_04).
 * Devuelve { tramo, recorrido, lat, lon, dist } o null si no hay un tramo a `maximo` metros o menos.
 */
export function ajustarPunto(grafo, lat, lon, maximo) {
  let mejor = null;
  for (let e = 0; e < grafo.m; e++) {
    const u = grafo.eu[e];
    if (distancia(lat, lon, grafo.lat[u], grafo.lon[u]) > maximo + grafo.largo[e]) continue;
    const punto = puntoMasCercano(grafo.linea[e], lat, lon);
    if (punto.dist <= maximo && (!mejor || punto.dist < mejor.dist)) {
      mejor = { tramo: e, recorrido: Math.min(punto.recorrido, grafo.largo[e]), lat: punto.lat, lon: punto.lon, dist: punto.dist };
    }
  }
  return mejor;
}

class Monticulo {
  constructor() {
    this.nodos = [];
    this.costos = [];
  }
  get vacio() {
    return this.nodos.length === 0;
  }
  meter(nodo, costo) {
    const { nodos, costos } = this;
    let i = nodos.length;
    nodos.push(nodo);
    costos.push(costo);
    while (i > 0) {
      const padre = (i - 1) >> 1;
      if (costos[padre] <= costo) break;
      nodos[i] = nodos[padre];
      costos[i] = costos[padre];
      i = padre;
    }
    nodos[i] = nodo;
    costos[i] = costo;
  }
  sacar() {
    const { nodos, costos } = this;
    const nodo = nodos[0];
    const costo = costos[0];
    const ultimoNodo = nodos.pop();
    const ultimoCosto = costos.pop();
    const n = nodos.length;
    if (n > 0) {
      let i = 0;
      for (;;) {
        let hijo = 2 * i + 1;
        if (hijo >= n) break;
        if (hijo + 1 < n && costos[hijo + 1] < costos[hijo]) hijo++;
        if (costos[hijo] >= ultimoCosto) break;
        nodos[i] = nodos[hijo];
        costos[i] = costos[hijo];
        i = hijo;
      }
      nodos[i] = ultimoNodo;
      costos[i] = ultimoCosto;
    }
    return [nodo, costo];
  }
}

/**
 * Ruta de costo mínimo entre dos puntos ajustados a la red (algoritmo de Dijkstra).
 * `origen` y `destino` son resultados de ajustarPunto; `factor[e]` es el costo por metro del tramo
 * y `riesgo[e]` su R. Devuelve { linea, distancia, riesgo, costo, tramos } o null si no hay camino.
 */
export function calcularRuta(grafo, origen, destino, factor, riesgo) {
  const { eu, ev, largo, inicio, tramo } = grafo;
  const eo = origen.tramo;
  const ed = destino.tramo;
  const costoHasta = new Float64Array(grafo.n).fill(Infinity);
  const tramoPrevio = new Int32Array(grafo.n).fill(-1);
  const nodoPrevio = new Int32Array(grafo.n).fill(-1);
  const cola = new Monticulo();
  const sembrar = (nodo, costo) => {
    if (costo < costoHasta[nodo]) {
      costoHasta[nodo] = costo;
      cola.meter(nodo, costo);
    }
  };
  sembrar(eu[eo], origen.recorrido * factor[eo]);
  sembrar(ev[eo], (largo[eo] - origen.recorrido) * factor[eo]);

  const salidaU = destino.recorrido * factor[ed];
  const salidaV = (largo[ed] - destino.recorrido) * factor[ed];
  const directo = eo === ed ? Math.abs(origen.recorrido - destino.recorrido) * factor[eo] : Infinity;
  const mejorFinal = () => Math.min(costoHasta[eu[ed]] + salidaU, costoHasta[ev[ed]] + salidaV, directo);

  while (!cola.vacio) {
    const [nodo, costo] = cola.sacar();
    if (costo > costoHasta[nodo]) continue;
    if (costo >= mejorFinal()) break;
    for (let k = inicio[nodo]; k < inicio[nodo + 1]; k++) {
      const e = tramo[k];
      const otro = grafo.destino[k];
      const nuevo = costo + largo[e] * factor[e];
      if (nuevo < costoHasta[otro]) {
        costoHasta[otro] = nuevo;
        tramoPrevio[otro] = e;
        nodoPrevio[otro] = nodo;
        cola.meter(otro, nuevo);
      }
    }
  }

  const costo = mejorFinal();
  if (!Number.isFinite(costo)) return null;

  // Reconstrucción: lista de trozos { e, desde, hasta } en metros a lo largo de cada tramo.
  const trozos = [];
  if (costo === directo) {
    trozos.push({ e: eo, desde: origen.recorrido, hasta: destino.recorrido });
  } else {
    const porU = costoHasta[eu[ed]] + salidaU <= costoHasta[ev[ed]] + salidaV;
    let nodo = porU ? eu[ed] : ev[ed];
    trozos.push({ e: ed, desde: porU ? 0 : largo[ed], hasta: destino.recorrido });
    while (tramoPrevio[nodo] >= 0) {
      const e = tramoPrevio[nodo];
      const previo = nodoPrevio[nodo];
      trozos.push(eu[e] === previo ? { e, desde: 0, hasta: largo[e] } : { e, desde: largo[e], hasta: 0 });
      nodo = previo;
    }
    trozos.push({ e: eo, desde: origen.recorrido, hasta: nodo === eu[eo] ? 0 : largo[eo] });
    trozos.reverse();
  }

  const linea = [];
  let metros = 0;
  let riesgoTotal = 0;
  for (const trozo of trozos) {
    const tramoLargo = Math.abs(trozo.hasta - trozo.desde);
    metros += tramoLargo;
    riesgoTotal += tramoLargo * riesgo[trozo.e];
    const puntos = cortarLinea(grafo.linea[trozo.e], trozo.desde, trozo.hasta);
    const salto = linea.length ? 2 : 0; // no repetir el punto de unión
    for (let i = salto; i < puntos.length; i++) linea.push(puntos[i]);
  }
  return { linea, distancia: metros, riesgo: riesgoTotal, costo, tramos: trozos };
}

function mismaRuta(a, b) {
  if (a.tramos.length !== b.tramos.length) return false;
  return a.tramos.every((t, i) => t.e === b.tramos[i].e && t.desde === b.tramos[i].desde && t.hasta === b.tramos[i].hasta);
}

/**
 * Compara la ruta más corta con la alternativa (HU_07, HU_08).
 * estado: 'alternativa' (se muestran las dos), 'igual' (la más corta ya es la de menor exposición)
 * o 'excede' (la alternativa supera el tope de distancia extra y no se muestra).
 */
export function compararRutas(corta, alternativa, tope) {
  const distanciaExtra = corta.distancia > 0 ? (alternativa.distancia - corta.distancia) / corta.distancia : 0;
  const sinRiesgo = corta.riesgo === 0;
  const riesgoEvitado = sinRiesgo ? null : (corta.riesgo - alternativa.riesgo) / corta.riesgo;
  let estado = 'alternativa';
  // La alternativa nunca debe tener más riesgo que la más corta (HU_06, RNF_07): si no lo reduce, no es alternativa.
  if (mismaRuta(corta, alternativa) || alternativa.riesgo >= corta.riesgo) estado = 'igual';
  else if (distanciaExtra > tope) estado = 'excede';
  return { estado, distanciaExtra, riesgoEvitado, sinRiesgo };
}

/** Minutos de caminata a la velocidad peatonal del glosario. */
export function minutosDeCaminata(metros, kmh) {
  return metros / ((kmh * 1000) / 60);
}
