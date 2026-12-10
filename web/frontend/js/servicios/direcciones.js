import { pedirConEspera } from './api.js';

export const LARGO_MAXIMO = 150;
const PERMITIDOS = /^[\p{L}\p{N}_\s#.,\-/°º]+$/u;
const ESPERA_MS = 90000;

export class ErrorDeBusqueda extends Error {
  constructor(mensaje, { reintentarEn = 0, servicioCaido = false } = {}) {
    super(mensaje);
    this.reintentarEn = reintentarEn;
    this.servicioCaido = servicioCaido;
  }
}

export function revisarDireccion(texto) {
  const limpio = String(texto ?? '').trim().replace(/\s+/g, ' ');
  if (!limpio) throw new ErrorDeBusqueda('Escribe una dirección o el nombre de un lugar.');
  if (limpio.length > LARGO_MAXIMO) throw new ErrorDeBusqueda(`La dirección no puede tener más de ${LARGO_MAXIMO} caracteres.`);
  if (!PERMITIDOS.test(limpio)) throw new ErrorDeBusqueda('Usa solo letras, números y los signos # . , - /');
  return limpio;
}

export async function buscarDireccion(base, texto, esperaMs = ESPERA_MS) {
  const direccion = revisarDireccion(texto);
  let respuesta;
  try {
    respuesta = await pedirConEspera(`${base}direcciones`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ direccion }),
    }, esperaMs);
  } catch {
    throw new ErrorDeBusqueda('No pudimos conectarnos con el buscador de direcciones.', { servicioCaido: true });
  }
  let cuerpo = null;
  try {
    cuerpo = await respuesta.json();
  } catch {}
  if (respuesta.ok && Array.isArray(cuerpo?.resultados)) {
    return {
      resultados: cuerpo.resultados.filter((r) => Number.isFinite(r?.lat) && Number.isFinite(r?.lon)),
      mensaje: cuerpo.mensaje ?? null,
      atribucion: cuerpo.atribucion ?? 'Búsqueda: Nominatim. Datos © OpenStreetMap contributors, licencia ODbL.',
    };
  }
  const reintentarEn = Number(respuesta.headers?.get?.('Retry-After')) || 0;
  if (respuesta.status === 429) {
    throw new ErrorDeBusqueda('Hiciste muchas búsquedas seguidas.', { reintentarEn: reintentarEn || 60 });
  }
  if (respuesta.status === 400 && cuerpo?.error) throw new ErrorDeBusqueda(cuerpo.error);
  if (respuesta.status === 503 && reintentarEn) throw new ErrorDeBusqueda(cuerpo?.error ?? 'Hay muchas búsquedas en este momento.', { reintentarEn });
  throw new ErrorDeBusqueda(cuerpo?.error ?? 'El buscador de direcciones no está disponible ahora.', { servicioCaido: true });
}
