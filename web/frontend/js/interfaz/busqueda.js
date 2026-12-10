import { fijarPunto } from '../consulta.js';
import { estado, servicios } from '../estado.js';
import { baseDeLaApi } from '../servicios/api.js';
import { buscarDireccion, ErrorDeBusqueda } from '../servicios/direcciones.js';
import { $, escapar } from './dom.js';

const NOMBRE = { origen: 'origen', destino: 'destino' };
const AVISO_DESPERTAR_MS = 3000;

let turno = 0;
let resultados = [];
let bloqueada = false;

function estadoDeBusqueda(texto, esError = false) {
  const caja = $('busqueda-estado');
  caja.hidden = !texto;
  caja.textContent = texto || '';
  caja.classList.toggle('error', esError);
}

function mostrarAtribucion(texto) {
  const caja = $('atribucion-busqueda');
  caja.hidden = !texto;
  caja.textContent = texto || '';
}

function mostrarOpciones(lista) {
  resultados = lista;
  const caja = $('opciones');
  caja.innerHTML = lista.map((r, i) => `
    <li><button type="button" class="opcion" data-indice="${i}">
      <span class="opcion-nombre">${escapar(r.nombre)}</span>
      ${r.detalle ? `<span class="opcion-detalle">${escapar(r.detalle)}</span>` : ''}
    </button></li>`).join('');
  caja.hidden = lista.length === 0;
}

export function limpiarBusqueda() {
  turno++;
  mostrarOpciones([]);
  estadoDeBusqueda('');
  mostrarAtribucion('');
  if (!bloqueada) ocupado(false);
}

function ocupado(si) {
  $('buscar').disabled = si;
  $('busqueda').setAttribute('aria-busy', String(si));
}

async function elegir(resultado) {
  const tipo = estado.activo;
  const antes = estado.puntos[tipo];
  mostrarOpciones([]);
  servicios.mapa.irA(resultado.lat, resultado.lon);
  await fijarPunto(tipo, resultado.lat, resultado.lon);
  if (estado.puntos[tipo] === antes) {
    estadoDeBusqueda('');
    return;
  }
  $('direccion').value = '';
  const via = resultado.tipo === 'via'
    ? ' Es una vía larga: revisa en el mapa que el punto quedó donde quieres y, si no, toca el lugar exacto.'
    : resultado.tipo === 'cruce'
      ? ' Es la esquina de esa cuadra: si hace falta, toca en el mapa el lugar exacto.'
      : '';
  estadoDeBusqueda(`${NOMBRE[tipo][0].toUpperCase()}${NOMBRE[tipo].slice(1)} fijado en ${resultado.nombre}.${via}`);
}

async function buscar(evento) {
  evento.preventDefault();
  if (bloqueada) return;
  const texto = $('direccion').value;
  const propio = ++turno;
  mostrarOpciones([]);
  mostrarAtribucion('');
  ocupado(true);
  estadoDeBusqueda('Buscando…');
  const aviso = setTimeout(() => {
    if (propio === turno) estadoDeBusqueda('Buscando… El servidor estaba en reposo y está despertando; puede tardar unos segundos.');
  }, AVISO_DESPERTAR_MS);
  try {
    const respuesta = await buscarDireccion(baseDeLaApi(estado.config), texto);
    if (propio !== turno) return;
    mostrarAtribucion(respuesta.atribucion);
    if (respuesta.resultados.length === 0) {
      estadoDeBusqueda(`${respuesta.mensaje ?? 'No encontramos esa dirección en Bogotá.'} También puedes tocar el mapa para marcar el ${NOMBRE[estado.activo]}.`, true);
    } else if (respuesta.resultados.length === 1) {
      await elegir(respuesta.resultados[0]);
    } else {
      estadoDeBusqueda(`Encontramos ${respuesta.resultados.length} opciones. Elige la correcta:`);
      mostrarOpciones(respuesta.resultados);
      $('opciones').querySelector('.opcion')?.focus();
    }
  } catch (error) {
    if (propio !== turno) return;
    const texto = error instanceof ErrorDeBusqueda ? error.message : 'No pudimos buscar la dirección.';
    const espera = error.reintentarEn ? ` Intenta de nuevo en ${error.reintentarEn} s.` : '';
    const mapa = error.servicioCaido ? ` Mientras tanto, toca el mapa para marcar el ${NOMBRE[estado.activo]}.` : '';
    estadoDeBusqueda(`${texto}${espera}${mapa}`, true);
    if (error.reintentarEn) {
      bloqueada = true;
      setTimeout(() => { bloqueada = false; ocupado(false); }, error.reintentarEn * 1000);
    }
  } finally {
    clearTimeout(aviso);
    if (propio === turno && !bloqueada) ocupado(false);
  }
}

export function conectarBusqueda() {
  $('busqueda').addEventListener('submit', buscar);
  $('opciones').addEventListener('click', (evento) => {
    const boton = evento.target.closest('.opcion');
    if (boton) elegir(resultados[Number(boton.dataset.indice)]);
  });
}
