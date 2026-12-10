import { $ } from './dom.js';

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
    try { localStorage.setItem(TEMA_GUARDADO, tema); } catch {}
  });
  sistemaOscuro.addEventListener('change', (evento) => {
    let guardado = null;
    try { guardado = localStorage.getItem(TEMA_GUARDADO); } catch {}
    if (!guardado) aplicarTema(evento.matches ? 'oscuro' : 'claro');
  });
}

export function seguirModoDeEntrada() {
  const raiz = document.documentElement;
  document.addEventListener('pointerdown', () => { raiz.dataset.entrada = 'puntero'; }, true);
  document.addEventListener('keydown', (evento) => {
    if (!evento.ctrlKey && !evento.metaKey) raiz.dataset.entrada = 'teclado';
  }, true);
}
