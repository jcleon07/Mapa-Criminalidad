// Cálculo del riesgo relativo R (glosario del Hito 1, HU_02c). Funciones puras, sin interfaz.
//
//   R de un sector = (casos del sector / área del sector) ÷ (casos de la ciudad / área de la ciudad)
//
// "Ciudad" es el conjunto de sectores catastrales urbanos; sus casos son los emparejados con
// esos sectores en el periodo y la franja elegidos. R = 1 es el promedio de la ciudad y un
// sector sin casos tiene R = 0.

/** Posiciones [i0, i1] de los meses `desde` y `hasta` ("AAAA-MM") en la lista de meses de la base. */
export function rangoDeMeses(meses, desde, hasta) {
  const i0 = meses.indexOf(desde);
  const i1 = meses.indexOf(hasta);
  if (i0 < 0 || i1 < 0) throw new RangeError('El periodo está fuera del rango de la base cargada.');
  if (i0 > i1) throw new RangeError('El mes inicial no puede ser posterior al mes final.');
  return [i0, i1];
}

function sumar(serie, i0, i1) {
  let total = 0;
  for (let i = i0; i <= i1; i++) total += serie[i];
  return total;
}

/** Percentil p (0-100) de una lista de números, con interpolación lineal. */
export function percentil(valores, p) {
  if (valores.length === 0) return 0;
  const orden = [...valores].sort((a, b) => a - b);
  const posicion = ((orden.length - 1) * p) / 100;
  const abajo = Math.floor(posicion);
  const arriba = Math.ceil(posicion);
  return orden[abajo] + (orden[arriba] - orden[abajo]) * (posicion - abajo);
}

/**
 * Calcula R de cada sector para un periodo y una franja.
 * @param sectores   lista de sectores urbanos ({ c: código, a: área en m² })
 * @param hurtos     contenido de datos/hurtos.json
 * @param consulta   { desde, hasta, franja, percentilReferencia }
 */
export function calcularRiesgo(sectores, hurtos, { desde, hasta, franja, percentilReferencia = 95 }) {
  const [i0, i1] = rangoDeMeses(hurtos.meses, desde, hasta);
  if (!hurtos.totales[franja]) throw new RangeError('La franja no existe en la base cargada.');
  const casos = new Float64Array(sectores.length);
  let casosCiudad = 0;
  let areaCiudad = 0;
  sectores.forEach((sector, i) => {
    const serie = hurtos.sectores[sector.c];
    casos[i] = serie ? sumar(serie[franja], i0, i1) : 0;
    casosCiudad += casos[i];
    areaCiudad += sector.a;
  });
  const densidadCiudad = areaCiudad > 0 ? casosCiudad / areaCiudad : 0;
  const R = new Float64Array(sectores.length);
  const positivos = [];
  let maximo = 0;
  sectores.forEach((sector, i) => {
    R[i] = densidadCiudad > 0 && sector.a > 0 ? casos[i] / sector.a / densidadCiudad : 0;
    if (R[i] > 0) positivos.push(R[i]);
    if (R[i] > maximo) maximo = R[i];
  });
  return {
    R,
    casos,
    casosCiudad,
    areaCiudad,
    densidadCiudad,
    maximo,
    // Valor de R al que corresponde el rojo más intenso (HU_03): un percentil alto de los sectores con casos.
    referencia: percentil(positivos, percentilReferencia),
    totalRegistrado: sumar(hurtos.totales[franja], i0, i1),
    desde,
    hasta,
    franja,
  };
}

/** Intensidad del halo (0 a 1) para un valor de R. Solo depende de R (HU_03). */
export function intensidad(R, referencia) {
  if (!(R > 0) || !(referencia > 0)) return 0;
  return Math.min(1, R / referencia);
}

/**
 * R de un tramo de la red (HU_02d): el del sector que contiene su punto medio; si el tramo va
 * por el límite entre dos sectores, el mayor de los dos; si no cae en ningún sector, R = 1.
 */
export function riesgoDeTramo(R, sector, vecino) {
  if (sector < 0) return 1;
  return vecino >= 0 ? Math.max(R[sector], R[vecino]) : R[sector];
}

/**
 * Descripción en palabras de un valor de R, relativa al promedio de la ciudad (R = 1).
 * Los cortes son simétricos en escala multiplicativa: de 2/3 a 1,5 veces se considera cerca del promedio.
 */
export function etiquetaDeRiesgo(R) {
  if (!(R > 0)) return 'sin hurtos registrados';
  if (R < 2 / 3) return 'por debajo del promedio';
  if (R <= 1.5) return 'cerca del promedio';
  if (R <= 3) return 'por encima del promedio';
  return 'muy por encima del promedio';
}

/** Franja que corresponde a un minuto del día (las franjas pueden cruzar la medianoche). */
export function franjaDeMinuto(minuto, franjas) {
  const minutos = (texto) => {
    const [h, m] = texto.split(':').map(Number);
    return h * 60 + m;
  };
  for (const franja of franjas) {
    const desde = minutos(franja.desde);
    const hasta = minutos(franja.hasta);
    const dentro = desde <= hasta ? minuto >= desde && minuto <= hasta : minuto >= desde || minuto <= hasta;
    if (dentro) return franja.id;
  }
  return franjas[franjas.length - 1].id;
}
