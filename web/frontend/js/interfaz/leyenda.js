// Leyenda del mapa (HU_03): escala, fuente, periodo y franja.
import { estado, franjaActual } from '../estado.js';
import { $ } from './dom.js';
import { decimal, mesCorto, textoFranja } from './formato.js';

export function alternarLeyenda(abierta) {
  $('leyenda-boton').setAttribute('aria-expanded', String(abierta));
  $('leyenda-cuerpo').hidden = !abierta;
}

export function conectarLeyenda() {
  $('leyenda-boton').addEventListener('click', () => alternarLeyenda($('leyenda-boton').getAttribute('aria-expanded') !== 'true'));
  if (window.matchMedia('(max-width: 860px)').matches) alternarLeyenda(false);
}

/** Espacio que ocupa la leyenda abierta sobre el mapa, para encuadrar las rutas sin taparlas. */
export function espacioDeLaLeyenda() {
  if ($('leyenda-cuerpo').hidden) return {};
  const leyenda = $('leyenda').getBoundingClientRect();
  const zona = $('zona-mapa').getBoundingClientRect();
  if (leyenda.width > zona.width * 0.6) return {};
  return leyenda.left - zona.left < zona.right - leyenda.right
    ? { izquierda: leyenda.right - zona.left }
    : { derecha: zona.right - leyenda.left };
}

export function actualizarLeyenda() {
  const { riesgo, hurtos, periodo } = estado;
  $('escala-alto').textContent = riesgo.referencia > 0 ? `Alto (R de ${decimal.format(riesgo.referencia)} o más)` : 'Alto';
  $('leyenda-fuente').textContent = `Fuente: ${hurtos.fuente}. ${hurtos.delito}. R = 1 es el promedio de la ciudad.`;
  $('leyenda-periodo').textContent = `Periodo: ${mesCorto(periodo.desde)} a ${mesCorto(periodo.hasta)}. Franja: ${textoFranja(franjaActual())}.`;
}
