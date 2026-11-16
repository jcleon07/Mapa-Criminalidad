// Interfaz de Ruta Segura Bogotá: une el mapa, los datos, el cálculo de riesgo y el de rutas.
// Cada módulo es independiente (RNF_09): datos.js, riesgo.js, rutas.js, mapa.js y registro.js.

import { cargarBase, cargarConfig, Red } from './datos.js';
import { IndiceDeSectores, distancia } from './geo.js';
import { cargarLeaflet, Mapa } from './mapa.js';
import { LimiteDeConsultas, RegistroAnonimo } from './registro.js';
import { calcularRiesgo, etiquetaDeRiesgo, franjaDeMinuto } from './riesgo.js';
import { ajustarPunto, bordeDeCobertura, calcularRuta, celdasDelCorredor, compararRutas, construirGrafo, minutosDeCaminata, pesosDeTramos } from './rutas.js';

const $ = (id) => document.getElementById(id);
const MESES = ['enero', 'febrero', 'marzo', 'abril', 'mayo', 'junio', 'julio', 'agosto', 'septiembre', 'octubre', 'noviembre', 'diciembre'];
const numero = new Intl.NumberFormat('es-CO', { maximumFractionDigits: 0 });
const decimal = new Intl.NumberFormat('es-CO', { minimumFractionDigits: 1, maximumFractionDigits: 1 });
const NOMBRE = { origen: 'origen', destino: 'destino' };

const estado = {
  config: null,
  sectores: null,   // lista de sectores urbanos
  descarga: null,   // datos/sectores.json completo (fuente y fecha de descarga)
  hurtos: null,
  indice: null,     // IndiceDeSectores
  red: null,        // Red peatonal (o null si no se pudo cargar)
  riesgo: null,     // resultado de calcularRiesgo para el periodo y la franja elegidos
  periodo: { desde: '', hasta: '' },
  franja: '',
  activo: 'origen',
  puntos: { origen: null, destino: null },
  resultado: null,
  turno: 0,         // descarta respuestas de consultas anteriores
  grafos: new Map(),
};
let mapa = null;
let limite = null;
let registro = null;

// ---------------------------------------------------------------- formato

const escapar = (texto) => String(texto).replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
const mesLargo = (clave) => `${MESES[Number(clave.slice(5)) - 1]} de ${clave.slice(0, 4)}`;
const mesCorto = (clave) => `${MESES[Number(clave.slice(5)) - 1].slice(0, 3)} ${clave.slice(0, 4)}`;
const metros = (m) => (m < 1000 ? `${numero.format(Math.round(m / 10) * 10)} m` : `${decimal.format(m / 1000)} km`);
const minutos = (m) => `${numero.format(Math.max(1, Math.round(m)))} min`;
const porcentaje = (fraccion) => `${numero.format(Math.round(fraccion * 100))} %`;
const titulo = (texto) => texto.toLowerCase().replace(/(^|\s)\S/g, (letra) => letra.toUpperCase());

// ---------------------------------------------------------------- secciones plegables (RITE, ronda 2)
// Cada sección del panel se pliega con su título. Plegada muestra un resumen de su estado, para que
// la información siga a la vista sin ocupar espacio. La elección de la persona se recuerda.
const SECCIONES_GUARDADAS = 'ruta-segura:secciones';
const SECCIONES_POR_DEFECTO = { trayecto: true, rutas: true, datos: false, calor: false };
let seccionesGuardadas = {};

function abrirSeccion(nombre, abierta, { guardar = false } = {}) {
  const seccion = document.querySelector(`.bloque[data-seccion="${nombre}"]`);
  if (!seccion) return;
  seccion.dataset.abierto = String(abierta);
  seccion.querySelector('.bloque-boton').setAttribute('aria-expanded', String(abierta));
  seccion.querySelector('.bloque-cuerpo').inert = !abierta; // plegada, el teclado no entra en ella
  if (!guardar) return;
  seccionesGuardadas[nombre] = abierta;
  try { localStorage.setItem(SECCIONES_GUARDADAS, JSON.stringify(seccionesGuardadas)); } catch { /* sin almacenamiento */ }
}

function resumirSeccion(nombre, texto) {
  const resumen = $(`r-${nombre}`);
  if (resumen) resumen.textContent = texto;
}

function conectarSecciones() {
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

function franjaActual() {
  return estado.config.franjas.find((f) => f.id === estado.franja);
}

function textoFranja(franja) {
  return `${franja.nombre.toLowerCase()} (${franja.desde} a ${franja.hasta})`;
}

// ---------------------------------------------------------------- mensajes y guía

/** Mensaje de estado del panel. `paso` (1 o 2) muestra en qué paso va la persona. */
function guia(texto, paso = 0) {
  $('guia').innerHTML = paso ? `<span class="guia-paso">Paso ${paso} de 2</span> ${escapar(texto)}` : escapar(texto);
}

/** «2,1 veces el promedio · por encima del promedio» */
function riesgoEnPalabras(R) {
  if (!(R > 0)) return etiquetaDeRiesgo(R);
  const veces = R < 0.1 ? 'menos de 0,1 veces el promedio' : `${decimal.format(R)} veces el promedio`;
  return `${veces} (${etiquetaDeRiesgo(R)})`;
}

function mensaje(titular, accion) {
  const caja = $('mensaje');
  if (!titular) {
    caja.hidden = true;
    caja.textContent = '';
    return;
  }
  caja.innerHTML = `<p><strong>${escapar(titular)}</strong>${escapar(accion)}</p>`;
  caja.hidden = false;
  abrirSeccion('trayecto', true); // un error siempre queda a la vista
  abrirPanel(true);
}

function cargando(texto, esError = false) {
  const caja = $('carga');
  caja.hidden = !texto;
  caja.textContent = texto || '';
  caja.classList.toggle('error', esError);
}

function actualizarGuia() {
  const { origen, destino } = estado.puntos;
  if (!origen) guia('Toca el mapa para fijar el origen (A).', 1);
  else if (!destino) guia('Toca el mapa para fijar el destino (B).', 2);
}

// ---------------------------------------------------------------- panel, leyenda y diálogo

function abrirPanel(abierto) {
  const panel = $('panel');
  if (panel.dataset.abierto === String(abierto)) return;
  panel.dataset.abierto = String(abierto);
  $('asa').setAttribute('aria-expanded', String(abierto));
  requestAnimationFrame(() => mapa?.redimensionar());
}

// Panel lateral plegable en pantallas anchas. La preferencia se recuerda en este navegador.
const PANEL_GUARDADO = 'ruta-segura:panel';
const pantallaAncha = () => !window.matchMedia('(max-width: 860px)').matches;

function plegarPanel(plegado, { enfocar = true } = {}) {
  const app = $('app');
  const antes = app.dataset.panel === 'plegado';
  app.dataset.panel = plegado ? 'plegado' : 'abierto';
  for (const id of ['plegar', 'desplegar']) $(id).setAttribute('aria-expanded', String(!plegado));
  $('desplegar').hidden = !plegado;
  try { localStorage.setItem(PANEL_GUARDADO, app.dataset.panel); } catch { /* sin almacenamiento: no pasa nada */ }
  if (enfocar) (plegado ? $('desplegar') : $('plegar')).focus();
  if (antes === plegado) return;
  // Leaflet necesita recalcular su tamaño cuando la columna del panel termina de abrirse o cerrarse.
  let hecho = false;
  const ajustar = () => { if (!hecho) { hecho = true; mapa?.redimensionar(); } };
  app.addEventListener('transitionend', (evento) => { if (evento.target === app) ajustar(); }, { once: true });
  setTimeout(ajustar, 300);
}

function conectarPanel() {
  let guardado = null;
  try { guardado = localStorage.getItem(PANEL_GUARDADO); } catch { /* sin almacenamiento */ }
  if (guardado === 'plegado' && pantallaAncha()) plegarPanel(true, { enfocar: false });
  $('plegar').addEventListener('click', () => plegarPanel(true));
  $('desplegar').addEventListener('click', () => plegarPanel(false));
  document.addEventListener('keydown', (evento) => {
    // En teclados en español «[» se escribe con AltGr, que llega como Ctrl+Alt: solo se descarta Ctrl o Meta sin Alt.
    const atajoAjeno = evento.metaKey || (evento.ctrlKey && !evento.altKey);
    if (evento.key !== '[' || atajoAjeno || !pantallaAncha()) return;
    if (evento.target.closest?.('input, select, textarea, dialog[open]')) return;
    evento.preventDefault();
    plegarPanel($('app').dataset.panel !== 'plegado');
  });
}

// Tema claro u oscuro. El script del <head> ya lo aplicó antes de pintar; aquí se conecta el botón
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

function conectarTema() {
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

function alternarLeyenda(abierta) {
  $('leyenda-boton').setAttribute('aria-expanded', String(abierta));
  $('leyenda-cuerpo').hidden = !abierta;
}

/** Espacio que ocupa la leyenda abierta sobre el mapa, para encuadrar las rutas sin taparlas. */
function espacioDeLaLeyenda() {
  if ($('leyenda-cuerpo').hidden) return {};
  const leyenda = $('leyenda').getBoundingClientRect();
  const zona = $('zona-mapa').getBoundingClientRect();
  if (leyenda.width > zona.width * 0.6) return {};
  return leyenda.left - zona.left < zona.right - leyenda.right
    ? { izquierda: leyenda.right - zona.left }
    : { derecha: zona.right - leyenda.left };
}

function actualizarLeyenda() {
  const { riesgo, hurtos, periodo } = estado;
  $('escala-alto').textContent = riesgo.referencia > 0 ? `Alto (R de ${decimal.format(riesgo.referencia)} o más)` : 'Alto';
  $('leyenda-fuente').textContent = `Fuente: ${hurtos.fuente}. ${hurtos.delito}. R = 1 es el promedio de la ciudad.`;
  $('leyenda-periodo').textContent = `Periodo: ${mesCorto(periodo.desde)} a ${mesCorto(periodo.hasta)}. Franja: ${textoFranja(franjaActual())}.`;
}

function llenarAcerca() {
  const { hurtos, descarga, red, config } = estado;
  const r = hurtos.resumen;
  const franjas = config.franjas.map(textoFranja).join(' y ');
  const medianoche = r.casos_validos > 0 ? r.casos_a_las_00_00 / r.casos_validos : 0;
  $('acerca-cuerpo').innerHTML = `
    <h3>Fuente de los registros</h3>
    <dl class="ficha-datos">
      <dt>Fuente</dt><dd>${escapar(hurtos.fuente)}</dd>
      <dt>Tipo de delito</dt><dd>${escapar(hurtos.delito)}</dd>
      <dt>Primer mes con registros</dt><dd>${mesLargo(hurtos.primer_mes)}</dd>
      <dt>Último mes con registros</dt><dd>${mesLargo(hurtos.ultimo_mes)}</dd>
      <dt>Fecha de carga</dt><dd>${escapar(hurtos.fecha_carga)}</dd>
    </dl>
    ${hurtos.nota_fuente ? `<p class="destacado">Nota de la fuente: ${escapar(hurtos.nota_fuente)}</p>` : ''}

    <h3>Qué tan completos son</h3>
    <p><strong>${decimal.format(r.porcentaje_emparejado)} % de los casos</strong> (${numero.format(r.casos_emparejados)} de ${numero.format(r.casos_validos)})
      se pudo emparejar con un sector catastral, porque la base registra el barrio por su nombre y no todos los nombres coinciden con un sector.</p>
    <p>Los ${numero.format(r.casos_sin_emparejar)} casos no emparejados <strong>no aparecen en el mapa ni en el cálculo de rutas</strong>.
      Además se excluyeron ${numero.format(r.excluidos_sin_fecha_hora_o_barrio.casos)} casos que no traían fecha, hora o barrio.</p>
    <p>Solo se cuentan hurtos denunciados: muchos hurtos no se denuncian y no están en estas cifras.</p>

    <h3>Qué es el riesgo relativo</h3>
    <p>El riesgo relativo (R) compara los hurtos registrados por metro cuadrado en un sector con el promedio de toda la ciudad
      para el periodo y la franja que elijas. <strong>R = 1 es el promedio de Bogotá</strong>; R = 2 es el doble del promedio y R = 0,5 la mitad.</p>
    <p>En el panel, R se describe así: <em>por debajo del promedio</em> (menos de 2/3), <em>cerca del promedio</em> (de 2/3 a 1,5),
      <em>por encima del promedio</em> (de 1,5 a 3) y <em>muy por encima del promedio</em> (más de 3 veces).</p>
    <p class="destacado">Un sector sin casos registrados <strong>no es necesariamente seguro</strong>: puede tener hurtos sin denunciar
      o registrados con un nombre de barrio que no se pudo emparejar.</p>
    <p>El riesgo de una ruta, R(P), suma los metros de cada tramo multiplicados por el R del sector por el que pasa.
      Es una aproximación para comparar rutas, no una garantía de seguridad.</p>

    <h3>Vigencia</h3>
    <p>Los datos llegan hasta <strong>${mesLargo(hurtos.ultimo_mes)}</strong> y <strong>no describen la situación actual</strong>.
      Las franjas son ${escapar(franjas)}, según la hora de cada registro.
      ${medianoche > 0.03 ? `El ${porcentaje(medianoche)} de los casos figura exactamente a las 00:00, lo que puede corresponder a registros sin hora conocida.` : ''}</p>

    <h3>Fuentes y condiciones de uso</h3>
    <ul>
      <li>Mapa base y red de calles: © <a href="https://www.openstreetmap.org/copyright" target="_blank" rel="noopener">OpenStreetMap contributors</a>, licencia ODbL${red?.indice.fecha_osm ? ` (datos del ${escapar(red.indice.fecha_osm.slice(0, 10))})` : ''}.</li>
      <li>Sectores catastrales y localidades: Unidad Administrativa Especial de Catastro Distrital (UAECD), Datos Abiertos Bogotá, licencia Creative Commons Atribución 4.0${descarga.descargado ? ` (descargados el ${escapar(descarga.descargado.slice(0, 10))})` : ''}.</li>
      <li>Hurto a personas: DIJIN, Policía Nacional de Colombia. Cifras sujetas a variación.</li>
    </ul>

    <h3>Privacidad</h3>
    <p>Esta aplicación <strong>no guarda tu origen ni tu destino</strong> y no pide registro. De cada consulta solo queda un registro anónimo
      con el periodo, la franja, la distancia y el riesgo de las rutas y el tiempo de cálculo, sin coordenadas, direcciones ni dirección IP.</p>`;
}

// ---------------------------------------------------------------- periodo y franja (HU_13)

function llenarPeriodo() {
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

function mostrarPeriodo() {
  for (const extremo of ['desde', 'hasta']) {
    $(`${extremo}-mes`).value = estado.periodo[extremo].slice(5);
    $(`${extremo}-anio`).value = estado.periodo[extremo].slice(0, 4);
  }
  for (const radio of document.querySelectorAll('input[name="franja"]')) radio.checked = radio.value === estado.franja;
}

/** Por defecto: los 12 meses más recientes de la base y la franja de la hora actual en Bogotá. */
function periodoPorDefecto() {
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

/** Recalcula R con el periodo y la franja elegidos; el mapa y las rutas usan siempre el mismo (HU_13). */
function aplicarPeriodo() {
  const { config, sectores, hurtos, periodo, franja } = estado;
  estado.riesgo = calcularRiesgo(sectores, hurtos, { ...periodo, franja, percentilReferencia: config.percentil_referencia });
  mapa.actualizarCalor(sectores, estado.riesgo);
  actualizarLeyenda();
  const { totalRegistrado, casosCiudad } = estado.riesgo;
  $('total-hurtos').innerHTML = `<strong class="cifra-grande">${numero.format(totalRegistrado)}</strong>
    <span>hurtos a personas registrados entre ${mesLargo(periodo.desde)} y ${mesLargo(periodo.hasta)},
    franja ${escapar(textoFranja(franjaActual()))}. De ellos, ${numero.format(Math.round(casosCiudad))} están ubicados en un sector del mapa.</span>`;
  resumirSeccion('datos', `${mesCorto(periodo.desde)} – ${mesCorto(periodo.hasta)} · ${franjaActual()?.nombre ?? ''}`);
  const { porDefecto } = estado;
  $('restablecer').disabled = periodo.desde === porDefecto.desde && periodo.hasta === porDefecto.hasta && franja === porDefecto.franja;
  if (estado.puntos.origen || estado.puntos.destino) mostrarPuntos();
  if (estado.puntos.origen && estado.puntos.destino) calcular();
}

// ---------------------------------------------------------------- origen y destino (HU_04, HU_09)

function elegirActivo(tipo) {
  estado.activo = tipo;
  $('elegir-origen').setAttribute('aria-pressed', String(tipo === 'origen'));
  $('elegir-destino').setAttribute('aria-pressed', String(tipo === 'destino'));
}

function mostrarPuntos() {
  for (const tipo of ['origen', 'destino']) {
    const punto = estado.puntos[tipo];
    $(`estado-${tipo}`).textContent = punto
      ? `Fijado en ${titulo(estado.sectores[punto.sector].n)} · riesgo ${riesgoEnPalabras(estado.riesgo.R[punto.sector])}`
      : 'Sin fijar';
    if (punto) mapa.ponerPunto(tipo, punto.lat, punto.lon);
    else mapa.quitarPunto(tipo);
  }
  const alguno = Boolean(estado.puntos.origen || estado.puntos.destino);
  const { origen, destino } = estado.puntos;
  resumirSeccion('trayecto', origen && destino ? 'Origen y destino fijados' : origen ? 'Origen fijado' : destino ? 'Destino fijado' : 'Sin puntos fijados');
  $('borrar').disabled = !alguno;
  $('invertir').disabled = !(estado.puntos.origen && estado.puntos.destino);
}

async function grafoPara(claves) {
  const llave = [...claves].sort().join('|');
  if (!estado.grafos.has(llave)) {
    const celdas = await estado.red.celdas(claves);
    if (estado.grafos.size >= 4) estado.grafos.delete(estado.grafos.keys().next().value);
    estado.grafos.set(llave, construirGrafo(celdas));
  }
  return estado.grafos.get(llave);
}

function registrarError(tipo) {
  registro.guardar({ periodo_desde: estado.periodo.desde, periodo_hasta: estado.periodo.hasta, franja: estado.franja, resultado: tipo });
}

async function fijarPunto(tipo, lat, lon) {
  if (!estado.riesgo) return;
  if (!Number.isFinite(lat) || !Number.isFinite(lon) || Math.abs(lat) > 90 || Math.abs(lon) > 180) return;
  const turno = ++estado.turno;
  mensaje('');
  const { config, sectores } = estado;
  const posicion = estado.indice.sectorEn(lat, lon);
  if (posicion < 0) {
    registrarError('error_fuera_del_perimetro');
    mensaje(`Ese punto está fuera del perímetro urbano de Bogotá.`, ` Elige otro punto dentro de la ciudad para el ${NOMBRE[tipo]}.`);
    return;
  }
  if (!estado.red) {
    mensaje('No pudimos cargar la red de calles peatonales.', ' Recarga la página para intentarlo de nuevo.');
    return;
  }
  const maximo = config.distancia_ajuste_m;
  const claves = celdasDelCorredor(estado.red.indice, [{ lat, lon }], maximo + 80);
  if (!claves.length) {
    registrarError('error_zona_sin_red');
    mensaje('Este prototipo todavía no tiene calles cargadas en esa zona.', ` Elige el ${NOMBRE[tipo]} dentro de la zona marcada con línea punteada en el mapa.`);
    return;
  }
  let ajuste = null;
  cargando('Buscando la calle más cercana…');
  try {
    ajuste = ajustarPunto(await grafoPara(claves), lat, lon, maximo);
  } catch {
    cargando('');
    mensaje('No pudimos cargar las calles de esa zona.', ' Revisa tu conexión y vuelve a tocar el mapa.');
    return;
  }
  cargando('');
  if (turno !== estado.turno) return;
  if (!ajuste) {
    registrarError('error_sin_calle_cercana');
    mensaje(`No hay una calle peatonal a ${maximo} m o menos de ese punto.`, ` Toca más cerca de una calle para fijar el ${NOMBRE[tipo]}.`);
    return;
  }
  estado.puntos[tipo] = { lat: ajuste.lat, lon: ajuste.lon, sector: posicion };
  if (tipo === 'origen' && !estado.puntos.destino) elegirActivo('destino');
  mostrarPuntos();
  actualizarGuia();
  if (estado.puntos.origen && estado.puntos.destino) calcular();
}

/** Si la red de calles no cubre toda la ciudad, se dibuja el borde de la zona cubierta. */
function mostrarCoberturaParcial() {
  const { indice } = estado.red;
  const paso = indice.celda_grados;
  const cubiertos = estado.sectores.filter((s) => indice.celdas[`${Math.floor(s.y / paso)}_${Math.floor(s.x / paso)}`]).length;
  if (cubiertos >= estado.sectores.length * 0.97) return;
  mapa.mostrarCobertura(bordeDeCobertura(indice));
  $('leyenda-cobertura').hidden = false;
}

function borrarRutas() {
  estado.resultado = null;
  mapa.limpiarRutas();
  $('bloque-rutas').hidden = true;
  $('leyenda-rutas').hidden = true;
}

// ---------------------------------------------------------------- rutas (HU_06, HU_07, HU_08, HU_09)

async function calcular() {
  const { config, puntos, periodo, franja } = estado;
  const { origen, destino } = puntos;
  const turno = ++estado.turno;
  mensaje('');
  if (!limite.permitir()) {
    mensaje('Hiciste muchas consultas seguidas.', ' Espera unos segundos y vuelve a intentarlo.');
    return;
  }
  const directo = distancia(origen.lat, origen.lon, destino.lat, destino.lon);
  if (directo < 1) {
    borrarRutas();
    registrarError('error_mismo_punto');
    mensaje('El origen y el destino son el mismo punto.', ' Mueve uno de los dos: elige cuál y toca otro lugar del mapa.');
    return;
  }
  guia('Calculando rutas…');
  cargando('Calculando rutas…');
  $('panel').setAttribute('aria-busy', 'true');
  const inicio = performance.now();
  const alfa = config.alfa[config.alfa_por_defecto];
  const margen = Math.max(config.margen_corredor.minimo_m, config.margen_corredor.fraccion * directo);
  let corta = null;
  let alternativa = null;
  try {
    // Se busca primero en un corredor entre los dos puntos y, si no hay camino, en uno más ancho.
    for (const ancho of [margen, margen * 3 + 1000]) {
      const grafo = await grafoPara(celdasDelCorredor(estado.red.indice, [origen, destino], ancho));
      if (turno !== estado.turno) {
        $('panel').removeAttribute('aria-busy');
        return;
      }
      const o = ajustarPunto(grafo, origen.lat, origen.lon, config.distancia_ajuste_m);
      const d = ajustarPunto(grafo, destino.lat, destino.lon, config.distancia_ajuste_m);
      if (!o || !d) continue;
      const base = pesosDeTramos(grafo, estado.riesgo.R, 0);
      corta = calcularRuta(grafo, o, d, base.factor, base.riesgo);
      if (corta) {
        const pesos = pesosDeTramos(grafo, estado.riesgo.R, alfa);
        alternativa = calcularRuta(grafo, o, d, pesos.factor, pesos.riesgo);
        break;
      }
    }
  } catch {
    cargando('');
    $('panel').removeAttribute('aria-busy');
    actualizarGuia();
    mensaje('No pudimos cargar las calles para calcular la ruta.', ' Revisa tu conexión y vuelve a intentarlo.');
    return;
  }
  cargando('');
  $('panel').removeAttribute('aria-busy');
  const tiempo = Math.round(performance.now() - inicio);
  const base = { periodo_desde: periodo.desde, periodo_hasta: periodo.hasta, franja, nivel: config.alfa_por_defecto, tiempo_calculo_ms: tiempo };
  if (!corta || !alternativa) {
    borrarRutas();
    registro.guardar({ ...base, resultado: 'error_sin_camino' });
    guia('No hay camino peatonal entre esos puntos.');
    mensaje('No encontramos un camino peatonal entre el origen y el destino.', ' Mueve uno de los dos puntos a otra calle: elige cuál y toca el mapa.');
    return;
  }
  const comparacion = compararRutas(corta, alternativa, config.tope_distancia);
  estado.resultado = { corta, alternativa, comparacion, tiempo };
  registro.guardar({
    ...base,
    distancia_corta_m: Math.round(corta.distancia),
    riesgo_corta: Math.round(corta.riesgo),
    distancia_alternativa_m: Math.round(alternativa.distancia),
    riesgo_alternativa: Math.round(alternativa.riesgo),
    resultado: { alternativa: 'ok', igual: 'sin_alternativa', excede: 'alternativa_excede_tope' }[comparacion.estado],
  });
  mostrarResultado();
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

function mostrarResultado() {
  const { corta, alternativa, comparacion, tiempo } = estado.resultado;
  const { config, periodo } = estado;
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

// ---------------------------------------------------------------- inicio

function conectarEventos() {
  $('elegir-origen').addEventListener('click', () => elegirActivo('origen'));
  $('elegir-destino').addEventListener('click', () => elegirActivo('destino'));
  const centro = $('usar-centro');
  centro.addEventListener('click', () => {
    const { lat, lon } = mapa.centro();
    fijarPunto(estado.activo, lat, lon);
  });
  for (const evento of ['focus', 'mouseenter']) centro.addEventListener(evento, () => $('zona-mapa').classList.add('con-mira'));
  for (const evento of ['blur', 'mouseleave']) centro.addEventListener(evento, () => $('zona-mapa').classList.remove('con-mira'));
  $('invertir').addEventListener('click', () => {
    const { origen, destino } = estado.puntos;
    estado.puntos = { origen: destino, destino: origen };
    mostrarPuntos();
    calcular();
  });
  $('borrar').addEventListener('click', () => {
    estado.turno++;
    estado.puntos = { origen: null, destino: null };
    elegirActivo('origen');
    mensaje('');
    borrarRutas();
    mostrarPuntos();
    actualizarGuia();
  });
  for (const extremo of ['desde', 'hasta']) {
    for (const parte of ['mes', 'anio']) {
      $(`${extremo}-${parte}`).addEventListener('change', () => {
        leerPeriodo(extremo);
        aplicarPeriodo();
      });
    }
  }
  $('restablecer').addEventListener('click', () => {
    const { porDefecto } = estado;
    estado.periodo = { desde: porDefecto.desde, hasta: porDefecto.hasta };
    estado.franja = porDefecto.franja;
    mostrarPeriodo();
    aplicarPeriodo();
  });
  $('franjas').addEventListener('change', () => {
    leerPeriodo('franja');
    aplicarPeriodo();
  });
  $('ver-calor').addEventListener('change', (evento) => {
    mapa.mostrarCalor(evento.target.checked);
    resumirSeccion('calor', evento.target.checked ? 'Visible' : 'Oculto');
    $('leyenda-calor').hidden = !evento.target.checked;
  });
  $('asa').addEventListener('click', () => abrirPanel($('panel').dataset.abierto !== 'true'));
  $('leyenda-boton').addEventListener('click', () => alternarLeyenda($('leyenda-boton').getAttribute('aria-expanded') !== 'true'));
  const acerca = $('acerca');
  for (const id of ['abrir-acerca', 'abrir-acerca-2']) {
    $(id).addEventListener('click', () => acerca.showModal());
  }
  $('cerrar-acerca').addEventListener('click', () => acerca.close());
  acerca.addEventListener('click', (evento) => {
    if (evento.target === acerca) acerca.close(); // clic en el fondo
  });
  window.addEventListener('resize', () => mapa.redimensionar());
}

// La cruz del centro y el anillo de foco del mapa son ayudas de teclado. Se recuerda si la última
// interacción fue con puntero o con teclado para no mostrarlas tras un clic (RITE, ronda 1: con clic
// derecho el navegador enfocaba el mapa y aparecía la cruz).
function seguirModoDeEntrada() {
  const raiz = document.documentElement;
  document.addEventListener('pointerdown', () => { raiz.dataset.entrada = 'puntero'; }, true);
  document.addEventListener('keydown', (evento) => {
    if (!evento.ctrlKey && !evento.metaKey) raiz.dataset.entrada = 'teclado';
  }, true);
}

async function iniciar() {
  seguirModoDeEntrada();
  conectarTema();
  conectarPanel();
  conectarSecciones();
  let L;
  try {
    estado.config = await cargarConfig();
    L = await cargarLeaflet();
  } catch {
    cargando('No pudimos cargar el mapa. Revisa tu conexión a internet y recarga la página.', true);
    guia('No se pudo cargar el mapa.');
    return;
  }
  const { config } = estado;
  limite = new LimiteDeConsultas(config.limite_solicitudes_por_minuto);
  registro = new RegistroAnonimo(limite);
  mapa = new Mapa(L, $('mapa'), config, {
    alClic: (lat, lon) => fijarPunto(estado.activo, lat, lon),
    alFijarEnCentro: (tipo) => {
      const { lat, lon } = mapa.centro();
      fijarPunto(tipo ?? estado.activo, lat, lon);
    },
    alFallarTeselas: () => cargando('El mapa de fondo no está cargando. Puedes seguir usando el mapa de calor y las rutas.', true),
  });
  if (window.matchMedia('(max-width: 860px)').matches) alternarLeyenda(false);

  try {
    const base = await cargarBase();
    estado.sectores = base.sectores.sectores;
    estado.descarga = base.sectores;
    estado.hurtos = base.hurtos;
  } catch {
    cargando('Faltan los datos del prototipo. Ejecuta "python iniciar.py" en la carpeta del proyecto y recarga la página.', true);
    guia('Faltan los datos de riesgo.');
    return;
  }
  estado.indice = new IndiceDeSectores(estado.sectores);
  try {
    estado.red = await Red.abrir();
    mostrarCoberturaParcial();
  } catch {
    estado.red = null;
  }
  llenarPeriodo();
  periodoPorDefecto();
  mostrarPeriodo();
  conectarEventos();
  aplicarPeriodo();
  llenarAcerca();
  cargando('');
  actualizarGuia();
}

iniciar();
