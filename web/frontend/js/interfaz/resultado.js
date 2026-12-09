// Comparación de rutas (HU_06, HU_07, HU_08): tarjetas, avisos y dibujo en el mapa.
import { minutosDeCaminata } from '../dominio/rutas.js';
import { estado, franjaActual, servicios } from '../estado.js';
import { $, escapar } from './dom.js';
import { mesCorto, metros, minutos, numero, porcentaje, riesgoEnPalabras, textoFranja } from './formato.js';
import { espacioDeLaLeyenda } from './leyenda.js';
import { guia } from './mensajes.js';
import { abrirPanel } from './panel.js';
import { abrirSeccion, resumirSeccion } from './secciones.js';

export function borrarRutas() {
  estado.resultado = null;
  servicios.mapa.limpiarRutas();
  $('bloque-rutas').hidden = true;
  $('leyenda-rutas').hidden = true;
}

/** `principal` es la única cifra grande de la comparación: el % de riesgo evitado (solo en la ruta de menor exposición). */
function tarjeta(clase, nombre, ruta, extra = '', principal = null) {
  const kmh = estado.config.velocidad_peatonal_kmh;
  const medio = ruta.distancia > 0 ? ruta.riesgo / ruta.distancia : 0;
  return `
    <article class="tarjeta tarjeta-${clase}">
      <h3><span class="muestra muestra-${clase}" aria-hidden="true"></span>${nombre}</h3>
      <dl class="cifras">
        ${principal ? `<div class="cifra-principal"><dt>${principal.rotulo}</dt><dd>${principal.valor}</dd></div>` : ''}
        <div><dt>Exposición</dt><dd>${numero.format(Math.round(ruta.riesgo))}</dd></div>
        <div><dt>Distancia</dt><dd>${metros(ruta.distancia)}</dd></div>
        <div><dt>Tiempo</dt><dd>${minutos(minutosDeCaminata(ruta.distancia, kmh))}</dd></div>
      </dl>
      ${extra}
      <p class="detalle">Riesgo medio del recorrido: ${riesgoEnPalabras(medio)}.</p>
    </article>`;
}

function aviso(titular, texto, favorable = false) {
  const trazo = favorable ? '<path d="M8 12.5l2.7 2.7L16 9.5"/>' : '<path d="M12 7.5v5.5M12 16.5v.01"/>';
  return `<div class="aviso${favorable ? ' favorable' : ''}"><span class="circulo" aria-hidden="true"><svg class="icono" viewBox="0 0 24 24" focusable="false"><circle cx="12" cy="12" r="9"/>${trazo}</svg></span>
    <p><strong>${escapar(titular)}</strong> ${escapar(texto)}</p></div>`;
}

export function mostrarResultado() {
  const { corta, alternativa, comparacion, tiempo } = estado.resultado;
  const { config, periodo } = estado;
  const { mapa } = servicios;
  const kmh = config.velocidad_peatonal_kmh;
  const hayAlternativa = comparacion.estado === 'alternativa';
  let html = '';
  let resumen = '';

  if (comparacion.estado === 'excede') {
    html += aviso('Solo se muestra la ruta más corta.', `La ruta de menor exposición sería ${porcentaje(comparacion.distanciaExtra)} más larga
      y supera el tope de ${porcentaje(config.tope_distancia)} de distancia extra.`);
    resumen = 'Solo se muestra la ruta más corta: la de menor exposición supera el tope de distancia.';
  } else if (comparacion.estado === 'igual') {
    html += comparacion.sinRiesgo
      ? aviso('Sin hurtos registrados en la ruta más corta.', 'No hay registros en los sectores por los que pasa, así que no se calcula el riesgo evitado. Eso no significa que sea segura.')
      : aviso('La ruta más corta ya es la de menor exposición.', 'No encontramos otra ruta con menos riesgo relativo.', true);
    resumen = comparacion.sinRiesgo ? 'Sin hurtos registrados en la ruta más corta.' : 'La ruta más corta ya es la de menor exposición.';
  }

  html += tarjeta('corta', 'Ruta más corta', corta);
  if (hayAlternativa) {
    const metrosExtra = alternativa.distancia - corta.distancia;
    const minutosExtra = minutosDeCaminata(metrosExtra, kmh);
    const ventajas = `
      <p class="ventajas">
        <span class="ventaja costo">${porcentaje(comparacion.distanciaExtra)} más de distancia (${metros(metrosExtra)}, ${minutos(minutosExtra)})</span>
      </p>`;
    html += tarjeta('alternativa', 'Ruta de menor exposición', alternativa, ventajas,
      { rotulo: 'Riesgo evitado', valor: porcentaje(comparacion.riesgoEvitado) });
    resumen = `Menor exposición: evita ${porcentaje(comparacion.riesgoEvitado)} del riesgo con ${porcentaje(comparacion.distanciaExtra)} más de distancia.`;
  }
  html += `<p class="calculo">Calculado en ${numero.format(tiempo)} ms con los registros de ${mesCorto(periodo.desde)} a ${mesCorto(periodo.hasta)}, franja ${escapar(textoFranja(franjaActual()))}.
    La exposición R(P) suma los metros de cada tramo multiplicados por su riesgo relativo: a menor valor, menos exposición.</p>`;

  $('rutas').innerHTML = html;
  resumirSeccion('rutas', hayAlternativa ? `Evita ${porcentaje(comparacion.riesgoEvitado)} del riesgo`
    : comparacion.estado === 'excede' ? 'Solo la ruta más corta'
      : comparacion.sinRiesgo ? 'Sin hurtos registrados' : 'La más corta ya es la de menor exposición');
  $('bloque-rutas').hidden = false;
  abrirSeccion('rutas', true); // un resultado nuevo siempre se muestra
  $('leyenda-rutas').hidden = false;
  $('leyenda-alternativa').hidden = !hayAlternativa;
  guia(resumen);
  abrirPanel(true);
  // En pantallas angostas el panel abierto reduce el mapa: se espera a que tome su tamaño antes de encuadrar.
  requestAnimationFrame(() => requestAnimationFrame(() => {
    mapa.redimensionar();
    mapa.dibujarRutas(corta, hayAlternativa ? alternativa : null, espacioDeLaLeyenda());
    $('bloque-rutas').scrollIntoView({ block: 'nearest' });
  }));
}
