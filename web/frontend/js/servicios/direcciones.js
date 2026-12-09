// Búsqueda por dirección (HU_05) con POST /api/direcciones (contrato en docs/API.md).
//
// El servidor consulta Nominatim (OpenStreetMap) y cumple su política de uso. Por esa política, aquí no hay
// autocompletar: se busca solo cuando la persona confirma. La dirección va en el cuerpo, nunca en la URL.
import { pedirConEspera } from './api.js';

export const LARGO_MAXIMO = 150;
// Las mismas reglas que el servidor (backend/api/direcciones.py): letras con tildes, números y signos de una dirección.
const PERMITIDOS = /^[\p{L}\p{N}_\s#.,\-/°º]+$/u;
const ESPERA_MS = 90000;   // si la API estaba dormida, despertar tarda ~20 s (medido); Render indica hasta ~1 min

/** Error de búsqueda con un texto para mostrar tal cual. */
export class ErrorDeBusqueda extends Error {
  constructor(mensaje, { reintentarEn = 0, servicioCaido = false } = {}) {
    super(mensaje);
    this.reintentarEn = reintentarEn;     // segundos que conviene esperar antes de volver a intentar
    this.servicioCaido = servicioCaido;   // el buscador no está disponible: marcar el punto en el mapa
  }
}

/** Revisa el texto antes de enviarlo. Devuelve el texto limpio, o lanza ErrorDeBusqueda. */
export function revisarDireccion(texto) {
  const limpio = String(texto ?? '').trim().replace(/\s+/g, ' ');
  if (!limpio) throw new ErrorDeBusqueda('Escribe una dirección o el nombre de un lugar.');
  if (limpio.length > LARGO_MAXIMO) throw new ErrorDeBusqueda(`La dirección no puede tener más de ${LARGO_MAXIMO} caracteres.`);
  if (!PERMITIDOS.test(limpio)) throw new ErrorDeBusqueda('Usa solo letras, números y los signos # . , - /');
  return limpio;
}

/**
 * Busca una dirección de Bogotá. Devuelve { resultados, mensaje, atribucion }:
 * resultados son 0 a 5 opciones { nombre, detalle, lat, lon, tipo } dentro del perímetro urbano, y mensaje
 * (si no es null) es el texto que se muestra tal cual, por ejemplo cuando no se encontró la dirección.
 */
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
  } catch { /* respuesta sin JSON: se trata abajo como error */ }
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
