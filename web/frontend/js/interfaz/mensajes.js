import { estado } from '../estado.js';
import { $, escapar } from './dom.js';
import { abrirPanel } from './panel.js';
import { abrirSeccion } from './secciones.js';

export function guia(texto, paso = 0) {
  $('guia').innerHTML = paso ? `<span class="guia-paso">Paso ${paso} de 2</span> ${escapar(texto)}` : escapar(texto);
}

export function actualizarGuia() {
  const { origen, destino } = estado.puntos;
  if (!origen) guia('Toca el mapa o busca una dirección para fijar el origen (A).', 1);
  else if (!destino) guia('Toca el mapa o busca una dirección para fijar el destino (B).', 2);
}

export function mensaje(titular, accion) {
  const caja = $('mensaje');
  if (!titular) {
    caja.hidden = true;
    caja.textContent = '';
    return;
  }
  caja.innerHTML = `<p><strong>${escapar(titular)}</strong>${escapar(accion)}</p>`;
  caja.hidden = false;
  abrirSeccion('trayecto', true);
  abrirPanel(true);
}

export function cargando(texto, esError = false) {
  const caja = $('carga');
  caja.hidden = !texto;
  caja.textContent = texto || '';
  caja.classList.toggle('error', esError);
}
