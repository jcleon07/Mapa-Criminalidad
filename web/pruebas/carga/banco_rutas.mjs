// Banco de pruebas de RNF_01: tiempo de cálculo de rutas con el mismo código que usa el navegador.
//
//   node pruebas/carga/banco_rutas.mjs                      # 100 pares por tramo de distancia
//   node pruebas/carga/banco_rutas.mjs --pares 20 --semilla 7
//
// Reproduce frontend/js/consulta.js (calcular): corredor de celdas, grafo, ajuste de puntos, ruta más corta
// (α = 0) y ruta de menor exposición (α por defecto), con el reintento en un corredor más ancho.
// Origen y destino al azar (semilla fija, repetible) entre nodos de la red dentro del perímetro urbano.
//
// Mide dos casos por par:
//   frío  las celdas se leen y se interpretan de nuevo (como la primera consulta de una zona en el navegador,
//         sin contar la descarga, que se mide aparte en latencia_render.py)
//   tibio las celdas ya están en memoria (consultas siguientes en la misma zona)
// No mide la descarga por red ni el dibujo del mapa. Escribe el resultado en docs/evidencias/.
import { readFileSync, writeFileSync, mkdirSync } from 'node:fs';
import { cpus, totalmem, platform } from 'node:os';
import { join, dirname } from 'node:path';
import { fileURLToPath } from 'node:url';
import { performance } from 'node:perf_hooks';
import { distancia, IndiceDeSectores } from '../../frontend/js/dominio/geo.js';
import { calcularRiesgo } from '../../frontend/js/dominio/riesgo.js';
import { ajustarPunto, calcularRuta, celdasDelCorredor, compararRutas, construirGrafo, pesosDeTramos } from '../../frontend/js/dominio/rutas.js';

const RAIZ = join(dirname(fileURLToPath(import.meta.url)), '..', '..');
const DATOS = join(RAIZ, 'frontend', 'datos');
const leer = (ruta) => JSON.parse(readFileSync(ruta, 'utf8'));
const argumento = (nombre, defecto) => {
  const i = process.argv.indexOf(`--${nombre}`);
  return i > 0 ? Number(process.argv[i + 1]) : defecto;
};
const PARES = argumento('pares', 100);
const SEMILLA = argumento('semilla', 2026);
const TRAMOS = [[500, 2000], [2000, 5000], [5000, 10000], [10000, 20000]];   // metros en línea recta

// Generador pseudoaleatorio con semilla (mulberry32): la misma semilla da los mismos pares.
function azar(semilla) {
  let a = semilla >>> 0;
  return () => {
    a = (a + 0x6d2b79f5) >>> 0;
    let t = Math.imul(a ^ (a >>> 15), 1 | a);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

const config = Object.fromEntries(Object.entries(leer(join(RAIZ, 'frontend', 'config.json'))).filter(([k]) => !k.startsWith('_')));
const sectores = leer(join(DATOS, 'sectores.json')).sectores;
const hurtos = leer(join(DATOS, 'hurtos.json'));
const indice = leer(join(DATOS, 'red', 'indice.json'));
const perimetro = new IndiceDeSectores(sectores);
// Periodo y franja por defecto de la aplicación: los 12 meses más recientes, franja noche.
const meses = hurtos.meses;
const riesgo = calcularRiesgo(sectores, hurtos, {
  desde: meses[Math.max(0, meses.length - config.meses_por_defecto)], hasta: meses[meses.length - 1],
  franja: 'noche', percentilReferencia: config.percentil_referencia,
});
const alfa = config.alfa[config.alfa_por_defecto];

// Celdas: texto en disco (para el caso frío se vuelve a interpretar) y objetos ya interpretados (tibio).
const texto = new Map(Object.keys(indice.celdas).map((c) => [c, readFileSync(join(DATOS, 'red', `c_${c}.json`), 'utf8')]));
const interpretadas = new Map([...texto].map(([c, t]) => [c, JSON.parse(t)]));
const bytesDe = (claves) => claves.reduce((suma, c) => suma + Buffer.byteLength(texto.get(c)), 0);

// Puntos candidatos: nodos de la red dentro del perímetro urbano (la aplicación rechaza los de afuera).
function nodoAlAzar(r) {
  const claves = [...interpretadas.keys()];
  for (let intento = 0; intento < 1000; intento++) {
    const celda = interpretadas.get(claves[Math.floor(r() * claves.length)]);
    const i = Math.floor(r() * celda.y.length);
    const punto = { lat: (celda.lat0 + celda.y[i]) / 1e6, lon: (celda.lon0 + celda.x[i]) / 1e6 };
    if (perimetro.sectorEn(punto.lat, punto.lon) >= 0) return punto;
  }
  throw new Error('No se encontró un punto dentro del perímetro');
}

function parEnTramo(r, [minimo, maximo]) {
  for (let intento = 0; intento < 5000; intento++) {
    const origen = nodoAlAzar(r);
    const destino = nodoAlAzar(r);
    const d = distancia(origen.lat, origen.lon, destino.lat, destino.lon);
    if (d >= minimo && d < maximo) return { origen, destino, directo: d };
  }
  return null;
}

/** Lo mismo que calcular() en consulta.js. `obtener(claves)` devuelve las celdas. */
function calcular(origen, destino, directo, obtener) {
  const inicio = performance.now();
  const margen = Math.max(config.margen_corredor.minimo_m, config.margen_corredor.fraccion * directo);
  let corta = null;
  let alternativa = null;
  let celdas = 0;
  for (const ancho of [margen, margen * 3 + 1000]) {
    const claves = celdasDelCorredor(indice, [origen, destino], ancho);
    celdas = claves.length;
    const grafo = construirGrafo(obtener(claves));
    const o = ajustarPunto(grafo, origen.lat, origen.lon, config.distancia_ajuste_m);
    const d = ajustarPunto(grafo, destino.lat, destino.lon, config.distancia_ajuste_m);
    if (!o || !d) continue;
    const base = pesosDeTramos(grafo, riesgo.R, 0);
    corta = calcularRuta(grafo, o, d, base.factor, base.riesgo);
    if (corta) {
      const pesos = pesosDeTramos(grafo, riesgo.R, alfa);
      alternativa = calcularRuta(grafo, o, d, pesos.factor, pesos.riesgo);
      break;
    }
  }
  const ms = performance.now() - inicio;
  const estado = corta && alternativa ? compararRutas(corta, alternativa, config.tope_distancia).estado : 'sin_camino';
  return { ms, celdas, estado, distancia: corta ? corta.distancia : null };
}

const p = (valores, q) => {
  const v = [...valores].sort((a, b) => a - b);
  if (!v.length) return null;
  const pos = (v.length - 1) * q;
  return v[Math.floor(pos)] + (v[Math.ceil(pos)] - v[Math.floor(pos)]) * (pos - Math.floor(pos));
};
const resumen = (filas, campo) => {
  const v = filas.map((f) => f[campo]);
  return { n: v.length, p50: p(v, 0.5), p95: p(v, 0.95), max: Math.max(...v), hasta5s: v.filter((x) => x <= 5000).length / v.length };
};

const r = azar(SEMILLA);
const filas = [];
console.log(`Equipo: ${cpus()[0].model} · ${cpus().length} núcleos · ${(totalmem() / 2 ** 30).toFixed(1)} GB · Node ${process.version}`);
console.log(`${PARES} pares por tramo, semilla ${SEMILLA}\n`);
for (const tramo of TRAMOS) {
  for (let k = 0; k < PARES; k++) {
    const par = parEnTramo(r, tramo);
    if (!par) break;
    const frio = calcular(par.origen, par.destino, par.directo, (claves) => claves.map((c) => JSON.parse(texto.get(c))));
    const tibio = calcular(par.origen, par.destino, par.directo, (claves) => claves.map((c) => interpretadas.get(c)));
    const claves = celdasDelCorredor(indice, [par.origen, par.destino],
      Math.max(config.margen_corredor.minimo_m, config.margen_corredor.fraccion * par.directo));
    filas.push({ tramo: `${tramo[0] / 1000}-${tramo[1] / 1000} km`, directo_m: Math.round(par.directo),
      ms_frio: Math.round(frio.ms), ms_tibio: Math.round(tibio.ms), celdas: frio.celdas, kb_celdas: Math.round(bytesDe(claves) / 1024),
      estado: frio.estado, claves });   // claves: celdas del primer corredor (las usa latencia_render.py)
  }
  const del = filas.filter((f) => f.tramo === `${tramo[0] / 1000}-${tramo[1] / 1000} km`);
  const fr = resumen(del, 'ms_frio');
  console.log(`${del[0]?.tramo ?? tramo}: frío p50 ${Math.round(fr.p50)} ms, p95 ${Math.round(fr.p95)} ms, máx ${fr.max} ms · `
    + `tibio p95 ${Math.round(resumen(del, 'ms_tibio').p95)} ms · celdas p95 ${Math.round(p(del.map((f) => f.celdas), 0.95))}`);
}

const total = { frio: resumen(filas, 'ms_frio'), tibio: resumen(filas, 'ms_tibio') };
const sinCamino = filas.filter((f) => f.estado === 'sin_camino').length;
console.log(`\nTotal (${filas.length} pares): frío p50 ${Math.round(total.frio.p50)} ms, p95 ${Math.round(total.frio.p95)} ms, `
  + `${(total.frio.hasta5s * 100).toFixed(1)} % en 5 s o menos · tibio p95 ${Math.round(total.tibio.p95)} ms · sin camino: ${sinCamino}`);

const carpeta = join(RAIZ, 'docs', 'evidencias');
mkdirSync(carpeta, { recursive: true });
const fecha = new Date().toISOString().slice(0, 16).replace('T', '_').replace(':', '');
writeFileSync(join(carpeta, `banco_rutas_${fecha}.json`), JSON.stringify({
  fecha: new Date().toISOString(), equipo: { cpu: cpus()[0].model, nucleos: cpus().length, memoria_gb: +(totalmem() / 2 ** 30).toFixed(1),
    sistema: platform(), node: process.version },
  parametros: { pares_por_tramo: PARES, semilla: SEMILLA, tramos_m: TRAMOS, periodo: 'últimos 12 meses', franja: 'noche', alfa },
  resumen: total, por_tramo: Object.fromEntries(TRAMOS.map(([a, b]) => {
    const del = filas.filter((f) => f.tramo === `${a / 1000}-${b / 1000} km`);
    return [`${a / 1000}-${b / 1000} km`, { frio: resumen(del, 'ms_frio'), tibio: resumen(del, 'ms_tibio'),
      celdas_p95: p(del.map((f) => f.celdas), 0.95), kb_celdas_p95: p(del.map((f) => f.kb_celdas), 0.95) }];
  })), sin_camino: sinCamino, pares: filas,
}, null, 1));
console.log(`Resultado guardado en docs/evidencias/banco_rutas_${fecha}.json`);
