// Flujo de una consulta: fijar origen y destino (HU_04, HU_09), calcular rutas (HU_06 a HU_08)
// y recalcular el riesgo al cambiar el periodo (HU_13). Usa el dominio para calcular y la interfaz para mostrar.
import { distancia } from './dominio/geo.js';
import { calcularRiesgo } from './dominio/riesgo.js';
import { ajustarPunto, calcularRuta, celdasDelCorredor, compararRutas, construirGrafo, pesosDeTramos } from './dominio/rutas.js';
import { estado, servicios } from './estado.js';
import { $ } from './interfaz/dom.js';
import { actualizarLeyenda } from './interfaz/leyenda.js';
import { actualizarGuia, cargando, guia, mensaje } from './interfaz/mensajes.js';
import { mostrarResumenDelPeriodo } from './interfaz/periodo.js';
import { borrarRutas, mostrarResultado } from './interfaz/resultado.js';
import { elegirActivo, mostrarPuntos } from './interfaz/trayecto.js';

const NOMBRE = { origen: 'origen', destino: 'destino' };

/** Grafo de las celdas pedidas. Se guardan los 4 últimos para no reconstruirlos. */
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
  servicios.registro.guardar({ periodo_desde: estado.periodo.desde, periodo_hasta: estado.periodo.hasta, franja: estado.franja, resultado: tipo });
}

/** Recalcula R con el periodo y la franja elegidos; el mapa y las rutas usan siempre el mismo (HU_13). */
export function aplicarPeriodo() {
  const { config, sectores, hurtos, periodo, franja } = estado;
  estado.riesgo = calcularRiesgo(sectores, hurtos, { ...periodo, franja, percentilReferencia: config.percentil_referencia });
  servicios.mapa.actualizarCalor(sectores, estado.riesgo);
  actualizarLeyenda();
  mostrarResumenDelPeriodo();
  if (estado.puntos.origen || estado.puntos.destino) mostrarPuntos();
  if (estado.puntos.origen && estado.puntos.destino) calcular();
}

export async function fijarPunto(tipo, lat, lon) {
  if (!estado.riesgo) return;
  if (!Number.isFinite(lat) || !Number.isFinite(lon) || Math.abs(lat) > 90 || Math.abs(lon) > 180) return;
  const turno = ++estado.turno;
  mensaje('');
  const { config } = estado;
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

export function invertirPuntos() {
  const { origen, destino } = estado.puntos;
  estado.puntos = { origen: destino, destino: origen };
  mostrarPuntos();
  calcular();
}

export function borrarPuntos() {
  estado.turno++;
  estado.puntos = { origen: null, destino: null };
  elegirActivo('origen');
  mensaje('');
  borrarRutas();
  mostrarPuntos();
  actualizarGuia();
}

export async function calcular() {
  const { config, puntos, periodo, franja } = estado;
  const { origen, destino } = puntos;
  const turno = ++estado.turno;
  mensaje('');
  if (!servicios.limite.permitir()) {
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
    servicios.registro.guardar({ ...base, resultado: 'error_sin_camino' });
    guia('No hay camino peatonal entre esos puntos.');
    mensaje('No encontramos un camino peatonal entre el origen y el destino.', ' Mueve uno de los dos puntos a otra calle: elige cuál y toca el mapa.');
    return;
  }
  const comparacion = compararRutas(corta, alternativa, config.tope_distancia);
  estado.resultado = { corta, alternativa, comparacion, tiempo };
  servicios.registro.guardar({
    ...base,
    distancia_corta_m: Math.round(corta.distancia),
    riesgo_corta: Math.round(corta.riesgo),
    distancia_alternativa_m: Math.round(alternativa.distancia),
    riesgo_alternativa: Math.round(alternativa.riesgo),
    resultado: { alternativa: 'ok', igual: 'sin_alternativa', excede: 'alternativa_excede_tope' }[comparacion.estado],
  });
  mostrarResultado();
}
