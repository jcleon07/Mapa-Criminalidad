// Carga de datos desde la base (por la API) con respaldo en los archivos de frontend/datos/.
import test from 'node:test';
import assert from 'node:assert/strict';
import { FuenteDeDatos, Red } from '../../frontend/js/servicios/carga.js';
import { LimiteDeConsultas, RegistroAnonimo } from '../../frontend/js/servicios/registro.js';

const ARCHIVOS = {
  'datos/sectores.json': { sectores: [{ c: '001101' }] },
  'datos/hurtos.json': { meses: ['2021-01'] },
  'datos/red/indice.json': { celdas: { '1_1': [0, 1, 1], '1_2': [1, 1, 0] } },
  'datos/red/c_1_1.json': { b: 0, origen: 'archivo' },
  'datos/red/c_1_2.json': { b: 1, origen: 'archivo' },
};

/**
 * Sustituye fetch. `api(ruta, opciones)` responde las rutas de la API: { status, cuerpo, origen } o lanza.
 * Los archivos responden siempre con ARCHIVOS.
 */
function simular(api) {
  const llamadas = [];
  globalThis.fetch = async (url, opciones = {}) => {
    llamadas.push({ url, opciones });
    if (url.startsWith('API/')) {
      const r = await api(url.slice(4), opciones);
      return {
        ok: r.status >= 200 && r.status < 300, status: r.status,
        headers: new Map([['X-Origen-Datos', r.origen ?? 'supabase']]), json: async () => r.cuerpo,
      };
    }
    if (!ARCHIVOS[url]) return { ok: false, status: 404, json: async () => ({}) };
    return { ok: true, status: 200, json: async () => structuredClone(ARCHIVOS[url]) };
  };
  return llamadas;
}

const CONFIG = { espera_datos_api_ms: 30, espera_celdas_api_ms: 30 };

test('con la API disponible, los datos salen de la base y las celdas llegan en un solo lote', async () => {
  const llamadas = simular((ruta, opciones) => {
    if (ruta === 'datos/sectores') return { status: 200, cuerpo: { sectores: [{ c: 'BD' }] } };
    if (ruta === 'datos/hurtos') return { status: 200, cuerpo: { meses: [] } };
    if (ruta === 'red/indice') return { status: 200, cuerpo: ARCHIVOS['datos/red/indice.json'] };
    if (ruta === 'red/celdas') {
      const { claves } = JSON.parse(opciones.body);
      return { status: 200, cuerpo: Object.fromEntries(claves.map((c) => [c, { clave: c, origen: 'base' }])) };
    }
    return { status: 404 };
  });
  const fuente = new FuenteDeDatos(CONFIG, 'API/');
  const base = await fuente.cargarBase();
  assert.equal(base.sectores.sectores[0].c, 'BD');
  const red = await Red.abrir(fuente);
  const celdas = await red.celdas(['1_1', '1_2']);
  assert.deepEqual(celdas.map((c) => c.origen), ['base', 'base']);
  await red.celdas(['1_2', '1_1']);                       // ya están en memoria
  const lotes = llamadas.filter((l) => l.url === 'API/red/celdas');
  assert.equal(lotes.length, 1);
  assert.equal(lotes[0].opciones.method, 'POST');
  assert.deepEqual(JSON.parse(lotes[0].opciones.body), { claves: ['1_1', '1_2'] });
  assert.equal(fuente.origen, 'supabase');
});

test('API dormida (no responde a tiempo): se usan los archivos el resto de la sesión', async () => {
  const llamadas = simular((ruta, opciones) => new Promise((_, rechazar) => {
    opciones.signal.addEventListener('abort', () => rechazar(new Error('abortado')));
  }));
  const fuente = new FuenteDeDatos(CONFIG, 'API/');
  const base = await fuente.cargarBase();
  assert.equal(base.sectores.sectores[0].c, '001101');
  assert.equal(fuente.origen, 'archivos');
  const red = await Red.abrir(fuente);
  const [celda] = await red.celdas(['1_1']);
  assert.equal(celda.origen, 'archivo');
  assert.equal(llamadas.filter((l) => l.url.startsWith('API/')).length, 2);   // solo los dos intentos iniciales
});

test('si la API falla con las celdas, esa consulta sigue con los archivos', async () => {
  simular((ruta) => (ruta === 'red/celdas' ? { status: 503 } : { status: 200, cuerpo: ARCHIVOS['datos/red/indice.json'] }));
  const fuente = new FuenteDeDatos(CONFIG, 'API/');
  const red = await Red.abrir(fuente);
  assert.equal(fuente.origen, 'supabase');
  const celdas = await red.celdas(['1_1', '1_2']);
  assert.deepEqual(celdas.map((c) => c.b), [0, 1]);
  assert.equal(fuente.origen, 'archivos');
});

test('una respuesta incompleta de la API no se usa', async () => {
  simular((ruta) => (ruta === 'red/celdas' ? { status: 200, cuerpo: { '1_1': { b: 0, origen: 'base' } } }
    : { status: 200, cuerpo: ARCHIVOS['datos/red/indice.json'] }));
  const red = await Red.abrir(new FuenteDeDatos(CONFIG, 'API/'));
  const celdas = await red.celdas(['1_1', '1_2']);
  assert.deepEqual(celdas.map((c) => c.origen), ['archivo', 'archivo']);
});

test('una respuesta sin X-Origen-Datos (otra cosa respondió) se trata como fallo', async () => {
  globalThis.fetch = async (url) => (url.startsWith('API/')
    ? { ok: true, status: 200, headers: new Map(), json: async () => ({ falso: true }) }
    : { ok: true, status: 200, json: async () => structuredClone(ARCHIVOS[url]) });
  const fuente = new FuenteDeDatos(CONFIG, 'API/');
  assert.equal((await fuente.cargarBase()).sectores.sectores[0].c, '001101');
  assert.equal(fuente.origen, 'archivos');
});

test('con datos_desde_api = false no se llama a la API', async () => {
  const llamadas = simular(() => ({ status: 200, cuerpo: {} }));
  const fuente = new FuenteDeDatos({ ...CONFIG, datos_desde_api: false }, 'API/');
  await fuente.cargarBase();
  assert.equal(llamadas.some((l) => l.url.startsWith('API/')), false);
  assert.equal(fuente.origen, 'archivos');
});

test('si una celda no se pudo cargar, se vuelve a pedir en la consulta siguiente', async () => {
  let fallar = true;
  globalThis.fetch = async (url) => {
    if (url === 'datos/red/c_1_1.json' && fallar) throw new TypeError('Failed to fetch');
    return { ok: true, status: 200, json: async () => structuredClone(ARCHIVOS[url]) };
  };
  const red = new Red(ARCHIVOS['datos/red/indice.json'], new FuenteDeDatos({ datos_desde_api: false }, null));
  await assert.rejects(red.celdas(['1_1']));
  fallar = false;
  assert.equal((await red.celdas(['1_1']))[0].b, 0);
});

test('el registro anónimo incluye el origen de los datos', async () => {
  const enviados = [];
  globalThis.fetch = async (url, opciones) => {
    enviados.push(JSON.parse(opciones.body));
    return { status: 201, ok: true, headers: new Map() };
  };
  const registro = new RegistroAnonimo(new LimiteDeConsultas(60), 'B/', () => 'supabase');
  registro.estado = 'disponible';
  await registro.guardar({ resultado: 'ok' });
  assert.equal(enviados[0].fuente_datos, 'supabase');
});
