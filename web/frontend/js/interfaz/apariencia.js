// Tema claro u oscuro y modo de entrada (puntero o teclado).
import { $ } from './dom.js';

// El script del <head> ya aplicó el tema antes de pintar; aquí se conecta el botón
// y se sigue al sistema mientras la persona no haya elegido uno.
const TEMA_GUARDADO = 'ruta-segura:tema';
const sistemaOscuro = window.matchMedia('(prefers-color-scheme: dark)');

function aplicarTema(tema) {
  const oscuro = tema === 'oscuro';
  document.documentElement.dataset.tema = oscuro ? 'oscuro' : 'claro';
  const boton = $('boton-tema');
  boton.setAttribute('aria-pressed', String(oscuro));
  boton.title = oscuro ? 'Modo claro' : 'Modo oscuro';
  document.querySelector('meta[name="theme-color"]')?.setAttribute('content', oscuro ? '#1A1917' : '#FAF7F2');
}

export function conectarTema() {
  aplicarTema(document.documentElement.dataset.tema);
  $('boton-tema').addEventListener('click', () => {
    const tema = document.documentElement.dataset.tema === 'oscuro' ? 'claro' : 'oscuro';
    aplicarTema(tema);
    try { localStorage.setItem(TEMA_GUARDADO, tema); } catch { /* sin almacenamiento: dura hasta recargar */ }
  });
  sistemaOscuro.addEventListener('change', (evento) => {
    let guardado = null;
    try { guardado = localStorage.getItem(TEMA_GUARDADO); } catch { /* sin almacenamiento */ }
    if (!guardado) aplicarTema(evento.matches ? 'oscuro' : 'claro');
  });
}

// La cruz del centro y el anillo de foco del mapa son ayudas de teclado. Se recuerda si la última
// interacción fue con puntero o con teclado para no mostrarlas tras un clic (RITE, ronda 1: con clic
// derecho el navegador enfocaba el mapa y aparecía la cruz).
export function seguirModoDeEntrada() {
  const raiz = document.documentElement;
  document.addEventListener('pointerdown', () => { raiz.dataset.entrada = 'puntero'; }, true);
  document.addEventListener('keydown', (evento) => {
    if (!evento.ctrlKey && !evento.metaKey) raiz.dataset.entrada = 'teclado';
  }, true);
}
