import { $ } from './dom.js';

const SECCIONES_GUARDADAS = 'ruta-segura:secciones';
const SECCIONES_POR_DEFECTO = { trayecto: true, rutas: true, datos: false, calor: false };
let seccionesGuardadas = {};

export function abrirSeccion(nombre, abierta, { guardar = false } = {}) {
  const seccion = document.querySelector(`.bloque[data-seccion="${nombre}"]`);
  if (!seccion) return;
  seccion.dataset.abierto = String(abierta);
  seccion.querySelector('.bloque-boton').setAttribute('aria-expanded', String(abierta));
  seccion.querySelector('.bloque-cuerpo').inert = !abierta;
  if (!guardar) return;
  seccionesGuardadas[nombre] = abierta;
  try { localStorage.setItem(SECCIONES_GUARDADAS, JSON.stringify(seccionesGuardadas)); } catch {}
}

export function resumirSeccion(nombre, texto) {
  const resumen = $(`r-${nombre}`);
  if (resumen) resumen.textContent = texto;
}

export function conectarSecciones() {
  try { seccionesGuardadas = JSON.parse(localStorage.getItem(SECCIONES_GUARDADAS)) || {}; } catch { seccionesGuardadas = {}; }
  for (const seccion of document.querySelectorAll('.bloque[data-seccion]')) {
    const nombre = seccion.dataset.seccion;
    abrirSeccion(nombre, seccionesGuardadas[nombre] ?? SECCIONES_POR_DEFECTO[nombre]);
    seccion.querySelector('.bloque-boton').addEventListener('click', () => {
      abrirSeccion(nombre, seccion.dataset.abierto !== 'true', { guardar: true });
    });
  }
  resumirSeccion('trayecto', 'Sin puntos fijados');
  resumirSeccion('calor', $('ver-calor').checked ? 'Visible' : 'Oculto');
}
