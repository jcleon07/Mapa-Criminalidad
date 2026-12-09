// Sección «Tu trayecto a pie» (HU_04): punto activo, puntos fijados y zona con calles cargadas.
import { bordeDeCobertura } from '../dominio/rutas.js';
import { estado, servicios } from '../estado.js';
import { $ } from './dom.js';
import { riesgoEnPalabras, titulo } from './formato.js';
import { resumirSeccion } from './secciones.js';

export function elegirActivo(tipo) {
  estado.activo = tipo;
  $('elegir-origen').setAttribute('aria-pressed', String(tipo === 'origen'));
  $('elegir-destino').setAttribute('aria-pressed', String(tipo === 'destino'));
  $('rotulo-direccion').textContent = `Buscar el ${tipo} por dirección o lugar`;
}

export function mostrarPuntos() {
  const { mapa } = servicios;
  for (const tipo of ['origen', 'destino']) {
    const punto = estado.puntos[tipo];
    $(`estado-${tipo}`).textContent = punto
      ? `Fijado en ${titulo(estado.sectores[punto.sector].n)} · riesgo ${riesgoEnPalabras(estado.riesgo.R[punto.sector])}`
      : 'Sin fijar';
    if (punto) mapa.ponerPunto(tipo, punto.lat, punto.lon);
    else mapa.quitarPunto(tipo);
  }
  const { origen, destino } = estado.puntos;
  resumirSeccion('trayecto', origen && destino ? 'Origen y destino fijados' : origen ? 'Origen fijado' : destino ? 'Destino fijado' : 'Sin puntos fijados');
  $('borrar').disabled = !(origen || destino);
  $('invertir').disabled = !(origen && destino);
}

/** Si la red de calles no cubre toda la ciudad, se dibuja el borde de la zona cubierta. */
export function mostrarCoberturaParcial() {
  const { indice } = estado.red;
  const paso = indice.celda_grados;
  const cubiertos = estado.sectores.filter((s) => indice.celdas[`${Math.floor(s.y / paso)}_${Math.floor(s.x / paso)}`]).length;
  if (cubiertos >= estado.sectores.length * 0.97) return;
  servicios.mapa.mostrarCobertura(bordeDeCobertura(indice));
  $('leyenda-cobertura').hidden = false;
}
