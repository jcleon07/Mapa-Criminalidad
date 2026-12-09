// Búsqueda por dirección (HU_05): validación, contrato de POST /api/direcciones y errores.
import test from 'node:test';
import assert from 'node:assert/strict';
import { buscarDireccion, ErrorDeBusqueda, revisarDireccion } from '../../frontend/js/servicios/direcciones.js';

function responder(status, cuerpo, encabezados = {}) {
  const llamadas = [];
  globalThis.fetch = async (url, opciones) => {
    llamadas.push({ url, opciones });
    return { ok: status >= 200 && status < 300, status, headers: new Map(Object.entries(encabezados)), json: async () => cuerpo };
  };
  return llamadas;
}

test('revisa el texto igual que el servidor', () => {
  assert.equal(revisarDireccion('  Cra 8   # 10-65 '), 'Cra 8 # 10-65');
  assert.equal(revisarDireccion('Av. Calle 26 N° 59-41, Bogotá'), 'Av. Calle 26 N° 59-41, Bogotá');
  assert.equal(revisarDireccion('Plaza de Bolívar'), 'Plaza de Bolívar');
  assert.throws(() => revisarDireccion('   '), ErrorDeBusqueda);
  assert.throws(() => revisarDireccion('x'.repeat(151)), /150/);
  assert.throws(() => revisarDireccion('<script>'), ErrorDeBusqueda);
});

test('la dirección va en el cuerpo de un POST, nunca en la URL', async () => {
  const llamadas = responder(200, { consulta: 'Carrera 8 10-65, Bogotá', resultados: [], mensaje: null, atribucion: 'Nominatim' });
  await buscarDireccion('API/', 'Cra 8 # 10-65');
  assert.equal(llamadas[0].url, 'API/direcciones');
  assert.equal(llamadas[0].opciones.method, 'POST');
  assert.deepEqual(JSON.parse(llamadas[0].opciones.body), { direccion: 'Cra 8 # 10-65' });
  assert.ok(!llamadas[0].url.includes('Cra'));
});

test('devuelve las opciones con su atribución', async () => {
  const resultados = [
    { nombre: 'Carrera 8 # 10-65', detalle: 'Centro Administrativo · Candelaria', lat: 4.5977, lon: -74.0763, tipo: 'direccion' },
    { nombre: 'Sin coordenadas', lat: null, lon: -74 },
  ];
  responder(200, { resultados, mensaje: null, atribucion: 'Búsqueda: Nominatim.' });
  const respuesta = await buscarDireccion('API/', 'Cra 8 # 10-65');
  assert.equal(respuesta.resultados.length, 1);               // se descarta la opción sin coordenadas
  assert.equal(respuesta.atribucion, 'Búsqueda: Nominatim.');
});

test('sin resultados, entrega el mensaje del servidor tal cual', async () => {
  const mensaje = 'No encontramos esa dirección exacta en Bogotá.';
  responder(200, { resultados: [], mensaje, atribucion: 'x' });
  assert.equal((await buscarDireccion('API/', 'Calle 1 # 1-1')).mensaje, mensaje);
});

test('errores: 400 con su texto, 429 y 503 con espera, servicio caído y sin conexión', async () => {
  responder(400, { error: 'La dirección tiene caracteres no válidos.' });
  await assert.rejects(buscarDireccion('API/', 'Calle 1'), { message: 'La dirección tiene caracteres no válidos.' });

  responder(429, { error: 'Demasiadas solicitudes.' }, { 'Retry-After': '60' });
  await assert.rejects(buscarDireccion('API/', 'Calle 1'), (e) => e.reintentarEn === 60);

  responder(503, { error: 'Hay muchas búsquedas en este momento.' }, { 'Retry-After': '3' });
  await assert.rejects(buscarDireccion('API/', 'Calle 1'), (e) => e.reintentarEn === 3 && !e.servicioCaido);

  responder(503, { error: 'El buscador de direcciones no está disponible ahora. Marca el punto en el mapa.' });
  await assert.rejects(buscarDireccion('API/', 'Calle 1'), (e) => e.servicioCaido && e.message.startsWith('El buscador'));

  globalThis.fetch = async () => { throw new TypeError('Failed to fetch'); };
  await assert.rejects(buscarDireccion('API/', 'Calle 1'), (e) => e instanceof ErrorDeBusqueda && e.servicioCaido);
});
