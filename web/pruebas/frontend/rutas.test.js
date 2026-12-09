// HU_06, HU_07, HU_08 y RNF_07: rutas, comparación y garantía de que la alternativa no tiene más riesgo.
import test from 'node:test';
import assert from 'node:assert/strict';
import { ajustarPunto, bordeDeCobertura, calcularRuta, celdasDelCorredor, compararRutas, construirGrafo, minutosDeCaminata, pesosDeTramos } from '../../frontend/js/dominio/rutas.js';
import { celdaDePrueba, mover } from './ayudas.js';

const A = [4.63, -74.08];
const cerca = (a, b, tol = 0.2) => assert.ok(Math.abs(a - b) <= tol, `${a} ≠ ${b}`);

// A --100 m (sector 0)-- B, con un desvío A - C - B por el sector 1.
function redConDesvio(metrosDesvio) {
  const B = mover(A, 0, 100);
  const alto = Math.sqrt((metrosDesvio / 2) ** 2 - 50 ** 2);
  const C = mover(A, alto, 50);
  return construirGrafo([celdaDePrueba([A, B, C], [
    { u: 0, v: 1, sector: 0 },
    { u: 0, v: 2, sector: 1 },
    { u: 2, v: 1, sector: 1 },
  ])]);
}

function rutas(grafo, R, alfa, origen, destino) {
  const o = ajustarPunto(grafo, origen[0], origen[1], 100);
  const d = ajustarPunto(grafo, destino[0], destino[1], 100);
  const base = pesosDeTramos(grafo, R, 0);
  const pesos = pesosDeTramos(grafo, R, alfa);
  return {
    corta: calcularRuta(grafo, o, d, base.factor, base.riesgo),
    alternativa: calcularRuta(grafo, o, d, pesos.factor, pesos.riesgo),
  };
}

test('la alternativa minimiza ℓ·(1 + α·R) y R(P) coincide con el cálculo manual', () => {
  // Directo: 100 m con R = 4 -> costo 100·(1 + 0,25·4) = 200. Desvío: 120 m con R = 0 -> costo 120.
  const grafo = redConDesvio(120);
  const { corta, alternativa } = rutas(grafo, [4, 0], 0.25, A, mover(A, 0, 100));
  cerca(corta.distancia, 100);
  cerca(corta.riesgo, 400, 1); // R(P) = 100 m · 4
  cerca(alternativa.distancia, 120);
  cerca(alternativa.riesgo, 0, 1); // las coordenadas se guardan con 6 decimales (unos 10 cm)
  const c = compararRutas(corta, alternativa, 0.4);
  assert.equal(c.estado, 'alternativa');
  cerca(c.distanciaExtra, 0.2, 0.005);
  cerca(c.riesgoEvitado, 1, 0.005);
});

test('si la alternativa supera TOPE_DIST solo queda la ruta más corta (HU_08.1)', () => {
  const grafo = redConDesvio(150); // 50 % más larga
  const { corta, alternativa } = rutas(grafo, [4, 0], 0.25, A, mover(A, 0, 100));
  cerca(alternativa.distancia, 150);
  assert.equal(compararRutas(corta, alternativa, 0.4).estado, 'excede');
  assert.equal(compararRutas(corta, alternativa, 0.6).estado, 'alternativa'); // el tope es un parámetro
});

test('si la alternativa coincide con la más corta se informa que ya es la de menor exposición (HU_08.2)', () => {
  // Directo con R = 0,5 -> costo 112,5 < 120 del desvío.
  const grafo = redConDesvio(120);
  const { corta, alternativa } = rutas(grafo, [0.5, 0], 0.25, A, mover(A, 0, 100));
  assert.equal(compararRutas(corta, alternativa, 0.4).estado, 'igual');
});

test('si R(P) de la ruta más corta es 0 no se calcula el riesgo evitado (HU_07.3)', () => {
  const grafo = redConDesvio(120);
  const { corta, alternativa } = rutas(grafo, [0, 0], 0.25, A, mover(A, 0, 100));
  const c = compararRutas(corta, alternativa, 0.4);
  assert.equal(c.sinRiesgo, true);
  assert.equal(c.riesgoEvitado, null);
  assert.equal(c.estado, 'igual');
});

test('un clic se ajusta al tramo más cercano y a más de 100 m no se fija (HU_04)', () => {
  const grafo = redConDesvio(120);
  const cercaDelTramo = ajustarPunto(grafo, ...mover(A, -30, 40), 100);
  cerca(cercaDelTramo.dist, 30, 0.5);
  cerca(cercaDelTramo.recorrido, 40, 0.5);
  assert.equal(ajustarPunto(grafo, ...mover(A, -130, 40), 100), null);
});

test('origen y destino a mitad de tramo: la distancia cuenta solo los trozos recorridos', () => {
  const grafo = redConDesvio(120);
  const { corta } = rutas(grafo, [1, 1], 0.25, mover(A, 0, 20), mover(A, 0, 70));
  cerca(corta.distancia, 50);
  cerca(corta.riesgo, 50, 0.5);
  assert.equal(corta.linea.length, 4);
});

test('sin camino entre origen y destino el resultado es nulo (HU_09.2)', () => {
  const B = mover(A, 0, 100);
  const C = mover(A, 300, 0);
  const D = mover(A, 300, 100);
  const grafo = construirGrafo([celdaDePrueba([A, B, C, D], [{ u: 0, v: 1, sector: 0 }, { u: 2, v: 3, sector: 0 }])]);
  const o = ajustarPunto(grafo, A[0], A[1], 100);
  const d = ajustarPunto(grafo, D[0], D[1], 100);
  const { factor, riesgo } = pesosDeTramos(grafo, [1], 0);
  assert.equal(calcularRuta(grafo, o, d, factor, riesgo), null);
});

test('un tramo sin sector usa R = 1 y uno en un límite usa el mayor R (HU_02d)', () => {
  const B = mover(A, 0, 100);
  const C = mover(A, 0, 200);
  const grafo = construirGrafo([celdaDePrueba([A, B, C], [{ u: 0, v: 1 }, { u: 1, v: 2, sector: 0, vecino: 1 }])]);
  const { riesgo, factor } = pesosDeTramos(grafo, [0.5, 3], 0.25);
  assert.deepEqual([...riesgo], [1, 3]);
  assert.deepEqual([...factor], [1.25, 1.75]);
});

test('tramos repartidos en varias celdas: se unen por su numeración global', () => {
  const B = mover(A, 0, 100);
  const C = mover(A, 0, 200);
  const celda1 = celdaDePrueba([A, B], [{ u: 0, v: 1, sector: 0 }], 0);
  const celda2 = { ...celdaDePrueba([C], [], 2), u: [0], v: [1], l: [1000], s: [0], t: [-1], g: [0] };
  const grafo = construirGrafo([celda2, celda1]);
  assert.equal(grafo.n, 3);
  assert.equal(grafo.m, 2);
  const solo = construirGrafo([celda2]); // el otro extremo no está cargado: el tramo se ignora
  assert.equal(solo.m, 0);
});

test('en redes aleatorias la alternativa nunca tiene más riesgo ni es más corta que la ruta más corta (RNF_07)', () => {
  let semilla = 12345;
  const azar = () => (semilla = (semilla * 1103515245 + 12345) % 2147483648) / 2147483648;
  for (let red = 0; red < 40; red++) {
    const lado = 6;
    const nodos = [];
    for (let i = 0; i < lado; i++) for (let j = 0; j < lado; j++) nodos.push(mover(A, i * 80 + azar() * 30, j * 80 + azar() * 30));
    const tramos = [];
    const nSectores = 5;
    for (let i = 0; i < lado; i++) {
      for (let j = 0; j < lado; j++) {
        const k = i * lado + j;
        if (j + 1 < lado && azar() > 0.12) tramos.push({ u: k, v: k + 1, sector: Math.floor(azar() * nSectores), vecino: azar() > 0.7 ? Math.floor(azar() * nSectores) : -1 });
        if (i + 1 < lado && azar() > 0.12) tramos.push({ u: k, v: k + lado, sector: Math.floor(azar() * nSectores) });
      }
    }
    const grafo = construirGrafo([celdaDePrueba(nodos, tramos)]);
    const R = Array.from({ length: nSectores }, () => (azar() > 0.3 ? azar() * 6 : 0));
    for (const alfa of [0.1, 0.25, 0.5]) {
      for (let par = 0; par < 6; par++) {
        const a = nodos[Math.floor(azar() * nodos.length)];
        const b = nodos[Math.floor(azar() * nodos.length)];
        const o = ajustarPunto(grafo, a[0] + 0.0001, a[1], 100);
        const d = ajustarPunto(grafo, b[0], b[1] + 0.0001, 100);
        if (!o || !d) continue;
        const base = pesosDeTramos(grafo, R, 0);
        const pesos = pesosDeTramos(grafo, R, alfa);
        const corta = calcularRuta(grafo, o, d, base.factor, base.riesgo);
        const alternativa = calcularRuta(grafo, o, d, pesos.factor, pesos.riesgo);
        if (!corta) {
          assert.equal(alternativa, null);
          continue;
        }
        assert.ok(alternativa.riesgo <= corta.riesgo + 1e-6, `riesgo ${alternativa.riesgo} > ${corta.riesgo}`);
        assert.ok(alternativa.distancia >= corta.distancia - 1e-6);
        // El costo de la alternativa no puede superar el de recorrer la ruta corta con el mismo α.
        assert.ok(alternativa.costo <= corta.distancia + alfa * corta.riesgo + 1e-6);
        const c = compararRutas(corta, alternativa, 0.4);
        if (c.estado === 'alternativa') assert.ok(c.riesgoEvitado > 0 && c.distanciaExtra <= 0.4);
      }
    }
  }
});

test('la ruta de Dijkstra coincide con una búsqueda exhaustiva en una red pequeña', () => {
  const nodos = [A, mover(A, 0, 100), mover(A, 100, 0), mover(A, 100, 100), mover(A, 200, 50)];
  const tramos = [
    { u: 0, v: 1, sector: 0 }, { u: 0, v: 2, sector: 1 }, { u: 1, v: 3, sector: 2 },
    { u: 2, v: 3, sector: 0 }, { u: 2, v: 4, sector: 2 }, { u: 3, v: 4, sector: 1 }, { u: 1, v: 2, sector: 1 },
  ];
  const grafo = construirGrafo([celdaDePrueba(nodos, tramos)]);
  const R = [3, 0.2, 1.5];
  const { factor, riesgo } = pesosDeTramos(grafo, R, 0.5);
  const o = ajustarPunto(grafo, nodos[0][0], nodos[0][1], 50);
  const d = ajustarPunto(grafo, nodos[4][0], nodos[4][1], 50);
  const ruta = calcularRuta(grafo, o, d, factor, riesgo);
  let mejor = Infinity;
  const explorar = (nodo, costo, vistos) => {
    if (nodo === 4) { mejor = Math.min(mejor, costo); return; }
    for (let e = 0; e < grafo.m; e++) {
      const otro = grafo.eu[e] === nodo ? grafo.ev[e] : grafo.ev[e] === nodo ? grafo.eu[e] : -1;
      if (otro >= 0 && !vistos.has(otro)) explorar(otro, costo + grafo.largo[e] * factor[e], new Set(vistos).add(otro));
    }
  };
  explorar(0, 0, new Set([0]));
  cerca(ruta.costo, mejor, 1e-6);
});

test('corredor de celdas y tiempo de caminata', () => {
  const indice = { celda_grados: 0.02, celdas: { '231_-3705': [0, 1, 1], '231_-3704': [1, 1, 0], '232_-3704': [2, 1, 0] } };
  const claves = celdasDelCorredor(indice, [{ lat: 4.631, lon: -74.081 }, { lat: 4.632, lon: -74.079 }], 300);
  assert.deepEqual(claves.sort(), ['231_-3704', '231_-3705']);
  assert.equal(minutosDeCaminata(1000, 5), 12); // 1 km a 5 km/h
});

test('borde de la zona cubierta: solo los lados que pertenecen a una celda', () => {
  const indice = { celda_grados: 0.02, celdas: { '231_-3705': [], '231_-3704': [] } };
  const borde = bordeDeCobertura(indice);
  assert.equal(borde.length, 6); // dos celdas contiguas: 8 lados menos el compartido (que cuenta dos veces)
  assert.ok(borde.every(([a, b]) => a[0] === b[0] || a[1] === b[1]));
});
