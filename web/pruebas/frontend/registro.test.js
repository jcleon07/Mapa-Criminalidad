// HU_02e y RNF_02: registro anónimo, dirección de la API y comportamiento con el servidor dormido o caído.
import test from 'node:test';
import assert from 'node:assert/strict';
import { baseDeLaApi } from '../../frontend/js/servicios/api.js';
import { LimiteDeConsultas, RegistroAnonimo } from '../../frontend/js/servicios/registro.js';

const CONFIG = { api_publica: 'https://api.ejemplo.onrender.com/' };

/** Sustituye fetch: `responder(url, opciones)` devuelve { status, headers } o lanza un error. */
function simularFetch(responder) {
  const llamadas = [];
  globalThis.fetch = async (url, opciones = {}) => {
    llamadas.push({ url, opciones });
    const r = await responder(url, opciones);
    return { status: r.status, ok: r.status >= 200 && r.status < 300, headers: new Map(Object.entries(r.headers ?? {})) };
  };
  return llamadas;
}

test('la página publicada (https) usa la API publicada; la local usa el mismo servidor', () => {
  assert.equal(baseDeLaApi(CONFIG, { protocol: 'https:' }), 'https://api.ejemplo.onrender.com/api/');
  assert.equal(baseDeLaApi(CONFIG, { protocol: 'http:' }), 'api/');
  assert.equal(baseDeLaApi({}, { protocol: 'https:' }), 'api/');
});

test('solo se envían los campos permitidos', async () => {
  const llamadas = simularFetch(() => ({ status: 201 }));
  const registro = new RegistroAnonimo(new LimiteDeConsultas(60), 'B/');
  registro.estado = 'disponible';
  await registro.guardar({ resultado: 'ok', origen_lat: 4.6, direccion: 'Calle 45' });
  const enviado = JSON.parse(llamadas[0].opciones.body);
  assert.equal(llamadas[0].url, 'B/consultas');
  assert.equal(enviado.resultado, 'ok');
  assert.ok(!('origen_lat' in enviado) && !('direccion' in enviado));
});

test('mientras el servidor despierta, las consultas esperan y se envían después', async () => {
  let despierto;
  const salud = new Promise((resolver) => { despierto = resolver; });
  const llamadas = simularFetch((url) => (url.endsWith('salud') ? salud : { status: 201 }));
  const registro = new RegistroAnonimo(new LimiteDeConsultas(60), 'B/');
  const despertar = registro.despertar();
  await registro.guardar({ resultado: 'ok' });
  await registro.guardar({ resultado: 'error_mismo_punto' });
  assert.equal(llamadas.filter((l) => l.url === 'B/consultas').length, 0);
  despierto({ status: 200 });
  assert.equal(await despertar, 'disponible');
  assert.equal(llamadas.filter((l) => l.url === 'B/consultas').length, 2);
});

test('servidor caído: no se reintenta y no lanza errores', async () => {
  const llamadas = simularFetch(() => { throw new TypeError('Failed to fetch'); });
  const registro = new RegistroAnonimo(new LimiteDeConsultas(60), 'B/');
  assert.equal(await registro.despertar(), 'sin_servidor');
  await registro.guardar({ resultado: 'ok' });
  assert.equal(llamadas.length, 1);
  assert.equal(registro.entradas.length, 1);
});

test('el servidor tarda demasiado en despertar: se abandona sin bloquear', async () => {
  simularFetch((url, opciones) => new Promise((_, rechazar) => {
    opciones.signal.addEventListener('abort', () => rechazar(new Error('abortado')));
  }));
  const registro = new RegistroAnonimo(new LimiteDeConsultas(60), 'B/');
  assert.equal(await registro.despertar(20), 'sin_servidor');
});

test('un 429 bloquea las consultas el tiempo de Retry-After', async () => {
  simularFetch(() => ({ status: 429, headers: { 'Retry-After': '60' } }));
  const limite = new LimiteDeConsultas(60);
  const registro = new RegistroAnonimo(limite, 'B/');
  registro.estado = 'disponible';
  await registro.guardar({ resultado: 'ok' });
  assert.equal(limite.permitir(), false);
  assert.equal(limite.permitir(Date.now() + 61000), true);
});
