// RNF_07: los valores de riesgo deben coincidir con el cálculo manual de casos de prueba.
import test from 'node:test';
import assert from 'node:assert/strict';
import { calcularRiesgo, franjaDeMinuto, intensidad, percentil, riesgoDeTramo } from '../../frontend/js/dominio/riesgo.js';

const sectores = [
  { c: 'A', a: 100000 },
  { c: 'B', a: 200000 },
  { c: 'C', a: 700000 },
];
const hurtos = {
  meses: ['2021-01', '2021-02', '2021-03'],
  totales: { dia: [20, 25, 9], noche: [12, 30, 8] },
  sectores: {
    A: { dia: [10, 20, 5], noche: [6, 12, 3] },
    B: { dia: [4, 6, 2], noche: [0, 8, 1] },
  },
};
const cerca = (a, b) => assert.ok(Math.abs(a - b) < 1e-9, `${a} ≠ ${b}`);

test('R coincide con el cálculo manual (ene-feb, día)', () => {
  // Casos: A = 30, B = 10, C = 0. Ciudad: 40 casos en 1 000 000 m² -> 0,00004 casos/m².
  // R(A) = (30 / 100 000) / 0,00004 = 7,5   R(B) = (10 / 200 000) / 0,00004 = 1,25   R(C) = 0
  const r = calcularRiesgo(sectores, hurtos, { desde: '2021-01', hasta: '2021-02', franja: 'dia' });
  cerca(r.R[0], 7.5);
  cerca(r.R[1], 1.25);
  assert.equal(r.R[2], 0);
  assert.equal(r.casosCiudad, 40);
  assert.equal(r.totalRegistrado, 45); // incluye los casos sin emparejar
});

test('R = 1 es el promedio de la ciudad: la media de R ponderada por área vale 1', () => {
  const r = calcularRiesgo(sectores, hurtos, { desde: '2021-01', hasta: '2021-03', franja: 'noche' });
  const media = sectores.reduce((s, sector, i) => s + r.R[i] * sector.a, 0) / r.areaCiudad;
  cerca(media, 1);
});

test('un sector sin casos en el periodo y la franja tiene R = 0', () => {
  const r = calcularRiesgo(sectores, hurtos, { desde: '2021-01', hasta: '2021-01', franja: 'noche' });
  assert.equal(r.R[1], 0); // B no tiene casos de noche en enero
  assert.equal(r.R[2], 0);
});

test('cambiar el periodo o la franja cambia R sin tocar los datos', () => {
  const dia = calcularRiesgo(sectores, hurtos, { desde: '2021-03', hasta: '2021-03', franja: 'dia' });
  const noche = calcularRiesgo(sectores, hurtos, { desde: '2021-03', hasta: '2021-03', franja: 'noche' });
  cerca(dia.R[0], (5 / 100000) / (7 / 1000000));
  cerca(noche.R[0], (3 / 100000) / (4 / 1000000));
});

test('sin casos en la ciudad todos los R valen 0', () => {
  const vacio = { meses: ['2021-01'], totales: { dia: [0] }, sectores: {} };
  const r = calcularRiesgo(sectores, vacio, { desde: '2021-01', hasta: '2021-01', franja: 'dia' });
  assert.deepEqual([...r.R], [0, 0, 0]);
  assert.equal(r.referencia, 0);
});

test('un periodo fuera de la base o invertido se rechaza', () => {
  assert.throws(() => calcularRiesgo(sectores, hurtos, { desde: '2020-12', hasta: '2021-01', franja: 'dia' }), RangeError);
  assert.throws(() => calcularRiesgo(sectores, hurtos, { desde: '2021-03', hasta: '2021-01', franja: 'dia' }), RangeError);
  assert.throws(() => calcularRiesgo(sectores, hurtos, { desde: '2021-01', hasta: '2021-01', franja: 'tarde' }), RangeError);
});

test('R de un tramo: sector del punto medio, el mayor en un límite y 1 fuera de todo sector (HU_02d)', () => {
  const R = [7.5, 1.25, 0];
  assert.equal(riesgoDeTramo(R, 1, -1), 1.25);
  assert.equal(riesgoDeTramo(R, 1, 0), 7.5);
  assert.equal(riesgoDeTramo(R, 2, 1), 1.25);
  assert.equal(riesgoDeTramo(R, -1, -1), 1);
});

test('la intensidad del halo depende solo de R y se satura en la referencia', () => {
  assert.equal(intensidad(0, 4), 0);
  assert.equal(intensidad(2, 4), 0.5);
  assert.equal(intensidad(9, 4), 1);
  assert.equal(percentil([1, 2, 3, 4, 5], 50), 3);
  cerca(percentil([1, 2, 3, 4, 5], 95), 4.8);
});

test('franjas del glosario: día 06:00-17:59, noche 18:00-05:59', () => {
  const franjas = [
    { id: 'dia', desde: '06:00', hasta: '17:59' },
    { id: 'noche', desde: '18:00', hasta: '05:59' },
  ];
  assert.equal(franjaDeMinuto(6 * 60, franjas), 'dia');
  assert.equal(franjaDeMinuto(17 * 60 + 59, franjas), 'dia');
  assert.equal(franjaDeMinuto(18 * 60, franjas), 'noche');
  assert.equal(franjaDeMinuto(0, franjas), 'noche');
  assert.equal(franjaDeMinuto(5 * 60 + 59, franjas), 'noche');
});

test('descripción en palabras de R, simétrica alrededor del promedio', async () => {
  const { etiquetaDeRiesgo } = await import('../../frontend/js/dominio/riesgo.js');
  assert.equal(etiquetaDeRiesgo(0), 'sin hurtos registrados');
  assert.equal(etiquetaDeRiesgo(0.5), 'por debajo del promedio');
  assert.equal(etiquetaDeRiesgo(2 / 3), 'cerca del promedio');
  assert.equal(etiquetaDeRiesgo(1.5), 'cerca del promedio');
  assert.equal(etiquetaDeRiesgo(1.51), 'por encima del promedio');
  assert.equal(etiquetaDeRiesgo(3.2), 'muy por encima del promedio');
});
