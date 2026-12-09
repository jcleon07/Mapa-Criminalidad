// Cómo se muestran números, distancias, tiempos, meses y riesgo en la interfaz (español de Colombia).
import { etiquetaDeRiesgo } from '../dominio/riesgo.js';

export const MESES = ['enero', 'febrero', 'marzo', 'abril', 'mayo', 'junio', 'julio', 'agosto', 'septiembre', 'octubre', 'noviembre', 'diciembre'];
export const numero = new Intl.NumberFormat('es-CO', { maximumFractionDigits: 0 });
export const decimal = new Intl.NumberFormat('es-CO', { minimumFractionDigits: 1, maximumFractionDigits: 1 });

export const mesLargo = (clave) => `${MESES[Number(clave.slice(5)) - 1]} de ${clave.slice(0, 4)}`;
export const mesCorto = (clave) => `${MESES[Number(clave.slice(5)) - 1].slice(0, 3)} ${clave.slice(0, 4)}`;
export const metros = (m) => (m < 1000 ? `${numero.format(Math.round(m / 10) * 10)} m` : `${decimal.format(m / 1000)} km`);
export const minutos = (m) => `${numero.format(Math.max(1, Math.round(m)))} min`;
export const porcentaje = (fraccion) => `${numero.format(Math.round(fraccion * 100))} %`;
export const titulo = (texto) => texto.toLowerCase().replace(/(^|\s)\S/g, (letra) => letra.toUpperCase());

export function textoFranja(franja) {
  return `${franja.nombre.toLowerCase()} (${franja.desde} a ${franja.hasta})`;
}

/** «2,1 veces el promedio · por encima del promedio» */
export function riesgoEnPalabras(R) {
  if (!(R > 0)) return etiquetaDeRiesgo(R);
  const veces = R < 0.1 ? 'menos de 0,1 veces el promedio' : `${decimal.format(R)} veces el promedio`;
  return `${veces} (${etiquetaDeRiesgo(R)})`;
}
