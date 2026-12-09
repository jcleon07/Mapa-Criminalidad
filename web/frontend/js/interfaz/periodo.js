// Periodo y franja (HU_13): selectores de mes y año, franjas, valores por defecto y total de hurtos.
import { franjaDeMinuto } from '../dominio/riesgo.js';
import { estado, franjaActual } from '../estado.js';
import { $, escapar } from './dom.js';
import { MESES, mesCorto, mesLargo, numero, textoFranja, titulo } from './formato.js';
import { resumirSeccion } from './secciones.js';

export function llenarPeriodo() {
  const { meses } = estado.hurtos;
  const anios = [...new Set(meses.map((m) => m.slice(0, 4)))];
  for (const extremo of ['desde', 'hasta']) {
    $(`${extremo}-mes`).innerHTML = MESES.map((nombre, i) => `<option value="${String(i + 1).padStart(2, '0')}">${titulo(nombre)}</option>`).join('');
    $(`${extremo}-anio`).innerHTML = anios.map((anio) => `<option>${anio}</option>`).join('');
  }
  $('franjas').innerHTML = estado.config.franjas.map((f) => `
    <input type="radio" name="franja" id="franja-${escapar(f.id)}" value="${escapar(f.id)}">
    <label for="franja-${escapar(f.id)}">${escapar(f.nombre)}<small>${escapar(f.desde)} a ${escapar(f.hasta)}</small></label>`).join('');
}

export function mostrarPeriodo() {
  for (const extremo of ['desde', 'hasta']) {
    $(`${extremo}-mes`).value = estado.periodo[extremo].slice(5);
    $(`${extremo}-anio`).value = estado.periodo[extremo].slice(0, 4);
  }
  for (const radio of document.querySelectorAll('input[name="franja"]')) radio.checked = radio.value === estado.franja;
}

/** Por defecto: los 12 meses más recientes de la base y la franja de la hora actual en Bogotá. */
export function periodoPorDefecto() {
  const { meses } = estado.hurtos;
  const { config } = estado;
  estado.periodo = { desde: meses[Math.max(0, meses.length - config.meses_por_defecto)], hasta: meses[meses.length - 1] };
  const partes = new Intl.DateTimeFormat('en-GB', { timeZone: config.zona_horaria, hour: '2-digit', minute: '2-digit', hourCycle: 'h23' }).formatToParts(new Date());
  const valor = (tipo) => Number(partes.find((p) => p.type === tipo).value);
  estado.franja = franjaDeMinuto(valor('hour') * 60 + valor('minute'), config.franjas);
  estado.porDefecto = { ...estado.periodo, franja: estado.franja };
}

function leerPeriodo(cambiado) {
  const { meses } = estado.hurtos;
  const acotar = (clave) => (clave < meses[0] ? meses[0] : clave > meses[meses.length - 1] ? meses[meses.length - 1] : clave);
  let desde = acotar(`${$('desde-anio').value}-${$('desde-mes').value}`);
  let hasta = acotar(`${$('hasta-anio').value}-${$('hasta-mes').value}`);
  if (desde > hasta) {
    if (cambiado === 'desde') hasta = desde;
    else desde = hasta;
  }
  estado.periodo = { desde, hasta };
  estado.franja = document.querySelector('input[name="franja"]:checked')?.value ?? estado.franja;
  mostrarPeriodo();
}

/** Conecta los selectores; `alCambiar` recalcula el riesgo con lo elegido. */
export function conectarPeriodo(alCambiar) {
  for (const extremo of ['desde', 'hasta']) {
    for (const parte of ['mes', 'anio']) {
      $(`${extremo}-${parte}`).addEventListener('change', () => {
        leerPeriodo(extremo);
        alCambiar();
      });
    }
  }
  $('restablecer').addEventListener('click', () => {
    const { porDefecto } = estado;
    estado.periodo = { desde: porDefecto.desde, hasta: porDefecto.hasta };
    estado.franja = porDefecto.franja;
    mostrarPeriodo();
    alCambiar();
  });
  $('franjas').addEventListener('change', () => {
    leerPeriodo('franja');
    alCambiar();
  });
}

/** Total de hurtos del periodo, resumen de la sección y estado del botón «Restablecer». */
export function mostrarResumenDelPeriodo() {
  const { periodo, franja, porDefecto } = estado;
  const { totalRegistrado, casosCiudad } = estado.riesgo;
  $('total-hurtos').innerHTML = `<strong class="cifra-grande">${numero.format(totalRegistrado)}</strong>
    <span>hurtos a personas registrados entre ${mesLargo(periodo.desde)} y ${mesLargo(periodo.hasta)},
    franja ${escapar(textoFranja(franjaActual()))}. De ellos, ${numero.format(Math.round(casosCiudad))} están ubicados en un sector del mapa.</span>`;
  resumirSeccion('datos', `${mesCorto(periodo.desde)} – ${mesCorto(periodo.hasta)} · ${franjaActual()?.nombre ?? ''}`);
  $('restablecer').disabled = periodo.desde === porDefecto.desde && periodo.hasta === porDefecto.hasta && franja === porDefecto.franja;
}
