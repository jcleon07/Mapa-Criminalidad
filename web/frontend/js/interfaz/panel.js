import { servicios } from '../estado.js';
import { $ } from './dom.js';

const PANEL_GUARDADO = 'ruta-segura:panel';
export const pantallaAncha = () => !window.matchMedia('(max-width: 860px)').matches;

export function abrirPanel(abierto) {
  const panel = $('panel');
  if (panel.dataset.abierto === String(abierto)) return;
  panel.dataset.abierto = String(abierto);
  $('asa').setAttribute('aria-expanded', String(abierto));
  requestAnimationFrame(() => servicios.mapa?.redimensionar());
}

export function plegarPanel(plegado, { enfocar = true } = {}) {
  const app = $('app');
  const antes = app.dataset.panel === 'plegado';
  app.dataset.panel = plegado ? 'plegado' : 'abierto';
  for (const id of ['plegar', 'desplegar']) $(id).setAttribute('aria-expanded', String(!plegado));
  $('desplegar').hidden = !plegado;
  try { localStorage.setItem(PANEL_GUARDADO, app.dataset.panel); } catch {}
  if (enfocar) (plegado ? $('desplegar') : $('plegar')).focus();
  if (antes === plegado) return;
  let hecho = false;
  const ajustar = () => { if (!hecho) { hecho = true; servicios.mapa?.redimensionar(); } };
  app.addEventListener('transitionend', (evento) => { if (evento.target === app) ajustar(); }, { once: true });
  setTimeout(ajustar, 300);
}

export function conectarPanel() {
  let guardado = null;
  try { guardado = localStorage.getItem(PANEL_GUARDADO); } catch {}
  if (guardado === 'plegado' && pantallaAncha()) plegarPanel(true, { enfocar: false });
  $('plegar').addEventListener('click', () => plegarPanel(true));
  $('desplegar').addEventListener('click', () => plegarPanel(false));
  $('asa').addEventListener('click', () => abrirPanel($('panel').dataset.abierto !== 'true'));
  document.addEventListener('keydown', (evento) => {
    const atajoAjeno = evento.metaKey || (evento.ctrlKey && !evento.altKey);
    if (evento.key !== '[' || atajoAjeno || !pantallaAncha()) return;
    if (evento.target.closest?.('input, select, textarea, dialog[open]')) return;
    evento.preventDefault();
    plegarPanel($('app').dataset.panel !== 'plegado');
  });
}
